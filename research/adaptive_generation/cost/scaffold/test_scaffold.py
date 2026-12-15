"""Check that price flips and label flips are evaluated independently."""

from collections import defaultdict
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

spec = spec_from_file_location("choice_scaffold", Path(__file__).with_name("run.py"))
scaffold = module_from_spec(spec)
spec.loader.exec_module(scaffold)


def test_mirrored_design():
    groups = defaultdict(set)
    for row in scaffold.choice_trials():
        key = (row["condition"], row["measure"])
        groups[key].add((row["flip"], row["arm"], row["correct"]))
        expected = "A" if row["flip"] == int(row["arm"][-1]) else "B"
        assert row["correct"] == expected
    assert len(groups) == 4 * 18
    assert all(len(group) == 4 for group in groups.values())


def test_gold_chooser_and_label_bias():
    always_a = []
    oracle = []
    for row in scaffold.choice_trials():
        base = dict(row, ids=[0] * scaffold.TOKEN_POSITIONS, labels=[1, 2])
        always_a.append(dict(base, logit_a=2, logit_b=1))
        gold_a = row["correct"] == "A"
        oracle.append(dict(base, logit_a=int(gold_a), logit_b=int(not gold_a)))
    for scores in scaffold.summarize(always_a).values():
        assert scores["correct_of_72"] == 36
        assert scores["both_orders_and_prices_of_18"] == 0
        assert scores["symmetrized_ties_of_36"] == 36
    for scores in scaffold.summarize(oracle).values():
        assert scores["correct_of_72"] == 72
        assert scores["both_orders_and_prices_of_18"] == 18
        assert scores["symmetrized_correct_of_36"] == 36
