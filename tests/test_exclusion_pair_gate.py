from itertools import product
from benchmarks.exclusion_pair_gate import paired_status_gate, STATUSES


def test_exhaustive_status_pairs():
    keys = [("case1", "U"), ("case1", "R"), ("case2", "S")]
    ref = dict(zip(keys, ("unresolved", "ruled_out", "supported")))
    for values in product(sorted(STATUSES), repeat=6):
        old, new = dict(zip(keys, values[:3])), dict(zip(keys, values[3:]))
        result = paired_status_gate(ref, old, new)
        expected = (old[keys[0]] == "ruled_out" and new[keys[0]] != "ruled_out"
                    and (old[keys[1]] != "ruled_out" or new[keys[1]] == "ruled_out"))
        assert result["passed"] == expected
        for k, name in [(keys[0], "false_exclusion"), (keys[1], "exclusion_recall")]:
            x = result["summary"][name]
            assert x["denominator"] == 1
            assert x["old_numerator"] == int(old[k] == "ruled_out")
            assert x["new_numerator"] == int(new[k] == "ruled_out")
            assert x["delta"] == x["added_ruled_out"] - x["removed_ruled_out"]


def test_zero_error_and_missing_denominator():
    u, r = ("case", "u"), ("case", "r")
    ref = {u: "unresolved", r: "ruled_out"}
    assert paired_status_gate(ref, ref, ref)["status"] == "indistinguishable"
    assert paired_status_gate({u: "unresolved"}, {u: "ruled_out"}, {u: "unresolved"})["status"] == "not_evaluable"


def test_incomplete_is_not_dropped():
    u, r = ("case", "u"), ("case", "r")
    ref = {u: "unresolved", r: "ruled_out"}
    for new in ({u: "unresolved"}, {**ref, ("extra", "r"): "ruled_out"}, {**ref, r: None}):
        assert paired_status_gate(ref, ref, new)["status"] == "incomplete"


def test_swaps_and_false_exclusion_not_truth():
    a, b, c = ("c", "a"), ("c", "b"), ("c", "c")
    ref = {a: "unresolved", b: "unresolved", c: "ruled_out"}
    old = {**ref, a: "ruled_out"}
    new = {**ref, b: "ruled_out"}
    report = paired_status_gate(ref, old, new)
    assert report["status"] == "status_gate_failed"
    assert report["summary"]["false_exclusion"]["removed_ruled_out"] == 1
    assert report["summary"]["false_exclusion"]["added_ruled_out"] == 1
    report = paired_status_gate(ref, old, {**ref, a: "supported"})
    assert report["passed"] and report["summary"]["reference_status_corrected"] == 0
