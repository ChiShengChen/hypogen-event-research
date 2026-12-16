"""Post hoc reconciliation only. Regenerate all V24 locks before opening the frozen outcomes."""

import json
from decimal import Decimal as D
from decimal import localcontext

from research.industry.forecast.v24 import study as prior
from research_app.causal_bridge import accounting
from research_app.economic_forecast import review

from .study import HERE


def run():
    path = prior.HERE / "transfer"
    raw = prior.read(path / "inputs.json")["cases"]
    locked = prior.read(path / "locked.json")
    assert prior.digest(locked["cases"]) == locked["fingerprint"]
    forecasts = {}
    with localcontext() as ctx:
        ctx.prec = 60
        for t, book in raw.items():
            req = prior.v.Request(strategy="v24", snapshot=book, pool=prior.pool_for(t))
            forecast = prior.v.predict(req, req.snapshot.quarters[-1].published)
            assert prior.digest(forecast) == locked["cases"][t]["trace"]
            review(forecast, req.snapshot)
            forecasts[t] = forecast
    outcomes = prior.read(path / "outcomes.json")
    cases = {}
    for t, f in forecasts.items():
        book = raw[t]
        snapshot = prior.v.Snapshot.model_validate({**book, "quarters": [*book["quarters"], outcomes[t]]})
        actual = prior.v.resolve(f, snapshot)
        result = accounting({"id": locked["cases"][t]["trace"], "forecast": f, "actual": actual})
        for focus in ("forecast", "actual"):
            row = result[focus]
            assert sum(D(x) for x in row["parts"].values()) == D(row["delta"])
        cases[t] = dict(
            **result,
            verdict=f["verdict"],
            direction_hit=actual["verdict_hit"],
            filing=actual["source"]["source"],
        )
    hits = [t for t, c in cases.items() if c["direction_hit"]]
    return {
        "mode": "post_hoc_accounting_only",
        "frozen": locked["fingerprint"],
        "n": len(cases),
        "decided": sum(c["direction_hit"] is not None for c in cases.values()),
        "direction_hits": hits,
        "hits_with_opposite_operating_component": [t for t in hits if cases[t]["opposite"]],
        "cases": cases,
    }


if __name__ == "__main__":
    result = run()
    print({k: v for k, v in result.items() if k != "cases"})
    (HERE / "audit.json").write_text(
        json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
