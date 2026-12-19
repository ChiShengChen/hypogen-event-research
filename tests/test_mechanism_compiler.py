"""The compiler checks arithmetic and provenance, never ratings or future observations."""

import asyncio
from copy import deepcopy
from fractions import Fraction

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from test_unified import ABSTAIN, CONTEXT, Model, check, configuration, post

from research.hypogen2.compiler import replay
from research_app import mechanism_compiler as mc
from research_app import mechanism_math as mm
from research_app.adapters import AdapterError, Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.store import Store

SAMPLES = {
    row["event"]["id"]: row for row in replay.read(replay.HERE / "programs.json")
}


def fixture(k="01a"):
    row = deepcopy(SAMPLES[k])
    return replay.report(row["event"]), row["program"]


def generate(k="01a", **updates):
    report, program = fixture(k)
    return mc.generate(report, None, mc.Program.model_validate(program | updates))


def test_replay_and_oracles():
    assert replay.run() == replay.read(replay.HERE / "results.json")


@pytest.mark.parametrize(
    "s",
    [
        "SUM(A)+1",
        "SUM(A)**SUM(B)",
        "SUM(A)//SUM(B)",
        "SUM().__class__",
        "SUM(A)[0]",
        "SUM(A); SUM(B)",
        "A+B",
        "SUM(A)+D",
        "SUM(A+C)",
        "SUM(A)/C",
        "SUM(A/C)",
        "SUM(SUM(A))",
        "SUM(D)",
        "SUM(F)",
        "MIN(A)",
        "GE(A,B)",
        "SUM(*A)",
        "SUM(A) or B",
        "(SUM(A)",
        "POS(" * 11 + "SUM(A)" + ")" * 11,
        "SUM(A)+SUM(B)*A",
    ],
)
def test_syntax_and_scope(s):
    _, p = fixture()
    cols = {v.symbol: v for v in mc.Program(**p).variables}
    with pytest.raises(EarningsError):
        mm.parse(s, cols)


@pytest.mark.parametrize(
    "u",
    ["%", "元%", "元/元", "元//件", "1", "10萬元", "百分點", "比值/人", "元/公斤/批"],
)
def test_ambiguous_units(u):
    with pytest.raises(EarningsError):
        mm.dimension(u)


def test_units_order_aggregation_and_exact_arithmetic():
    _, p = fixture()
    cols = {v.symbol: v for v in mc.Program(**p).variables}
    rows = [
        {"A": Fraction(a), "B": Fraction(b), "C": Fraction(c), "D": Fraction("0.1")}
        for a, b, c in ((20, 10, 3), (10, 8, 6))
    ]

    def evaluate(text):
        return mm.evaluate(mm.parse(text, cols), rows)

    assert evaluate("SUM(A)*D/SUM(C)") == Fraction(1, 3)
    assert evaluate("MEAN(A-B)") == 6
    assert evaluate("PEAK(MIN(A,B))") == 10
    assert evaluate("MAX(SUM(A),SUM(B))") == 30
    assert evaluate("GT(SUM(A),SUM(A),SUM(B))") == 0
    assert evaluate("GE(SUM(A),SUM(A),SUM(B))") == 18
    assert evaluate("SUM(POS(B-A))") == 0
    assert mm.parse("SUM(A)*D/SUM(C)", cols).unit == mm.dimension("元/小時")
    assert mm.parse("SUM(A)/SUM(B)", cols).unit == ()
    for text in ("SUM(A)/(SUM(B)-SUM(A))", "SUM(A)/POS(SUM(A)-SUM(A))"):
        with pytest.raises(EarningsError, match="分母"):
            evaluate(text)


@pytest.mark.parametrize(
    "operator,degree",
    [
        ("SUM(A)*D", 1),
        ("SUM(A*D)/SUM(C)", 1),
        ("SUM(A)*D*D", 2),
        ("POS(SUM(A)*D)", 2),
        ("PEAK(A*D)", 2),
        ("SUM(A)/D", 2),
        ("SUM(A)", 0),
        ("GT(SUM(A),SUM(B),SUM(A)*D)", 1),
        ("GE(D,D,SUM(A))", 2),
    ],
)
def test_affine_certificate_rejects_variable_switches(operator, degree):
    _, p = fixture()
    cols = {v.symbol: v for v in mc.Program(**p).variables}
    assert mm.degree(mm.parse(operator, cols), "D") == degree


