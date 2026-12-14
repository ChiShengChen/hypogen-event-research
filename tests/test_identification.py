from datetime import date, timedelta
from fractions import Fraction
import json
import pytest
from pydantic import ValidationError

from research import identification as ident, identification_run as run, identification_audit as audit
from research.statement_evaluation import read


@pytest.fixture
def case():
    return ident.Case(
        issuer="TEST",
        fiscal_year=2025,
        cutoff="2025-05-01",
        prior_by="2024-08-01",
        q1_last=(100, 50, 30),
        q1=(100, 50, 30),
        q2_last=(100, 50, 30),
        A="store",
        B="online",
        notes={"A": "門市交易數回升", "B": "網路會員已增加"},
        source="https://example.com/q1",
        prior_source="https://example.com/old",
    )


def actual(c, q2=(102, 52, 30), **kwargs):
    return audit.Outcome(
        **(
            dict(
                issuer=c.issuer,
                fiscal_year=c.fiscal_year,
                quarter=2,
                A=c.A,
                B=c.B,
                q2_last=c.q2_last,
                q2=q2,
                source="https://example.com/q2",
                reported="2025-07-31",
            )
            | kwargs
        )
    )


def branch(c):
    return {
        "paths": [
            dict(
                focus=k,
                quote=c.notes[k],
                condition=k + "形成增量",
                mechanism=k + "轉換率上升",
                A="up" if k == "A" else "flat",
                B="up" if k == "B" else "flat",
                overturn="相反讀數",
                confound="匯率",
            )
            for k in "AB"
        ],
        "gap": "",
    }


def ballot(label, good=True):
    return dict(
        choice=label,
        reason="test",
        **{side: {s: {"linked": good, "distinct": True} for s in ident.STANCES} for side in ("left", "right")}
    )


def test_cutoff_and_omitted_outcomes(case):
    packet = case.packet()
    assert not ({"q2", "actual", "reported", "actual_source"} & set(packet))
    for updates in (
        dict(prior_by="2025-05-02"),
        dict(q2_last=(80, 65, 20)),
        dict(q2=(1, 2, 3)),
        dict(notes={"B": "x"}),
        dict(q1_last=(80, 55, 25)),
    ):
        with pytest.raises(ValidationError):
            ident.Case.model_validate(case.model_dump() | updates)


def test_boundary_and_identity(case):
    assert case.reference() == (50, 30, 20)
    assert case.packet()["growth_pp_for_one_point"]["A"] == 2
    assert ident.zone(Fraction(-1, 4), ident.LINE_BAND) == "flat"
    for delta in (-1, 1):
        a = actual(case, (100 + delta, 50.25, 29.75))
        out = audit.settle(case, a, a.reported)
        assert out["stance"] == "base" and out["signature"] == ["flat", "flat"]
        assert sum(out["contributions_pp"]) == delta
    a = actual(case, (98.999, 50.251, 29.749))
    out = audit.settle(case, a, a.reported)
    assert out["stance"] == "bear" and out["signature"] == ["up", "down"]


def test_publication_missing_data_and_recast(case):
    a = actual(case)
    assert audit.settle(case, a, a.reported - timedelta(days=1)) == {"status": "pending"}
    assert audit.settle(case, None, a.reported) == {"status": "pending"}
    assert audit.settle(case, actual(case, (102, 52, None)), a.reported)["status"] == "missing_line"
    assert audit.settle(case, actual(case, (None, 52, None)), a.reported)["status"] == "missing_total"
    assert (
        audit.settle(case, actual(case, q2_last=(100, 49, 31)), a.reported)["status"] == "changed_comparator"
    )
    for bad in (
        actual(case, issuer="OTHER"),
        actual(case, A="new"),
        actual(case, fiscal_year=2024),
        actual(case, reported="2025-04-01"),
        actual(case, (90, 41, 51)),
    ):
        with pytest.raises(ValueError):
            audit.settle(case, bad, a.reported)
    with pytest.raises(ValidationError):
        actual(case, quarter=3)


@pytest.mark.parametrize(
    "update",
    [
        {"quote": "quote not in the evidence"},
        {"quote": "網路"},
        {"overturn": " "},
        {"focus": "A", "quote": "門市交易數回升"},
        {"A": "up", "B": "flat"},
        {"mechanism": "A轉換率上升"},
    ],
)
def test_cannot_pad_or_cross_cite(case, update):
    b = branch(case)
    assert audit.group(case, b)["structural"]
    b["paths"][1].update(update)
    assert not audit.group(case, b)["structural"]


def test_swap_consistency():
    sides = ["direct", "contrast"]
    assert audit.decode(sides, [ballot("left"), ballot("right")])[0] == "direct"
    winner, ratings = audit.decode(sides, [ballot("right"), ballot("right", False)])
    assert winner == "tie" and not ratings["contrast"]["wait"]
    with pytest.raises(ValueError):
        audit.decode(sides, [ballot("left")])


