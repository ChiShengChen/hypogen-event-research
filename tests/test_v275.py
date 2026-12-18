"""Evidence weights are distinct from probabilities, budgets, and direct verification."""

import json
from copy import deepcopy
from decimal import Decimal as D

import pytest
from pydantic import ValidationError

from research.industry.forecast.v25 import study as example
from research.industry.forecast.v27 import lock
from research.industry.forecast.v27.holdout import prepare
from research.industry.forecast.v27.updates import experiment
from research_app import active_forecast as active
from research_app import adaptive_routing as route
from research_app import causal_model as causal
from research_app import evidence_update as update
from research_app import sequential_forecast as seq
from research_app.earnings import EarningsError

REQ, ASOF, CONTEXT = lock.request(lock.old.PRIOR["ADBE"])


@pytest.mark.parametrize("strategy,mode", [("v24", "half"), ("v22", "adaptive"), ("v27", "bogus")])
def test_mode_validation(strategy, mode):
    with pytest.raises(ValidationError):
        active.Request(strategy=strategy, snapshot=REQ.snapshot, adoption=mode)


def test_registered_contrasts_and_prior_compatibility():
    row = experiment.forecast(REQ, ASOF)
    archived = lock.checked(lock.old.read(lock.LOCK))["2026-Q2/ADBE"]
    assert row["trace"]["v27"] == archived["trace"]
    assert row["order"]["half"] == row["order"]["adaptive"] == row["order"]["ignore"] == row["order"]["v27"]
    assert row["eps"]["ignore"] == row["eps"]["v27_one"]
    anchor, step = row["steps"]
    assert anchor["alpha"] == "1" and 0 < D(step["alpha"]) < 1 and step["n"] >= 3
    for mode, alpha in [("adaptive", D(step["alpha"])), ("half", D(".5"))]:
        shift = D(row["eps"][mode]) - D(anchor["after"])
        assert abs(shift - alpha * (D(step["full_eps"]) - D(anchor["after"]))) < D(".00000002")
    assert D(row["nodes"]["revenue"]["probability"]) != D(row["nodes"]["revenue"]["static_probability"])


def test_historical_shrinkage_and_limit():
    samples = [(D(".01"), D(1), D(1))] * 3
    assert update.fraction(samples[:2], D("3"), D("5"))[0] == 0
    assert update.fraction(samples, D(0), D(1))[1]["reason"] == "no_change"
    assert update.fraction(samples, D(".01"), D("5"))[0] == D(3) / 7
    alpha, trace = update.fraction(samples, D("-2"), D(5))
    assert alpha == D(".025") and trace["cap_eps"] == "0.05" and trace["reason"] == "limited"


def test_dollars_net_and_tax_reconcile():
    a = active.baseline(CONTEXT[2])
    b = a | dict(tax_rate=D(".38"), gross_margin=D(".7"), revenue=a["revenue"] * 2, opex=a["opex"] * 2)
    mixed = update.combine(a, b, D(".4"))
    for func in (route.eps, lambda x: x["revenue"] * x["gross_margin"]):
        assert abs(func(mixed) - D(".6") * func(a) - D(".4") * func(b)) < D("1e-14")
    with pytest.raises(ValueError):
        update.combine(a, b | {"diluted_shares": D(1)}, D(".4"))


@pytest.mark.parametrize("budget", [0, 1, 2, 4])
def test_same_reads_including_deep_prefixes(monkeypatch, budget):
    seen = []
    signal = seq.signal

    def read(q, old, k):
        if q.accession == CONTEXT[0].accession:
            seen.append(k)
        return signal(q, old, k)

    req = REQ.model_copy(update={"budget": budget})
    expected = active.predict(req, ASOF)
    monkeypatch.setattr(seq, "signal", read)
    result = active.predict(req.model_copy(update={"adoption": "adaptive"}), ASOF)
    assert seen == list(expected["observed"]) == list(result["observed"])
    assert len(seen) <= budget and result["selection_verdict"] == expected["verdict"]
    assert result["total_cost_eps"] == expected["total_cost_eps"]
    if not seen:
        assert result["verdict"] == "defer" and result["routing"] is None
    if budget == 4:
        assert len(seen) >= 3
    for step in result["steps"]:
        assert 0 <= D(step["update"]["alpha"]) <= 1
        assert set(step["routing"]["nodes"]) <= set(seen[: step["number"]])
    if len(seen) > 1:
        assert (
            result["steps"][0]["routing"]["nodes"]["revenue"]["probability"]
            != result["routing"]["nodes"]["revenue"]["probability"]
        )


