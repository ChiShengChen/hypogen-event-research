"""Run from the repository root with python -m pytest research/adaptive_generation/cost."""

from fractions import Fraction
import hashlib
import json
import pytest

from research.adaptive_generation.cost import analyze, checks, natural
from research.adaptive_generation.cost.design import HERE, REPO, FIELDS, tasks, prices
from research.adaptive_generation.cost.plan import bundle


@pytest.mark.parametrize(
    "proposal",
    [
        "r.__class__",
        "r**c",
        "r//c",
        "p==c",
        "p(m)",
        "x",
        "r + 0",
        "s[0]",
        "p # c",
        "1/0",
        "r; c",
        "r/(c-c)",
        "r/" + "r+" * 70 + "c",
        "r/(r-c-o)",
    ],
)
def test_reject_nonarithmetic_or_undefined(proposal):
    assert checks.diagnose(proposal, "r") != "ok"


def test_distinct_field_fee_does_not_disappear_by_cancellation():
    assert checks.diagnose("c+o+p-p", "r") == "ok"
    assert checks.charge("c+o+p-p", dict.fromkeys(FIELDS, 1)) == 3
    assert checks.diagnose("c-o", "r") != "ok"
    assert checks.value(
        "p/(c+o)", dict(p=Fraction(2), c=Fraction(5), o=Fraction(-2))
    ) == Fraction(2, 3)


def test_mirrored_budgets_force_a_genuine_change():
    assert len(tasks()) == 36
    for task in tasks():
        assert checks.diagnose(task["draft"], task["target"]) == "ok"
        for r in (0, 1):
            a, b = checks.routes(task)
            fees = prices(task, r)
            assert sorted(fees.values()) == [1] * 6 + [3]
            assert (checks.charge(a, fees) <= task["budget"]) == (r == 0)
            assert (checks.charge(b, fees) <= task["budget"]) == (r == 1)


def test_joint_plan_preserves_original_checks_and_charges_union():
    unit = dict.fromkeys(FIELDS, 1)
    assert bundle(list(range(18)), unit)["cost"] == 6
    assert bundle([0, 0], unit)["cost"] == 2
    for expensive in "rco":
        plan = bundle(list(range(18)), {**unit, expensive: 10})
        assert expensive not in plan["fields"]
        for m in plan["measurements"]:
            assert checks.diagnose(m["check"], m["original"]) == "ok"
            assert checks.parse(m["check"])[1] <= set(plan["fields"])
    with pytest.raises(ValueError):
        checks.joint_plan([["r", "p"]], unit)
    with pytest.raises(ValueError):
        bundle([-1], unit)


def test_historical_coverage_and_exact_preservation():
    ctrl, rows = checks.archive_control()
    assert len(rows) == 16 * 18 and ctrl["checked"] == len(rows)
    assert sum(ctrl["votes"].values()) == 176
    assert all(r["compact_vote"] == r["expanded_vote"] for r in rows)
    assert sum(r["compact_vote"] is None for r in rows) == 112


def test_held_data_excluded_and_scoring_reproduced():
    stats, rows = natural.run()
    assert len(stats["pairs"]) == 8 and len(natural.answers()) == 16
    assert stats == json.loads((HERE / "results/natural.json").read_text())
    assert len({x["issuer"] for x in rows}) == 8
    for arm in ("V", "C", "Q1"):
        assert stats["summary"][arm]["score2"] <= stats["summary"][arm]["score3"]
    for msg in natural.PACKETS:
        prompt = natural.packet(msg)
        for row in natural.inputs():
            assert row["issuer"] not in prompt
    assert all(row["score2"] == 0 for row in rows if row["cost"] == 3)


def test_exact_midpoint_on_nontrivial_input():
    a = {k: Fraction(v) for k, v in zip("rpcfms", (20, 15, 12, 3, 7, 9))}
    b = {k: Fraction(v) for k, v in zip("rpcfms", (24, 18, 17, 4, 11, 12))}
    _, effect = natural.effects(a, b)
    assert sum(effect.values()) == Fraction(7, 12) - Fraction(8, 9)


def test_frozen_receipts_and_scores():
    for path, value in json.loads((HERE / "results/sources.json").read_text()).items():
        assert hashlib.sha256((REPO / path).read_bytes()).hexdigest() == value
    data, audit = analyze.load()
    assert len(data) == 360
    summary, rows, diffs = analyze.report(data, audit)
    assert len(diffs) == 36 and len(rows) == 2 * 36 * 2 * 7
    assert summary == json.loads((HERE / "results/summary.json").read_text())
    assert summary["pooled"]["draft"]["success"] == 72
    assert summary["pooled"]["rewrite"]["success"] == 144
    assert all(
        summary[k]["G"]["equivalent"] == summary[k]["P"]["equivalent"]
        for k in ("llama", "qwen")
    )


def test_recognition_receipt_order_and_complement():
    import subprocess
    import sys

    command = [
        sys.executable,
        "-c",
        """
from zipfile import ZipFile
from choice_score import summarize, MODELS, HERE, json
with ZipFile(HERE/'results/choice.zip') as z:
    rows = {m: summarize(json.loads(z.read(f'choice-{m}.json'))) for m in MODELS}
assert json.loads((HERE/'results/choice.json').read_text()) == rows
for r in rows.values():
    assert r['accuracy_count'] + r['swapped_count'] == 72
    assert r['accuracy_count'] == 36 + r['switches'] - r['reversed_switches']
    assert 2*r['robust'] <= r['switches']
""",
    ]
    subprocess.run(command, cwd=HERE, check=True)
