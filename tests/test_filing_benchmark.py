"""Offline regressions and independent checks of the filing experiment."""

from collections import Counter
from itertools import product
import json

import numpy as np
import pytest

from research import filing_benchmark as bench
from research import filing_pairs as pairs
from research import filing_score as score
from research import filing_diagnostics as diag


@pytest.fixture(scope="module")
def main():
    return score.main_rows()


@pytest.fixture(scope="module")
def paired():
    return score.pair_rows()


def test_signed_table_and_tie_rule():
    assert [bench.fmt(x) for x in (0, -5, 3)] == ["—", "(5)", "3"]
    assert bench.true_bits(dict(P=-8, V=8, F=-9, M=2), "V") == "010"
    assert bench.intervals(0, "101") == [
        [[-100, -1], [1, 100]],
        [[0, 0]],
        [[-100, -1], [1, 100]],
    ]
    for rows in bench.design().values():
        assert Counter(r["visible"] for r in rows) == dict.fromkeys(bench.KEYS, 2)


def test_rebuild_sealed_files_and_reject_mutation(tmp_path):
    req = bench.inputs()
    answer = score.verified(req, "responses.jsonl")
    assert len(answer) == 48
    req["infer-2020-same"]["prompt"] += " x"
    with pytest.raises(AssertionError):
        score.verified(req, "responses.jsonl")
    p = tmp_path / "once"
    bench.frozen(p, "test")
    with pytest.raises(ValueError):
        bench.frozen(p, "replaced")
    assert p.read_text() == "test"


def test_support_count_and_shortcut():
    # Small direct check that does not use the linear elimination code.
    for v in (-2, 0, 1):
        for s in range(v - 3 * abs(v), v + 3 * abs(v) + 1):
            count = sum(
                abs(sum(row) + v - s) <= 1
                for row in product(range(-abs(v), abs(v) + 1), repeat=3)
            )
            assert score.exhaustive(v, s, "F", "000") == ("1111", count)
    assert score.exhaustive(-99, 1, "V", "111") == ("1011", 3)
    with pytest.raises(ValueError):
        score.exhaustive(0, 7, "P", "000")


def test_voting():
    assert score.votes(["011", "101", "110"]) == "111"
    assert score.votes(["F", "V", "P"]) == "F"
    assert score.votes(["P", "F", "F"]) == "F"


def test_prediction_outputs(main):
    read, infer = main
    assert sum(r["correct_values"] for r in read) == 192
    for dataset in (read, infer):
        assert all(r[a] == r["gold"] for r in dataset for a in score.ARMS)
    assert sum(len(r["actual"]) > 1 for r in infer) == 8
    # Join the original response JSON and filing independently.
    raw = {
        z["key"]: z["result"]
        for z in map(
            json.loads, (bench.ROOT / "responses.jsonl").read_text().splitlines()
        )
    }
    data = {z["id"]: z for z in bench.sources()}
    counts = Counter()
    for yr, items in bench.design().items():
        for item in items:
            row = data[item["id"]]
            peak = max(abs(row[k]) for k in bench.KEYS)
            top = [raw[f"infer-{yr}-{arm}"][item["key"]]["top"] for arm in bench.REPS]
            for method, k in zip(score.ARMS, top + [max(top[:3], key=top[:3].count)]):
                counts[method] += int(abs(row[k]) == peak)
    assert counts == dict(same1=41, same2=41, same3=41, changed=44, vote=41)


def test_pairs_and_placement(paired):
    assert len(paired) == 96
    for x, y in zip(paired[::2], paired[1::2]):
        assert x["batch"] != y["batch"]
        assert x["ranges"] == y["ranges"] and x["id"] == y["id"]
        assert x["synthetic"] == 0 and y["synthetic"] == 1
        assert x["center"] != y["center"]
        assert (x["gold"] != y["gold"]) == bool(y["gold_flip"])
    for r in score.paired(paired):
        if r["group"] == "all":
            assert (r["both"], r["flipped"], r["false_flips"]) == (48, 24, 0)
    for k, p in pairs.build()[1].items():
        assert all(
            set(r) == {"ranges", "total"}
            for r in json.loads(p["prompt"].splitlines()[-1]).values()
        )


def test_signed_counterfactual():
    ranges = [(0, 5), (12, 17), (-18, -13), (0, 0)]
    for method in [pairs.label, pairs.interval_check]:
        assert method(ranges, -1) == "0110"
        assert method(ranges, -2) == "0010"


def test_witnesses_and_guarantees(main):
    rows = list(diag.diagnostic_rows(main[1]))
    assert [
        sum(bool(r[a]) for r in rows)
        for a in ("guaranteed", "sign", "bin6", "bin3", "bin2")
    ] == [27, 33, 41, 44, 46]
    for r in rows:
        if r["guaranteed"]:
            assert all(r[a] in r["guaranteed"] for a in score.ARMS)
            continue
        winners = []
        for k in ("witness1", "witness2"):
            x = json.loads(r[k])
            assert (
                len(x) == 4
                and max(map(abs, x)) <= 100
                and abs(sum(x) - r["total"]) <= 1
            )
            row = dict(zip(bench.KEYS, x))
            assert (
                row[r["ref"]] == r["value"]
                and bench.true_bits(row, r["ref"]) == r["flags"]
            )
            winners.append({k for k in row if abs(row[k]) == max(map(abs, x))})
        assert winners[0].isdisjoint(winners[1])
    out = {r["method"]: r for r in diag.top_stats(rows) if r["group"] == "all"}
    assert out["same1"]["wrong_all_three"] == 5
    assert [(out[a]["fixed"], out[a]["lost"]) for a in ("changed", "vote")] == [
        (3, 0),
        (2, 2),
    ]
    assert sum(diag.priority(r, "PVFM") in r["actual"] for r in rows) == 41


def test_certify_does_not_assume_disjoint_pair():
    three = np.array([[1, 1, 0, 0], [0, 1, 1, 0], [1, 0, 1, 0]])
    assert diag.certify(three) == ("", [], [])
