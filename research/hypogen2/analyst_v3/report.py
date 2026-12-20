"""Build a standalone Traditional Chinese report without any raw company financials."""

import json

from research_app.desk.examples import example
from research_app.desk.workflow import Submission, generate

from .stability import ROOT, cohorts


def build():
    names = {
        "2330": "台積電",
        "2303": "聯電",
        "2408": "南亞科",
        "2454": "聯發科",
        "2337": "旺宏",
        "2409": "友達",
    }
    extra = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
    names.update({code: r["name"] for code, r in extra.items()})
    demo = []
    for k in range(4):
        sub = Submission(request_id="offline-synthetic", **{**example(), "budget": k})
        out = generate(sub, [])
        demo.append(
            {
                "eps": out["v3"]["eps"],
                "gross": out["v3"]["gross_pct"],
                "threshold": out["point_turn"]["gross_zero_pct"],
                "lead": out["drivers"]["lead"],
                "status": out["drivers"]["status"],
            }
        )
    data = {
        "panels": cohorts(),
        "names": names,
        "sources": extra,
        "demo": demo,
        "stability": json.loads((ROOT / "stability.json").read_text(encoding="utf-8")),
    }
    payload = json.dumps(
        data, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).replace("<", r"\u003c")
    return (
        (ROOT / "report.template.html")
        .read_text(encoding="utf-8")
        .replace("/*DATA*/", payload)
    )


if __name__ == "__main__":
    print(build())