def test_break_even_substitutions_and_threshold_equality():
    report, p = fixture("40a")
    compiled, _ = mc.bind(report["event_text"], mc.Program(**p))

    def rows(amount, d):
        return [compiled.constants | {"A": Fraction(amount), "D": Fraction(d)}]

    before = rows(1900000, 10)
    after = rows(2080000, 10)
    (root,) = mm.break_even(compiled, after, before)
    assert root["slope"] == "180000" and root["intercept"] == "-8320000"
    assert root["above"] == "upper"
    threshold = Fraction(root["exact"])
    for d in [0, 1, threshold - 1, threshold, threshold + 1, 10**9]:
        y = mm.evaluate(compiled.primary, rows(2080000, d)) - mm.evaluate(
            compiled.primary, rows(1900000, d)
        )
        assert y == Fraction(root["slope"]) * (d - threshold)
    (rev,) = mm.break_even(compiled, before, after)
    assert rev["exact"] == root["exact"] and rev["above"] == "lower"
    # Exactly at the threshold no retrospective discount is due.
    assert mm.evaluate(compiled.primary, rows(2000000, 10)) == 20000000
    nonlin = mc.Program.model_validate(
        p | {"formula": "POS(SUM(A)*D-GT(SUM(A),B,SUM(A))*C)"}
    )
    other, _ = mc.bind(report["event_text"], nonlin)
    assert not mm.break_even(other, after, before)
    restricted = mc.Program.model_validate(
        p | {"constraints": [{"op": "le", "left": "C", "right": "D"}]}
    )
    other, _ = mc.bind(report["event_text"], restricted)
    assert not mm.break_even(other, after, before)


def test_evidence_metadata_model_boundary_and_provenance():
    r, p = fixture()
    event = r["event_text"]
    r.update(
        event_text="【使用者貼上文字，來源待核對。】\n" + event,
        memory="PRIVATE",
        rank=0,
        feedback={"hit": True},
    )
    model = Model({"proposal": p, "gap": ""})
    result = mc.generate(r, model, mc.Generate())
    assert result["ready"] and result["calls"] == result["max_calls"] == 1
    assert model.calls == [
        (mc.PROMPT, {"issuer": r["target"], "period": r["horizon"], "event": event})
    ]
    assert "PRIVATE" not in str(result)
    assert result["compiler"]["divisors"] == ["SUM(C)"]
    for q in result["compiler"]["evidence"]:
        assert event[q["start"] : q["end"]] == q["quote"]
    assert mc.verify(r, result)
    r2 = r | {"as_of": "2025-01-02T00:00:00Z"}
    with pytest.raises(EarningsError):
        mc.verify(r2, result)
    p["variables"][0]["quote"] = "PRIVATE"
    assert not mc.generate(r, None, mc.Program(**p))["ready"]


@pytest.mark.parametrize(
    "bad",
    [
        None,
        ABSTAIN,
        {"proposal": None, "gap": "PRIVATE"},
        AdapterError("PRIVATE"),
        OSError("PRIVATE"),
        {"proposal": {"bad": "PRIVATE"}, "gap": ""},
    ],
)
def test_failures_are_bounded_no_leak(bad):
    r, p = fixture()
    model = Model(bad)
    result = mc.generate(r, model, mc.Generate())
    assert not result["ready"] and result["calls"] == 1 and not result["candidates"]
    assert "PRIVATE" not in str(result)
    assert not mc.generate(r | {"target": ""}, model, mc.Generate())["calls"]
    assert not mc.generate(r, Fixture(), mc.Generate())["calls"]
    assert (
        mc.generate(r, model, mc.Program(**p))["calls"] == 0 and len(model.calls) == 1
    )


