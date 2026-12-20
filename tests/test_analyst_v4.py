"""Checks independent of the external data subscription."""

import copy
import json
import os
from pathlib import Path

import pytest

from research.hypogen2.analyst_v4 import replay as r


def test_issuer_cumulative_tie_out_and_freeze():
    proof = r.read("issuer_check.json")
    current = [[100, 1, 1, 1, 1, 0.02] for _ in range(8)]
    for i, row in enumerate(proof):
        last = proof[i - 1]["ytd"] if i % 4 else [0] * 5
        current.append([row["ytd"][j] - last[j] for j in range(5)] + [0.01])
    original = copy.deepcopy(current)
    original[9][0] = 584233
    source = {"1904": {"quarters": original}}
    fresh = {"1904": current}
    corrected, changes = r.checked_panel(source, fresh)
    assert changes == [["1904", "2024Q2"]]
    assert source["1904"]["quarters"][9][0] == 584233
    assert corrected["1904"]["quarters"][9][0] == 10683651
    for field in range(6):
        bad = copy.deepcopy(fresh)
        bad["1904"][9][field] += 1
        with pytest.raises(ValueError):
            r.checked_panel(source, bad)


def test_roles_of_models_and_denominators():
    data = r.read("results.json")
    assert len(data["audit"]) == 180 and data["quarters"] == 480
    assert len(data["changed"]) == 5 and {c for c, _ in data["changed"]} == {"1904"}
    for budget, s in data["scores"].items():
        methods = s["arms"]
        assert {
            k: v for k, v in methods["original"].items() if k != "methods"
        } == r.read("../analyst_v3/extension.json")["scores"][budget]["all"]
        assert [methods[k]["matched_eps_n"] for k in r.ARMS] == [46, 46, 74, 89, 90]
        assert s["pairs"]["original_to_weighted"]["lost"]["n"] == 0
        assert methods["weighted"]["all_screen"] == methods["corrected"]["all_screen"]
        for i, k in enumerate(r.ARMS):
            hist = methods[k]["methods"]
            assert (
                hist["implied_median"] + hist.get("reported", 0)
                == methods[k]["matched_eps_n"]
            )
            assert sum(hist.values()) == 180
            assert {
                name: sum(x[i] == name for x in data["audit"].values()) for name in hist
            } == hist
    assert [k for k, v in data["audit"].items() if v[3] != v[4]] == ["1301-2025Q3"]


def test_bad_snapshots_rejected_before_replay(tmp_path):
    bad = tmp_path / "invalid.json"
    bad.write_text("{}")
    with pytest.raises(ValueError, match="wrong V3"):
        r.main([bad, bad, bad])


def test_private_panel_when_supplied():
    path = os.environ.get("HYPOGEN_V4_SNAPSHOTS")
    if not path:
        pytest.skip("requires 3 local financial snapshots")
    files = [
        Path(path) / p for p in ("panel.json", "single_quarters.json", "owners.json")
    ]
    assert r.main(files) == json.loads((r.ROOT / "results.json").read_text())


def test_source_registry_shape_and_offline_links():
    from research.hypogen2.analyst_v4.release import report
    from research_app.tw_earnings import check_link

    registry = r.read("sources.json")
    assert len(registry) == 20
    for record in registry.values():
        assert set(record["ytd"]) == {r.old.period_at(i) for i in range(4, 15)}
        for year in range(2023, 2026):
            assert record["ytd"][str(year) + "Q1"] != record["ytd"][str(year) + "Q2"]
        for group in record.values():
            for url in group.values():
                check_link(url)
    assert "__DATA__" not in report()
    assert "fetch(" not in report()
