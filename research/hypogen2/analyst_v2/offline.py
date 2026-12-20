"""Standalone historical reviewer. All outcomes are embedded, never a blind test."""

import json
from pathlib import Path

from . import stability
from .replay import evaluate

WEB = Path(__file__).resolve().parents[3] / "research_app" / "web"


def render():
    predictions, scores, summary = evaluate()
    cases = {
        f"{s['code']}-{s['period']}-{s['budget']}": {**f, "review": s}
        for f, s in zip(predictions, scores, strict=True)
    }
    data = json.dumps(
        {
            "cases": cases,
            "summary": summary,
            "stability": stability.evaluate(predictions, scores),
        },
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).replace("<", "\\u003c")
    html = (WEB / "analyst-v2.html").read_text(encoding="utf-8")
    for name in ("tw-earnings.css", "analyst-v2.css"):
        css = (WEB / name).read_text(encoding="utf-8")
        html = html.replace(
            f'<link rel="stylesheet" href="/workbench-assets/{name}">',
            f"<style>{css}</style>",
        )
    js = (WEB / "analyst-v2.js").read_text(encoding="utf-8")
    html = html.replace(
        '<script type="module" src="/workbench-assets/analyst-v2.js"></script>', ""
    )
    return html.replace(
        "</body>",
        f'<script type="application/json" id="examples">{data}</script><script>{js}</script></body>',
    )


if __name__ == "__main__":
    print(render())