@pytest.mark.parametrize(
    "original,replacement",
    [
        ("200萬套", "1200萬套"),
        ("200萬套", "200萬套以上"),
        ("200萬套", "約200萬套"),
        ("200萬套", "不超過200萬套"),
        ("200萬套", "１200萬套"),
        ("200萬套", "200萬套/月"),
        ("200萬套", "0.200萬套"),
        ("200萬套", "200萬套到300萬套"),
        ("200萬套", "200萬套、200萬套"),
        ("每套折讓4元", "每箱折讓4元"),
        ("每套折讓4元", "每套折讓4元至5元"),
        ("每套折讓4元", "若每套折讓4元"),
    ],
)
def test_no_partial_borrowing_or_speculative_constants(original, replacement):
    r, p = fixture("40a")
    r.update(event_text=r["event_text"].replace(original, replacement))
    result = mc.generate(r, None, mc.Program(**p))
    assert not result["ready"] and not result.get("formula_id")


def test_shape_and_aliases():
    report, p = fixture()
    for update in (
        {"source": ""},
        {"variables": p["variables"] * 2},
        {"expression": "SUM(A)"},
        {"formula": "A" * 129},
    ):
        with pytest.raises(ValidationError):
            mc.Program(**(p | update))
    for update in (
        {"label": "不明99元"},
        {"symbol": "B"},
        {"label": p["variables"][1]["label"]},
        {"quote": "無此欄位"},
    ):
        wrong = deepcopy(p)
        wrong["variables"][0].update(update)
        assert not mc.generate(report, None, mc.Program(**wrong))["ready"]
    assert not generate(formula="SUM(A)", unit="公斤", proxy="SUM(B)")[
        "ready"
    ]  # unused inputs
    assert not generate(impact="每月提高99元")["ready"]
    assert not generate(constraints=[{"left": "B", "op": "le", "right": "C"}])["ready"]
    assert not generate(constraints=[{"left": "C", "op": "requires", "right": "F"}])[
        "ready"
    ]


def test_unresolved_is_not_equivalence_and_flat_is_not_a_signal():
    result = generate(
        "11a",
        formula="SUM(A+B)",
        proxy="SUM(B+A)",
        unit="筆",
        variables=[v | {"unit": "筆"} for v in fixture("11a")[1]["variables"]],
    )
    assert result["ready"] and result["compiler"]["stress"]["status"] == "unresolved"
    assert not generate("11a", formula="SUM(A-A)")["ready"]
    assert not generate("11a", proxy="SUM(B-B)")["ready"]


def worksheet(pool, current, baseline, **other):
    return mc.Calculate.model_validate(
        {
            "pool_key": pool.get("key", "a" * 64),
            "formula_id": pool["formula_id"],
            "current": current,
            "baseline": baseline,
            "complete": True,
        }
        | other
    )


def test_ledger_is_local_and_does_not_accept_constants_or_bad_rows():
    r, _ = fixture("40b")
    p = generate("40b")
    row = {"id": "anon", "A": "1900000", "D": "10"}
    now = [row | {"A": "2080000"}]
    result = mc.compute(r, p, worksheet(p, now, [row]))
    assert result["delta"] == "1480000" and result["comparison"]["delta"] == "-6520000"
    assert result["break_even"][0]["exact"] == "16/9" and "anon" not in str(result)
    for bad in (
        row | {"A": "-1"},
        row | {"D": "1e4"},
        row | {"D": "11"},
        row | {"B": "1"},
        row | {"C": "3"},
        {"id": "x", "D": "10"},
    ):
        with pytest.raises(EarningsError):
            mc.compute(r, p, worksheet(p, [bad], [row]))
    with pytest.raises(EarningsError):
        mc.compute(r, p, worksheet(p, [row, row], [row]))
    for updates in ({"formula_id": "0" * 64}, {"complete": False}):
        with pytest.raises(EarningsError):
            mc.compute(r, p, worksheet(p, now, [row], **updates))
    with pytest.raises(ValidationError):
        worksheet(p, now, [row], complete=1)
    p["compiler"]["evidence"][1]["value"] = "1"
    with pytest.raises(EarningsError):
        mc.compute(r, p, worksheet(p, now, [row]))


