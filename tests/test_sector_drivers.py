import pytest
from research import sector_drivers as d


def test_factorial():
    rows = d.replay()
    assert all(abs(r["identity_gap"]) < 1e-7 for r in rows)
    results, parts, folds = d.analyze(rows)
    full = {r["mask"]: r for r in results if r["panel"] == "all"}
    assert full["DDD"]["joint"] == 15 / 128
    assert full["MMM"]["joint"] == 12 / 128
    assert full["DMM"]["R_bal"] == full["DDD"]["R_bal"]
    assert full["MMM"]["O_bal"] == pytest.approx(0.17986822)
    for r in parts:
        assert sum(r[k] for k in "RCE") == pytest.approx(r["delta"])
    by_name = {f["ticker"]: f for f in folds}
    for f in folds:
        for t in f["training"].split():
            assert by_name[t]["cutoff"] < f["cutoff"]
            assert by_name[t]["sector"] != f["sector"]
    assert d.choose([]) == "DDD"
