import json
import sys
from pathlib import Path
from statistics import median

from research.hypogen2.desk_v56 import replay as r
from research.hypogen2.desk_v56.snapshots import load, panels
from research_app.desk.inquiry import features, ratios


def run(priv, cache, v7, out):
    data = panels(priv)
    original = r.make_row
    built = {}

    def capture(d, report):
        row = original(d, report)
        built[row["code"], row["period"]] = features(
            d.packet.quarters, report["v3"], r.compare(d, report), report["shares_m"]
        )
        return row

    r.make_row = capture
    rows = []
    prior = {(v["code"], v["period"]): v for v in load(v7 / "full.json")}
    try:
        for g, panel in data.items():
            scored, _, frozen = r.evaluate(g, panel, 2)
            assert frozen == load(cache / (g + "2-frozen.json"))
            labels = {(x["code"], x["period"]): x["actual"] for x in scored}
            for a in frozen:
                c, t = a["code"], a["period"]
                old = prior[c, t]
                if not old["x"] or (g == "C" and t < "2026Q2"):
                    continue
                idx = next(i for i in r.PERIODS[g] if r.old.period_at(i) == t)
                try:
                    q = r.statement(panel[c], idx - 8)
                    assert (
                        q.period == str(int(t[:4]) - 2) + t[4:]
                        and str(q.published) <= a["cutoff"]
                    )
                    answer = ratios(q)
                except r.Blocked:
                    answer = None
                normal = max(
                    0.1,
                    median(
                        abs(r.statement(panel[c], j).eps) for j in range(idx - 4, idx)
                    ),
                )
                rows.append(
                    built[c, t]
                    | dict(
                        code=c,
                        period=t,
                        g=g,
                        answer=answer,
                        actual=labels.get((c, t)),
                        x=old["x"],
                        normal=normal,
                        y=old["y"],
                        direction=old["direction"],
                    )
                )
    finally:
        r.make_row = original
    print(len(rows), sum(i["answer"] is not None for i in rows))
    (out / "derived.json").write_text(json.dumps(rows, allow_nan=False))


if __name__ == "__main__":
    run(*(Path(p) for p in sys.argv[1:]))