def test_worksheet_denominators_and_support():
    for k, row in (
        ("11a", {"id": "x", "A": "0", "B": "2"}),
        ("01a", {"id": "x", "A": "1", "B": "2", "C": "4", "D": "1"}),
        ("01b", {"id": "x", "A": "2", "B": "1", "C": "0", "D": "1"}),
    ):
        r, _ = fixture(k)
        pool = generate(k)
        with pytest.raises(EarningsError):
            mc.compute(r, pool, worksheet(pool, [row], [row]))


def test_http_preview_register_observe_and_mcp(tmp_path):
    report, p = fixture()
    db = Store(tmp_path / "db")

    def create():
        return db.create(
            Event(
                event_text=report["event_text"],
                research_target=CONTEXT["issuer"],
                research_horizon=CONTEXT["period"],
                as_of="2025-01-01T00:00:00Z",
            ),
            Fixture(),
        )["report_id"]

    rid = create()
    path = f"/reports/{rid}/revisions/1/forecast-translation/unified"
    model = Model({"proposal": p, "gap": ""}, {"proposal": p, "gap": ""})
    with TestClient(create_app(db, model)) as api:
        assert api.post(path + "/compiler", json={"hint": "x"}).status_code == 422
        assert (
            api.post(
                path + "/compiler/manual", json=p | {"claimed_proof": True}
            ).status_code
            == 422
        )
        assert not model.calls
        manual = post(api, path + "/compiler/manual", p)
        pool = post(api, path + "/compiler", {})
        assert (
            pool["key"] != manual["key"] and manual["formula_id"] == pool["formula_id"]
        )
        assert len(model.calls) == 1
        plan = pool["candidates"][0]["plan"]
        baseline = {"id": "sensitive-id", "A": "10", "B": "8", "C": "2", "D": "3"}
        current = baseline | {"A": "14"}
        inputs = worksheet(pool, [current], [baseline]).model_dump()
        before = api.get(path).json()
        result = post(api, path + "/compiler/compute", inputs)
        assert result["delta"] == "6" and result["comparison"]["effect"] == "missed"
        assert api.get(path).json() == before and "sensitive-id" not in str(result)
        for changes in (
            {"formula_id": "0" * 64},
            {"pool_key": "a" * 64},
            {"formula": "SUM(B)"},
            {"complete": False},
        ):
            assert (
                api.post(path + "/compiler/compute", json=inputs | changes).status_code
                == 422
            )
        child = db.save_child(rid, 1, db.revision(rid, 1))
        other = path.replace("/revisions/1/", f"/revisions/{child}/")
        assert other != path
        assert api.post(other + "/compiler/compute", json=inputs).status_code == 422
        settings = configuration(pool)
        settings.update(settings=settings["settings"][:1], size=1)
        assert post(api, path + "/preview", settings)["state"]["next_id"] == "C1"
        assert (
            api.post(path + "/start", json=settings | {"confirmed": False}).status_code
            == 422
        )
        started = post(api, path + "/start", settings)
        obs = check(metric=plan["metric"], unit=plan["unit"])
        done = post(api, path + "/" + started["key"] + "/observe", obs)
        assert done["state"]["posterior"]["C1"] == pytest.approx(0.9)
        assert api.get(path).json()["sessions"][0]["state"] == done["state"]

    async def mcp():
        server = create_server(db, model)
        args = {"report_id": rid, "revision": 1}
        for _ in range(2):
            _, saved = await server.call_tool(
                "unified_compile", args | {"request_id": "compile-model-001"}
            )
            assert saved == pool
            _, saved = await server.call_tool(
                "unified_compile_manual",
                args | {"program": p, "request_id": "manual-compile-001"},
            )
            assert saved == manual
        _, work = await server.call_tool(
            "unified_compile_compute", args | {"inputs": inputs}
        )
        assert work == result

    asyncio.run(mcp())
    assert len(model.calls) == 2
