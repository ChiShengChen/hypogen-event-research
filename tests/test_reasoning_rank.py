"""Synthetic checks for the R2 pipeline. No live network or issuer fixtures."""

import json
from copy import deepcopy

import pytest

from research.hypogen2.reasoning_r2 import (
    blind,
    cohort,
    packets,
    score,
    sources,
    transfer,
)
from research.hypogen2.reasoning_r2.__main__ import HERE
from research_app.reasoning_lab import check, reason
from research_app.reasoning_rank import guarded_pick, loss, rank


@pytest.fixture
def history():
    return sources.read(HERE / "example.json")


def test_reproduce_medoid_and_forecast_scores(history):
    r = rank(history)
    prior = history["2025Q2"]
    anchor = r["cards"]["carry"]["forecast"]
    legacy = reason(
        {
            "p": history["2025Q1"],
            "last": history["2026Q1"],
            "prior": prior,
            "anchor": anchor,
        }
    )
    assert len(r["cards"]) == 6
    assert len(r["shocks"]) == 6
    assert sum(v["weight"] for v in r["cards"].values()) == pytest.approx(1)
    for k in "RCEO":
        assert r["cards"]["r1"]["forecast"][k] == pytest.approx(legacy["forecast"][k])
    for card in r["cards"].values():
        check(card["forecast"])
        assert card["robust"] == pytest.approx(
            0.75 * card["expected"] + 0.25 * card["max_regret"]
        )
        y = r["shocks"][card["worst"]]
        winner = r["cards"][card["challenger"]]
        assert card["max_regret"] == pytest.approx(
            loss(card["forecast"], y, prior["R"])
            - loss(winner["forecast"], y, prior["R"])
        )
    for metric, pick in r["picks"].items():
        assert r["cards"][pick][metric] == min(v[metric] for v in r["cards"].values())


def test_stress_one_dimension_and_scale(history):
    r = rank(history)

    def coords(x):
        return [x["R"], x["C"] / x["R"], x["E"] / x["R"]]

    for name, y in r["shocks"].items():
        for k, x, z in zip("RCE", coords(y), coords(r["center"])):
            if name[0] != k:
                assert x == pytest.approx(z)
    scaled = {t: {k: 10 * v for k, v in x.items()} for t, x in history.items()}
    other = rank(scaled)
    assert r["picks"] == other["picks"]
    for n in r["cards"]:
        assert other["cards"][n]["expected"] == pytest.approx(r["cards"][n]["expected"])


@pytest.mark.parametrize("bad", ["2026Q2", "2026Q3", "extra"])
def test_horizon_label_separation(history, bad):
    history[bad] = history["2026Q1"]
    with pytest.raises(ValueError):
        rank(history)


def test_next_quarter(history):
    with pytest.raises(ValueError):
        rank(history, quarter=3)
    history["2026Q2"] = history["2025Q2"]
    assert (
        rank(history, quarter=3)["cards"]["seasonal"]["forecast"] == history["2025Q3"]
    )
    with pytest.raises(ValueError):
        rank(history, quarter=4)


def test_guard_and_strict_ties():
    d = {
        "picks": {"robust": "x"},
        "cards": {
            "carry": {"history": [3, 2], "expected": 5, "max_regret": 7},
            "x": {"history": [2, 1], "expected": 4, "max_regret": 6},
        },
    }
    assert guarded_pick(d) == "x"
    for key in ("history", "expected", "max_regret"):
        altered = deepcopy(d)
        altered["cards"]["x"][key] = altered["cards"]["carry"][key]
        assert guarded_pick(altered) == "carry"


def filing(**fields):
    return dict(
        {
            "form": "10-Q",
            "fp": "Q1",
            "accn": "a",
            "start": "2026-01-01",
            "end": "2026-03-31",
            "filed": "2026-05-01",
        },
        **fields,
    )


def facts(*, change=None, missing=None, extra=None):
    d = {}
    for tag, value in [
        ("Revenues", 100e6),
        ("GrossProfit", 35e6),
        ("CostOfRevenue", 65e6),
        ("OperatingIncomeLoss", 11e6),
    ]:
        if missing == tag:
            continue
        row = filing(val=value)
        if change and tag == "OperatingIncomeLoss":
            row.update(change)
        rows = [row]
        if extra and tag == "Revenues":
            rows.append(filing(val=200e6, **extra))
        d[tag] = {"units": {"USD": rows}}
    return sources.encode({"cik": 1, "facts": {"us-gaap": d}})


def test_first_report_not_latest_or_ytd():
    for extra in (
        {"filed": "2026-08-01"},
        {"accn": "b", "filed": "2026-05-03"},
        {"start": "2025-10-01"},
    ):
        r = sources.extract(facts(extra=extra), "1")
        assert r["2026Q1"]["level"] == {"R": 100, "C": 65, "O": 11, "E": 24}
    assert (
        sources.extract(facts(missing="GrossProfit"), 1)["2026Q1"]["level"]["C"] == 65
    )
    assert not sources.extract(facts(extra={"filed": "2026-05-01"}), 1)