def test_first_second_or_neither(case):
    raw = {"forecast": dict(below=10, within=10, above=80)}
    gs = {"bull": audit.group(case, branch(case)) | {"strict": True}}
    for values, match in [((102, 52, 30), "first"), ((102, 50, 32), "second"), ((102, 51, 31), "neither")]:
        a = actual(case, values)
        scored = audit.score_prediction(raw, gs, audit.settle(case, a, a.reported))
        assert scored["match"] == match and scored["first_hit"] == (match == "first")
        assert scored["joint_credit"] == int(match == "first")
    raw["forecast"]["below"] = 4
    assert audit.score_prediction(raw, gs, audit.settle(case, a, a.reported))["rps"] == 1


def test_exact_sign_flip():
    assert audit.paired([1, 1, 0, 0], "test")["two_sided_flip"] == 0.5
    assert audit.paired([0, 0], "test")["two_sided_flip"] == 1


@pytest.mark.parametrize("joint", [False, True])
def test_study_replay_frozen_pairing_and_ballots(case, tmp_path, joint):
    from research import identification_joint as followup

    runner = followup.run if joint else run.run
    request_log = []

    def fake(model, prompt, schema):
        request_log.append(model)
        assert "https://example.com/q2" not in prompt
        if schema is ident.VOTE:
            return ballot("left"), {"seconds": 0}
        return {
            "forecast": {"below": 0, "within": 0, "above": 100},
            **{s: branch(case) for s in ident.STANCES},
        }, {"seconds": 0}

    root = tmp_path / "run"
    f = tmp_path / "events.json"
    f.write_text(json.dumps([case.model_dump(mode="json")]))
    a = actual(case)
    g = tmp_path / "outcomes.json"
    g.write_text(json.dumps([a.model_dump(mode="json")]))
    runner(root, [case], limit=6, transport=fake)
    assert len(request_log) == 6
    report = audit.audit(root, f, g, a.reported, joint=joint)
    assert report["methods"]["direct"]["strict"] == 4
    assert report["methods"]["contrast"]["joint_credit"] == 1
    assert report["preference"]["Sol"] == {"tie": 1}
    assert audit.audit(root, f, g, a.reported, joint=joint) == report
    early = audit.audit(root, f, g, a.reported - timedelta(days=1), joint=joint)
    assert early["methods"]["contrast"]["signature_n"] == 0
    assert early["delta"]["rps"] is None
    vote = root / "calls/TEST-Sol-0.json"
    v = read(vote)
    v["result"]["choice"] = "right"
    vote.write_text(json.dumps(v))
    with pytest.raises(ValueError, match="votes.json"):
        audit.audit(root, f, g, a.reported, joint=joint)


def test_all_archival_disclosures_are_aligned():
    snapshots = ident.cases()
    actuals = {v["issuer"]: audit.Outcome.model_validate(v) for v in read(audit.RESULTS)}
    assert len(snapshots) == len(actuals) == 8
    assert set(actuals) == {c.issuer for c in snapshots}
    for c in snapshots:
        a = actuals[c.issuer]
        assert audit.settle(c, a, a.reported)["status"] == "resolved"
        assert audit.settle(c, a, a.reported - timedelta(days=1)) == {"status": "pending"}
    for j in run.study.JUDGES:
        assert sum(v[0] == "direct" for k, v in run.design(snapshots)["order"].items() if k.endswith(j)) == 4


def test_sensitivities_are_not_revenue_assumptions(case):
    from research.identification_joint import packet

    calc = packet(case)["arithmetic"]
    assert calc["lines"]["A"]["flat_m"] == [49.75, 50.25]
    assert calc["lines"]["A"]["half_point_pp"] == 1
    assert calc["total_flat_m"] == [99, 101]
    assert calc["common_pp"] == 1.25
    a = actual(case, (101, 50.625, 30.375))
    out = audit.settle(case, a, a.reported)
    assert out["stance"] == "base" and out["signature"] == ["up", "up"]


def test_comoving_lines_do_not_force_a_hit(case):
    b = branch(case)
    a = actual(case, (103, 51.5, 31.5))
    out = audit.settle(case, a, a.reported)
    assert out["stance"] == "bull"
    gs = {"bull": audit.group(case, b) | {"strict": True}}
    ans = {"forecast": {"below": 10, "within": 10, "above": 80}}
    assert audit.score_prediction(ans, gs, out)["match"] == "neither"
    b["paths"][1]["A"] = "up"
    gs["bull"] = audit.group(case, b) | {"strict": True}
    score = audit.score_prediction(ans, gs, out)
    assert score["match"] == "second" and not score["first_hit"] and score["joint_credit"] == 0


def test_policy_permutations_and_threshold_boundaries():
    from research.identification_diagnostics import shuffle_check, meets

    results = {
        k: {"stance": "bull", "signature": sig} for k, sig in {"a": ["up", "flat"], "b": ["up", "up"]}.items()
    }
    guesses = {
        k: {"contrast": {"bull": {"paths": [dict(zip("AB", row["signature"]))]}}}
        for k, row in results.items()
    }
    audit_stats = shuffle_check(guesses, results, "contrast")
    assert audit_stats["identity_hits"] == 2 and audit_stats["mean_hits"] == 1
    assert audit_stats["histogram"] == {"0": 1, "2": 1}
    assert meets(-1, "inside", 1) and not meets(1, "above", 1)
    assert not meets(-1, "below", -1) and meets(0, "equal", 0)
