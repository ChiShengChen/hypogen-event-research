"""Blind writer packets with a token-exact, single-column intervention."""

from functools import lru_cache
from pathlib import Path
from random import Random

from research_app.reasoning_rank import rank

from .sources import PAST, digest, encode, put, read

ARMS = ("expected", "robust")
LETTERS = "ABCDEF"
ASSIGNMENTS = (("expected", 0), ("robust", 1), ("robust", 0), ("expected", 1))
INSTRUCTIONS = """For each independent anonymous firm choose ONE candidate closest to the next Q2 observation. Minimize |revenue error| + |operating profit error|. USD millions, quarterly levels. H rows in time order Q1 Q2 Q3 two years ago, Q1 Q2 Q3 last year, Q1 now. Each row is revenue R, cost of sales C, residual net operating burden E, operating profit O=R-C-E. Candidates A-F have the same format plus an estimated relative risk index (lower suggests less error, an imperfect heuristic, not an observation). Consider the risk and earlier seasonal movements independently, avoiding unsupported external facts. No company guessing or outside research. Supply a concrete numerical rationale and a measurable numerical falsifier distinguishing a plausible competing choice. Traditional Chinese, at most 26 characters each. Save a single JSON array of [id,letter,rationale,falsifier] arrays, one per firm. Each compact array including id must be at most 96 o200k_base tokens. No prose elsewhere."""


@lru_cache(maxsize=1)
def encoding():
    import tiktoken

    return tiktoken.get_encoding("o200k_base")


def count(text):
    return len(encoding().encode_ordinary(text))


def compact(row):
    return [round(row[k], 4) for k in "RCEO"]


def make(audit, past):
    ids = [a["cik"] for a in audit if a["status"] == "eligible"]
    if set(ids) != set(past) or len(set(ids)) != len(ids) or len(ids) < 32:
        raise ValueError("incomplete or repeated issuer cohort")
    predictions = {}
    for i, cik in enumerate(ids, 1):
        rows = {p: past[cik][p]["level"] for p in PAST}
        result = rank(rows)
        order = list(result["cards"])
        Random(60000 + i).shuffle(order)
        predictions[f"F{i:02d}"] = {
            "cik": cik,
            "key": dict(zip(LETTERS, order)),
            "history": [compact(rows[p]) for p in PAST],
            "ranking": result,
        }
    return predictions


def risk_code(score):
    # Always six digits, hence two numeric tokens under o200k_base.
    return f"{min(999999, round(1000 * score)):06d}"


def stimulus(issuer, item, arm=None):
    choices = {}
    for letter, method in item["key"].items():
        card = item["ranking"]["cards"][method]
        choices[letter] = compact(card["forecast"])
        if arm:
            choices[letter].append(risk_code(card[arm]))
    return {"id": issuer, "H": item["history"], "choices": choices}


def materials(predictions):
    packets = []
    for arm, batch in ASSIGNMENTS:
        rows = [
            stimulus(k, p, arm)
            for k, p in list(predictions.items())[16 * batch : 16 * (batch + 1)]
        ]
        packets.append(
            INSTRUCTIONS + "\n" + "\n".join(encode(row).decode() for row in rows) + "\n"
        )
    for i, j in ((0, 2), (1, 3)):
        if list(map(count, packets[i].splitlines(True))) != list(
            map(count, packets[j].splitlines(True))
        ):
            raise ValueError("unequal case budget")
        if count(packets[i]) != count(packets[j]):
            raise ValueError("unequal batch budget")
    return packets


def build(root):
    preds = make(read(root / "audit.json"), read(root / "inputs.json"))
    put(root / "predictions.json", preds)
    packets = materials(preds)
    for i, packet in enumerate(packets):
        with (root / f"task{i}.txt").open("xb") as f:
            f.write(packet.encode())
    paths = [
        "audit.json",
        "inputs.json",
        "predictions.json",
        *[f"task{i}.txt" for i in range(4)],
    ]
    lock = {k: digest((root / k).read_bytes()) for k in paths}
    lock["protocol"] = digest(Path(__file__).with_name("PROTOCOL.md").read_bytes())
    put(root / "pre.json", lock)
    return [count(p) for p in packets]