@pytest.mark.parametrize(
    "patch",
    [
        {"filed": "2026-06-01"},
        {"fp": "Q2"},
        {"form": "10-K"},
        {"accn": "b"},
        {"start": "2025-11-01"},
        {"filed": "2026-03-30"},
        {"end": "2026-02-28"},
    ],
)
def test_period_and_filing_boundaries(patch):
    assert not sources.extract(facts(change=patch), 1)


def test_reject_bad_issuer_and_conflicting_cost():
    with pytest.raises(ValueError):
        sources.extract(facts(), 2)
    d = json.loads(facts())
    d["facts"]["us-gaap"]["CostOfRevenue"]["units"]["USD"][0]["val"] = 1
    assert not sources.extract(sources.encode(d), 1)


@pytest.mark.parametrize("cik", ["../../blob", "1", "000000000Z", "000000000１"])
def test_reject_unsafe_identifier(tmp_path, cik):
    with pytest.raises(ValueError):
        sources.raw_file(tmp_path, cik)


def test_hash_and_no_overwrite(tmp_path):
    f = tmp_path / "0000000001.json"
    sources.put(f, {"case": 1})
    with pytest.raises(FileExistsError):
        sources.put(f, {"case": 2})
    with pytest.raises(ValueError, match="changed"):
        sources.adjudicate(
            tmp_path, [{"cik": "0000000001", "sha256": "bad", "status": "eligible"}]
        )
    with pytest.raises(ValueError):
        cohort.candidates(tmp_path, b"{}", b"tamper")


def test_target_and_ties(history):
    result = rank(history)
    item = {"ranking": result}
    best, f = score.evaluate(item, None, 100)
    assert not best and f("r1")["hit"] == 0 and f("r1")["loss"] is None
    y = result["cards"]["recent"]["forecast"]
    result["cards"]["carry"]["forecast"] = dict(y)
    best, f = score.evaluate(item, {"level": y}, 100)
    assert {"recent", "carry"} <= set(best)
    assert f("recent")["hit"] == f("carry")["joint"] == 1
    assert f(None)["hit"] == 0
    assert score.signs([0] * 3)["p"] == 1
    assert score.signs([1] * 4)["p"] == 0.125


def test_randomized_packet_shape_and_hidden_risk(history, monkeypatch):
    # The real tokenizer check is also run on every issued packet and on replay.
    monkeypatch.setattr(packets, "count", len)
    item = {
        "history": [packets.compact(history[k]) for k in sources.PAST],
        "key": dict(zip(packets.LETTERS, rank(history)["cards"])),
        "ranking": rank(history),
    }
    predictions = {f"F{i:02}": item for i in range(1, 37)}
    p = packets.materials(predictions)
    assert p[0] != p[2] and len(p[0]) == len(p[2])
    assert "max_regret" not in p[0] and "robust" not in p[2]
    example = [json.loads(x.splitlines()[1]) for x in (p[0], p[2])]
    assert example[0]["H"] == example[1]["H"]
    for letter in packets.LETTERS:
        assert example[0]["choices"][letter][:4] == example[1]["choices"][letter][:4]
    replies = {
        a: {k: ["A", "reason", "condition"] for k in list(predictions)[:32]}
        for a in packets.ARMS
    }
    packet, key = blind.reviews(predictions, replies, 0)
    assert len(packet) == 36
    assert sum("contradictory" in r["arms"].values() for r in key.values()) == 4
    assert all(len(row) == 4 for p in packet.values() for row in p["choices"].values())
    assert key != blind.reviews(predictions, replies, 1)[1]


def test_prelock_catches_mutation(tmp_path):
    for f in (
        "audit.json",
        "inputs.json",
        "predictions.json",
        "task0.txt",
        "task1.txt",
        "task2.txt",
        "task3.txt",
    ):
        (tmp_path / f).write_bytes(b"{}")
    sources.put(tmp_path / "pre.json", {})
    with pytest.raises(ValueError, match="seal"):
        blind.check_lock(tmp_path)


def test_transfer_does_not_replace_missing_source(tmp_path):
    sources.put(tmp_path / "inputs.json", {"x": {}, "y": {}})
    sources.put(tmp_path / "targets.json", {"x": None, "y": {"filed": "2026-09-01"}})
    transfer.freeze(tmp_path)
    assert sources.read(tmp_path / "next.json") == {"x": None, "y": None}
    (tmp_path / "next.json").write_text("{}")
    with pytest.raises(ValueError, match="changed"):
        transfer.study(tmp_path)


def test_visible_limit_and_invalid():
    assert packets.risk_code(0) == "000000"
    assert packets.risk_code(1e8) == "999999"
    assert not blind.valid(["F01", "Q", "choice", "test"])
    assert not blind.valid(["F01", "A", "a" * 27, "test"])
    assert not blind.valid(None)
