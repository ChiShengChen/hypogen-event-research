"""Verify the frozen inputs and recompute the human and model results offline."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from one_hour_rerank import rank

ROOT = Path(__file__).resolve().parent
RERANK = ROOT / "rerank"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify(data, expected, name):
    require(sha256(data).hexdigest() == expected, f"SHA-256 mismatch for {name}")


def read_json(name):
    return json.loads((RERANK / name).read_bytes())


def result(vote, method_side):
    require(vote in ("A", "B", "T") and method_side in ("A", "B"), "Invalid ballot")
    return 0 if vote == "T" else (1 if vote == method_side else -1)


def score_original(ballots, assignments, primary, control):
    entries = {k: v for k, v in assignments.items() if {v["A"], v["B"]} == {primary, control}}
    require(set(entries) == {b["id"] for b in ballots} and len(entries) == len(ballots),
            "Incomplete or duplicate ballots")
    scores = {}
    for ballot in ballots:
        entry = entries[ballot["id"]]
        case = entry["case"]
        require(case not in scores and ballot.get("case", case) == case, "Case mismatch")
        scores[case] = result(ballot["vote"], "A" if entry["A"] == primary else "B")
    return scores


def counts(scores):
    tally = Counter(scores.values())
    return [tally[1], tally[0], tally[-1]]


def replay():
    with ZipFile(ROOT / "Hypogen_dev12_sealed_replay.zip") as sealed, \
         ZipFile(ROOT / "Hypogen_dev12_unblinded.zip") as original:
        for line in sealed.read("MANIFEST.sha256").decode().splitlines():
            digest, member = line.split("  ", 1)
            verify(sealed.read(member), digest, member)
        for name in set(original.namelist()) & set(sealed.namelist()):
            require(original.read(name) == sealed.read(name), f"Archives disagree on {name}")

        sources = {
            "../one-hour-ranker/benchmarks/one_hour_rerank.py": (ROOT / "one_hour_rerank.py").read_bytes(),
            "rerank/protocol.md": (RERANK / "protocol.md").read_bytes(),
            "private/native.json": sealed.read("private/native.json"),
            "private/reflection.json": sealed.read("private/reflection.json"),
            "private/human-locked.json": original.read("private/human-locked.json"),
        }
        for name, digest in read_json("pre-replay.json").items():
            verify(sources[name], digest, name)
        for name, digest in read_json("commitments.json").items():
            verify((RERANK / name).read_bytes(), digest, name)
        verify((RERANK / "human-locked.json").read_bytes(),
               "13fbc231db212c93d8e1d32e795892ac1cd09833df8b09490ada4a5d2947fbf3", "rerank votes")

        human = score_original(json.loads(sources["private/human-locked.json"]),
                               json.loads(original.read("private/key-human.json")), "native", "reflection")
        require(human == json.loads(original.read("private/human-scores.json"))["case_scores"],
                "Original human case scores differ")
        model = {}
        model_key = json.loads(original.read("private/key-model.json"))
        model_record = json.loads(original.read("private/sealed-model-scores.json"))
        for line in sealed.read("public/model-ballot-commitment.txt").decode().splitlines():
            name, digest = line.split()
            data = original.read(f"private/model-{name}.json")
            verify(data, digest, name)
            ballots = json.loads(data)
            sides = model_key[ballots[0]["id"]]
            pair = next(pair for pair in model_record if set(pair.split(" vs ")) == {sides["A"], sides["B"]})
            scores = score_original(ballots, model_key, *pair.split(" vs "))
            require(scores == model_record[pair]["case_scores"], f"{pair} case scores differ")
            model[pair] = counts(scores)
        require(model.keys() == model_record.keys(), "Missing model comparison")

    native = json.loads(sources["private/native.json"])
    reflection = json.loads(sources["private/reflection.json"])
    decisions = {case: rank(cards) for case, cards in native.items()}
    require(decisions == read_json("decisions.json"), "Candidate rankings differ")
    require(set(human) == set(native) == set(reflection) and len(human) == 12, "Cohort mismatch")
    changed = {case for case, d in decisions.items() if native[case][d["first_index"]] != native[case][0]}
    key, votes, cards = read_json("key.json"), read_json("human-locked.json"), read_json("ballot.json")
    require(changed == set(key) == {v["case"] for v in votes} and len(votes) == len(changed) == 5,
            "Rerank case mismatch")
    revised = human.copy()
    for position, (vote, card) in enumerate(zip(votes, cards, strict=True), 1):
        case = vote["case"]
        require(vote == read_json(f"human-vote-{position:02}.json") and card["case"] == case and
                card["position"] == vote["position"] == position, "Rerank ballot mismatch")
        side = key[case]
        comparator = "A" if side == "B" else "B"
        require(card[side] == native[case][decisions[case]["first_index"]] and
                card[comparator] == reflection[case][0], "Presented candidates differ")
        revised[case] = result(vote["vote"], side)
    return {"human_original_WTL": counts(human), "human_rerank_WTL": counts(revised),
            "rejudged": len(changed), "carried_forward": len(human) - len(changed),
            "model_original_WTL": model, "advance_to_formal": sum(revised.values()) > 0}


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