def test_no_hidden_or_future_data():
    raw = deepcopy(lock.old.PRIOR["ADBE"])

    def run():
        return active.predict(
            active.Request(snapshot=raw, strategy="v27", adoption="adaptive", budget=1, pool=REQ.pool), ASOF
        )

    original = run()
    raw["quarters"][-1].update(gross="5700000000", pretax="8", income_tax="1")
    raw["quarters"].append(lock.old.read(lock.old.OLD / "2026-Q2" / "outcomes.json")["ADBE"])
    assert run() == original


def test_failed_tax_probe_still_paid():
    raw = lock.old.read(lock.old.HERE / "transfer" / "inputs.json")["cases"]["SNPS"]
    req, cutoff, _ = lock.request(raw)
    f = active.predict(req.model_copy(update={"adoption": "adaptive"}), cutoff)
    first, second = f["steps"]
    assert (
        f["queries"] == 2 and second["update"]["reason"] == "unavailable" and second["update"]["alpha"] == "0"
    )
    assert first["routing"] == second["routing"] and first["after"] == second["after"]


def test_env_and_markdown(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_V22_SEC_DIR", str(tmp_path))
    monkeypatch.setenv("RESEARCH_FORECAST_STRATEGY", "v27")
    monkeypatch.setenv("RESEARCH_V27_ADOPTION", "adaptive")
    lock.old.save(tmp_path / "ADBE.json", lock.old.PRIOR["ADBE"] | {"captured_at": ASOF.isoformat()})
    result = active.configured("ADBE", ASOF)
    text = "\n".join(active.lines(result))
    assert result["adoption"] == "adaptive" and "採信比例" in text and "延續機率" in text


def test_weighted_direct_evidence_never_certifies_mechanism():
    plan = example.gpu()
    item = example.observation(plan, "fit", 80)
    assert "credibility" not in item.model_dump()

    def run(credit):
        return causal.evaluate(plan, [item.model_copy(update={"credibility": credit})])

    base = causal.evaluate(plan)
    assert run(0)["nodes"] == base["nodes"] and run(0)["next_check"] == base["next_check"]
    full = causal.evaluate(plan, [item])
    assert run(1)["nodes"] == full["nodes"]
    partial = run(0.5)
    step = partial["steps"][0]
    assert step["effective_reliability"] == pytest.approx(0.65)
    assert step["probability_before"] == pytest.approx(0.9)
    assert step["probability_after"] == pytest.approx(0.9 * 0.65 / (0.9 * 0.65 + 0.1 * 0.35))
    assert next(x for x in partial["nodes"] if x["id"] == "fit")["status"] == "unknown"
    assert partial["expected_eps"] not in (base["expected_eps"], full["expected_eps"])
    with pytest.raises(EarningsError):
        causal.evaluate(plan, [item.model_copy(update={"credibility": 0.4}), item])
    for bad in (-0.1, 1.1, True, "0.3"):
        with pytest.raises(ValidationError):
            causal.Finding.model_validate(item.model_dump() | {"credibility": bad})


def test_mask_all_taxonomies_and_unusable_statements():
    facts = {
        "Value": {
            "units": {
                "USD": [{"filed": "2026-05-31", "val": 5}, {"filed": "2026-06-01", "val": 99}, {"val": 13}]
            }
        }
    }
    raw = json.dumps({"cik": 1, "entityName": "", "facts": {"custom": facts}}).encode()
    masked = json.loads(prepare.mask(raw))
    assert masked["facts"]["custom"]["Value"]["units"]["USD"] == [{"filed": "2026-05-31", "val": 5}]
    assert prepare.screen(raw, "XYZ", "0000000001", ASOF) == ("no_usable_statements", None)


def test_subjective_credit_saved_and_exported(tmp_path):
    from io import BytesIO

    from fastapi.testclient import TestClient
    from openpyxl import load_workbook

    from research_app import causal_graph
    from research_app.adapters import Fixture
    from research_app.api import create_app
    from research_app.schema import Event
    from research_app.store import Store

    db = Store(tmp_path / "test.sqlite")
    event = Event(event_text="自研 ASIC 與 GPU 淨價", research_target="GPU", as_of="2024-09-30T12:00:00Z")
    rid = db.create(event, Fixture())["report_id"]
    draft = causal_graph.drafts(db.revision(rid, 1))[0]
    payload = example.gpu().model_dump(mode="json") | {k: draft[k] for k in ("card_id", "original_sha256")}
    root = f"/reports/{rid}/revisions/1/forecast-translation"
    with TestClient(create_app(db, Fixture())) as api:
        row = api.post(root + "/causal/register", json=payload).json()
        url = root + "/causal/" + row["id"] + "/update"
        finding = example.observation(example.gpu(), "fit", 80).model_dump(mode="json") | {"credibility": 0.5}
        result = api.post(url, json={"version": 0, "finding": finding}).json()
        assert result["events"][0]["finding"]["credibility"] == 0.5
        assert result["frozen"] == row["frozen"]
        assert result["current"]["steps"][0]["effective_reliability"] == pytest.approx(0.65)
        assert result["current"]["mechanism"] == "unverified"
        assert api.post(url, json={"version": 1, "finding": finding}).status_code == 422
        events = load_workbook(BytesIO(api.get(root + ".xlsx").content))["查證紀錄"]
        assert events["N2"].value == 0.5 and events["O2"].value == pytest.approx(0.65)
        assert events["P2"].value < events["Q2"].value


def test_holdout_is_disjoint_ordered_and_masked(tmp_path, monkeypatch):
    from research.industry.forecast.v27.holdout import experiment as holdout

    rows = holdout.load_inputs()
    assert len(rows) == 80 and not rows.keys() & lock.old.GROUPS.keys()
    assert all(
        q["filed"] < "2026-01-01"
        for p in holdout.pool().peers
        for q in p.snapshot.model_dump(mode="json")["quarters"]
    )
    ticker = next(iter(rows))
    rows[ticker]["quarters"][0]["filed"] = "2026-06-01"
    lock.save(tmp_path / "00.json", dict(cases=rows))
    monkeypatch.setattr(holdout, "INPUTS", tmp_path)
    with pytest.raises(ValueError, match="Future data"):
        holdout.load_inputs()
    lock.save(tmp_path / "01.json", dict(cases={ticker: rows[ticker]}))
    with pytest.raises(ValueError, match="Duplicate input"):
        holdout.load_inputs()


def test_frozen_labels_must_match_screen_and_quarter():
    from research.industry.forecast.v27.holdout import experiment as holdout
    from research.industry.forecast.v27.holdout import unseal

    forecasts = lock.old.read(holdout.LOCK)
    inputs = holdout.load_inputs()
    labels = lock.old.read(unseal.OUTCOMES)
    row = next(r for r in labels["cases"].values() if r["status"] == "matched")
    row["quarter"]["eps"] = "123"
    with pytest.raises(ValueError, match="fingerprint"):
        unseal.score(forecasts, inputs, labels)
    row["raw_sha256"] = "0" * 64
    labels["fingerprint"] = lock.digest(labels["cases"])
    with pytest.raises(ValueError, match="provenance"):
        unseal.score(forecasts, inputs, labels)
    labels = lock.old.read(unseal.OUTCOMES)
    row = next(r for r in labels["cases"].values() if r["status"] == "matched")
    row["quarter"]["fp"] = "Q3"
    labels["fingerprint"] = lock.digest(labels["cases"])
    with pytest.raises(ValueError, match="Ineligible target"):
        unseal.score(forecasts, inputs, labels)
