"""Join lagged statements to previously frozen Desk V6 forecasts, verify the old results."""

import json
import sys
from pathlib import Path

from research.hypogen2.desk_v56 import replay as r
from research.hypogen2.desk_v56.sensitivity import strict_panel
from research.hypogen2.desk_v56.snapshots import ROOT, digest, load, panels
from research_app.analyst_v2 import transition
from research_app.desk.turns import inputs


def prepare(source, cache, out):
    out.mkdir(exist_ok=True)
    raw = panels(source)
    for strict in (False, True):
        samples = []
        for g, base in raw.items():
            panel = strict_panel(g, base) if strict else base
            scores, _, frozen = r.evaluate(g, panel, 2)
            if not strict:
                path = cache / (g + "2-frozen.json")
                assert digest(path) == load(ROOT / "results.json")["frozen"][g + "2"]
                assert frozen == load(path) and scores == load(
                    cache / (g + "2-rows.json")
                )
            truth = {(s["code"], s["period"]): s["actual"] for s in scores}
            for row in frozen:
                c = row["code"]
                t = row["period"]
                i = next(j for j in r.PERIODS[g] if r.old.period_at(j) == t)
                hist = [r.statement(panel[c], j) for j in range(i - 4, i)]
                x = inputs(
                    hist,
                    row["v4"],
                    row["v6"],
                    row["scale"],
                    row["screen"],
                    row["x"]["sales"],
                )
                direction = (
                    "to_profit"
                    if round(row["last"], 2) < 0
                    else "to_loss"
                    if round(row["last"], 2) > 0
                    else "zero"
                )
                sign = 1 if direction == "to_profit" else -1
                sample = dict(
                    g=g,
                    code=c,
                    period=t,
                    direction=direction,
                    x=x,
                    screen=row["screen"],
                    method=row["method"],
                )
                for k in ("v4", "v6"):
                    sample[k] = transition(row["last"], row[k])
                    sample[k + "_distance"] = sign * row[k] / row["scale"] * 100
                actual = truth.get((c, t))
                sample["y"] = (
                    None
                    if actual is None or not x
                    else int(transition(row["last"], actual) == direction)
                )
                sample["observed"] = actual is not None
                samples.append(sample)
        print(
            "strict",
            strict,
            len(samples),
            sum(x["observed"] for x in samples),
            flush=True,
        )
        (out / ("strict.json" if strict else "full.json")).write_text(
            json.dumps(samples, allow_nan=False)
        )


if __name__ == "__main__":
    prepare(*(Path(x) for x in sys.argv[1:]))
