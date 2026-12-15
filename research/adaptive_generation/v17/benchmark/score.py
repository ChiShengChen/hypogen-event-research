"""Event-level descriptive comparisons with exact sign tests. No model calls."""

from collections import Counter
import hashlib
import json
from math import comb
from statistics import mean

from .design import EVENTS, HERE, SIDES, VERSIONS, facts, generation, load, mapping, review_input, write
from .replay import panel, run

PAIRS = (("v17", "v12"), ("v17", "v16"), ("v16", "v12"))
ORIGINAL = ("D04", "D06", "D10", "D12")


def decode():
    votes = {k: {a: [] for a in VERSIONS} for k in EVENTS}
    for i in range(3):
        rows = load(f"rating{i+1}")
        assert set(rows) == set(EVENTS)
        for k, group in rows.items():
            assert set(group) == set("ABC")
            for letter, (first, pair, reason) in group.items():
                assert len(first) == 3 and len(pair) == 4 and isinstance(reason, str) and reason.strip()
                assert all(type(n) is int and n in range(3) for n in first + pair)
                votes[k][mapping(i, k)[letter]].append(
                    dict(first=first, pair=pair, reason=reason, letter=letter)
                )
    return votes


def sign_test(wins, losses):
    n = wins + losses
    return min(1.0, 2 * sum(comb(n, j) for j in range(min(wins, losses) + 1)) / 2**n)


def compare(votes, field, a, b, events):
    by_event = {}
    for k in events:
        diffs = [sum(x[field]) - sum(y[field]) for x, y in zip(votes[k][a], votes[k][b], strict=True)]
        signs = "".join("+" if d > 0 else "-" if d < 0 else "=" for d in diffs)
        outcome = "win" if signs.count("+") >= 2 else "loss" if signs.count("-") >= 2 else "unresolved"
        by_event[k] = dict(outcome=outcome, signs=signs, gap=mean(diffs))
    counts = Counter(r["outcome"] for r in by_event.values())
    w, l, u = (counts[v] for v in ("win", "loss", "unresolved"))
    return dict(
        wins=w,
        losses=l,
        unresolved=u,
        unanimous=sum(len(set(r["signs"])) == 1 for r in by_event.values()),
        p_two_sided=sign_test(w, l),
        mean_gap=mean(r["gap"] for r in by_event.values()),
        events=by_event,
    )


def summarize(votes, events):
    summary = {}
    for field in ("first", "pair"):
        arms = {}
        for a in VERSIONS:
            data = [vote[field] for k in events for vote in votes[k][a]]
            arms[a] = dict(
                mean=mean(map(sum, data)),
                dimensions=list(map(mean, zip(*data, strict=True))),
                by_event={k: mean(sum(r[field]) for r in votes[k][a]) for k in events},
            )
        comparisons = {a + "_" + b: compare(votes, field, a, b, events) for a, b in PAIRS}
        summary[field] = dict(arms=arms, comparisons=comparisons)
    return summary


def visible(obj):
    return len(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))


def coverage(answers, a):
    data = [answers[k][a] for k in EVENTS]

    def lengths(field):
        seq = [n for r in data for n in r[field].values()]
        return dict(count=len(seq), mean=mean(seq), over_180=sum(n > 180 for n in seq))

    names = [a] if a != "v17" else [*SIDES, "review"]
    inputs = [generation(x) if x != "review" else review_input() for x in names]
    return dict(
        batches=len(names),
        input_characters=sum(map(visible, inputs)),
        output_characters=sum(visible(load(x)) for x in names),
        draft=lengths("draft_lengths"),
        retained=lengths("lengths"),
        all_four=sum(len(r["lengths"]) == 4 for r in data),
        first_two_available=sum(len(r["selected"]) >= 2 for r in data),
        bull_and_bear=sum({"bull", "bear"} <= r["lengths"].keys() for r in data),
        both_in_pair=sum({"bull", "bear"} <= set(r["selected"][:2]) for r in data),
        pair_characters=mean(sum(r["lengths"][s] for s in r["selected"][:2]) for r in data),
        first_stances=dict(Counter(r["selected"][0] if r["selected"] else "empty" for r in data)),
        by_side={s: sum(s in r["lengths"] for r in data) for s in SIDES},
        **{field: sum(len(r[field]) for r in data) for field in ("flags_before", "flags_after")},
    )


def digest(obj):
    return hashlib.sha256((json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()).hexdigest()


def evaluate():
    answers = run()
    votes = decode()
    for k in EVENTS:
        for a in VERSIONS:
            n = len(answers[k][a]["selected"])
            for r in votes[k][a]:
                assert n or sum(r["first"]) == 0
                assert n >= 2 or r["pair"][3] == 0
            assert set(r["letter"] for r in votes[k][a]) == set("ABC")
    previous = [answers[k][a]["selectors"] for k in EVENTS for a in VERSIONS[:2]]
    v17 = [answers[k]["v17"] for k in EVENTS]
    trace = (
        [generation(a) for a in (*VERSIONS[:2], *SIDES)]
        + [review_input()]
        + [panel(answers, i) for i in range(3)]
    )
    return dict(
        events={k: facts(k)[0] for k in EVENTS},
        full=summarize(votes, EVENTS),
        earlier_four=summarize(votes, ORIGINAL),
        coverage={a: coverage(answers, a) for a in VERSIONS},
        selector_swaps=dict(
            pools=len(previous),
            changed_top2=sum(r["v12"][:2] != r["v16"][:2] for r in previous),
            changed_top3=sum(r["v12"] != r["v16"] for r in previous),
        ),
        review={
            field: sum(len(row[field]) for row in v17)
            for field in ("critic_dropped", "missing_review", "gate_dropped", "repaired", "tests")
        },
        orders=[{k: mapping(i, k) for k in EVENTS} for i in range(3)],
        input_sha256=list(map(digest, trace)),
        raw_sha256={
            f.name: hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted((HERE / "raw").glob("*.json"))
        },
    )


if __name__ == "__main__":
    scores = evaluate()
    write(HERE / "results.json", scores)
    for field in ("pair", "first"):
        print(field, {v: round(r["mean"], 3) for v, r in scores["full"][field]["arms"].items()})
        for p, cmp in scores["full"][field]["comparisons"].items():
            print(p, {k: v for k, v in cmp.items() if k != "events"})
