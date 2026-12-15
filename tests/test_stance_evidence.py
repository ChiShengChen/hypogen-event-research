"""Exercise selection through report construction and the same cutoff as the reviewer."""

from pathlib import Path

import pytest

from research.adaptive_generation.v17.replay import Replay
from research_app.adapters import with_generation
from research_app.competing import DRAFT, Proposal, STANCE_LABELS
from research_app.research import build_report
from research_app.schema import Event
from research_app.stance_evidence import select, SUBSET_NOTE
from research_app.token_efficiency import V3

EXAMPLES = Path(__file__).resolve().parents[1] / "research_app" / "examples"


class Recorder(Replay):
    def __init__(self):
        super().__init__()
        self.instructions = []

    def _generate(self, schema, instruction, data):
        self.instructions.append(instruction)
        if schema is Proposal:
            visible = [item["id"] for item in data["evidence"]]
            self.responses[data["stance"]]["case"]["evidence_ids"] = [visible[0]]
            if data["stance"] == "bull":
                self.responses["bull"]["case"]["evidence_ids"] = ["asml-annual:competition"]
        return super()._generate(schema, instruction, data)


@pytest.mark.parametrize("version", ["v17", "v18", "v19", "v20"])
def test_visibility_and_review(monkeypatch, version):
    from research_app.competing import collect
    from research_app.research import build_context

    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "v3")
    engine = with_generation(Recorder(), version)
    event = Event.model_validate_json((EXAMPLES / "asml-q3.json").read_bytes())
    context = build_context(event)
    context["evidence"].append(dict(context["evidence"][0], id="fake", synthetic=True))
    _, audit = collect(engine, context)
    assert engine.identity["token_efficiency"] == V3
    assert len(engine.calls) == 5
    assert engine.instructions[:4] == [DRAFT + SUBSET_NOTE] * 4
    assert "bull" not in audit["drafts"]
    assert "未收到" in audit["gaps"]["bull"]
    full = [row["id"] for row in engine.calls[-1]["evidence"]]
    assert len(full) == 7 and "fake" not in full and "asml-q4:actual" not in full
    assert "asml-annual:competition" in full
    for call in engine.calls[:4]:
        selection = audit["stance_evidence"][call["stance"]]
        assert selection["included"] == [row["id"] for row in call["evidence"]]
        assert set(selection["included"]) | set(selection["omitted"]) == set(full)
        assert {"asml-q3:actual", "asml-q3:guidance", "asml-annual:supplier"} <= set(selection["included"])
    assert audit["stance_evidence"]["bull"]["included"] != audit["stance_evidence"]["bear"]["included"]


def test_short_report_and_legacy(monkeypatch):
    from research.adaptive_generation.v17.replay import read

    event = Event.model_validate(read("costco.json"))
    reports = []
    for setting in ("v2", "v3"):
        monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", setting)
        engine = with_generation(Replay(), "v17")
        reports.append(build_report(event, engine)["competition"])
    audit = reports[1].pop("stance_evidence")
    assert all(a["fallback"] == "short_packet" and not a["omitted"] for a in audit.values())
    assert reports[0] == reports[1]


def test_select_protects_counterevidence_and_unknown_context():
    texts = [
        "上季基準 15%", "訂單成長且需求回升", "成本和流失風險", "但訂單可撤回",
        "已交付 350 台", "其他事項", "人事公告", "新品亮相",
    ]
    packet = dict(event_text="產品銷售", evidence=[
        dict(id=str(i), quote=text, source="a", document_id="x") for i, text in enumerate(texts)
    ])
    rows, audit = select(packet, "bull")
    assert audit["included"] == ["0", "1", "2", "3", "4"]
    assert len(rows) < len(texts)
    for row in packet["evidence"]:
        row["quote"] = "unknown"
    for side in STANCE_LABELS:
        rows, audit = select(packet, side)
        assert audit["fallback"] == "missing_signal" and rows == packet["evidence"]


@pytest.mark.parametrize("discount,risk,choice", [("0", "32", "stance"), ("0.5", "32", "union"),
                                                  ("0", "10000", "full")])
def test_v4_switches_before_generation(monkeypatch, discount, risk, choice):
    from research_app.competing import collect
    from research_app.research import build_context

    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "v4")
    monkeypatch.setenv("RESEARCH_TOKEN_CACHE_DISCOUNT", discount)
    monkeypatch.setenv("RESEARCH_TOKEN_OMISSION_CHARS", risk)
    engine = with_generation(Recorder(), "v20")
    event = Event.model_validate_json((EXAMPLES / "asml-earnings.json").read_bytes())
    context = build_context(event)
    _, audit = collect(engine, context)
    assert len(engine.calls) == 5
    routing = audit["routing"]
    assert routing["choice"] == choice
    assert routing["cache_discount"] == engine.identity["token_cache_discount"] == float(discount)
    assert routing["omission_chars"] == engine.identity["token_omission_chars"] == int(risk)
    assert ("bull" in audit["drafts"]) == (choice != "stance")
    assert engine.calls[-1]["evidence"] == context["evidence"]
    for call, instruction in zip(engine.calls[:4], engine.instructions):
        panel = audit["stance_evidence"][call["stance"]]
        assert [row["id"] for row in call["evidence"]] == panel["included"]
        assert set(panel["protected"]) <= set(panel["included"])
        assert bool(panel["omitted"]) == instruction.endswith(SUBSET_NOTE)
    assert routing["candidates"][choice]["omitted"] == sum(
        len(panel["omitted"]) for panel in audit["stance_evidence"].values())


@pytest.mark.parametrize("key,bad", [("CACHE_DISCOUNT", "nan"), ("CACHE_DISCOUNT", "1.01"),
                                     ("CACHE_DISCOUNT", "-1"), ("OMISSION_CHARS", "-1")])
def test_v4_invalid_settings_isolated(monkeypatch, key, bad):
    from research_app.token_efficiency import configure

    monkeypatch.setenv("RESEARCH_TOKEN_" + key, bad)
    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "off")
    identity = {}
    configure(identity)
    assert not identity
    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "v4")
    with pytest.raises(ValueError):
        configure(identity)


@pytest.mark.parametrize("value,restored", [("0", False), ("160", True)])
def test_marginal_review_and_provenance(monkeypatch, value, restored):
    from research_app.competing import collect
    from research_app.research import build_context

    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "v5")
    monkeypatch.setenv("RESEARCH_TOKEN_VALUE_CHARS", value)
    monkeypatch.setenv("RESEARCH_TOKEN_CACHE_DISCOUNT", "0")
    engine = with_generation(Recorder(), "v20")
    context = build_context(Event.model_validate_json((EXAMPLES / "asml-q3.json").read_bytes()))
    context["evidence"].append(dict(context["evidence"][0], synthetic=True, id="fake"))
    _, audit = collect(engine, context)
    marginal = audit["routing"]["marginal"]
    assert engine.identity["token_value_chars"] == marginal["value_chars"] == int(value)
    assert audit["routing"]["choice"] == "stance"
    assert len(engine.calls) == 5
    assert engine.calls[-1]["evidence"] == context["evidence"][:-1]
    assert ("bull" in audit["drafts"]) == restored
    assert marginal["final"]["omitted"] == (2 if restored else 5)
    if restored:
        assert marginal["steps"][0]["restored"] == "asml-annual:competition"
        assert marginal["steps"][-1]["restored"] is None
    for call, instruction in zip(engine.calls[:4], engine.instructions):
        panel = audit["stance_evidence"][call["stance"]]
        assert panel["included"] == [r["id"] for r in call["evidence"]]
        assert "fake" not in panel["included"] + panel["omitted"]
        assert set(panel["protected"]) <= set(panel["included"])
        assert instruction.endswith(SUBSET_NOTE) == bool(panel["omitted"])


def test_marginal_recomputes_after_each_restoration():
    from research_app.marginal_value import expand

    rows = [dict(id=str(i), quote=q) for i, q in enumerate(
        ("demand", "new supplier", "supplier", "variable cost", "unrelated"))]
    packet = dict(event_text="supply chain", evidence=rows)

    def measure(panels):
        return dict(score=100 * len(panels["bull"]))

    result, audit = expand(packet, {"bull": rows[:1]}, measure, 110)
    assert [step["restored"] for step in audit["steps"]] == ["1", "3", None]
    assert audit["steps"][0]["offers"][0]["units"] == 2
    assert audit["steps"][1]["offers"][0]["units"] == 0
    assert result["bull"] == [rows[i] for i in (0, 1, 3)]
    packet["evidence"] = rows * 13
    assert expand(packet, result, measure, 110)[1]["skipped"] == "large_packet"


def test_marginal_config_scoped(monkeypatch):
    from research_app.token_efficiency import configure

    monkeypatch.setenv("RESEARCH_TOKEN_VALUE_CHARS", "-1")
    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "v4")
    configure({})
    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "v5")
    with pytest.raises(ValueError, match="VALUE_CHARS"):
        configure({})
