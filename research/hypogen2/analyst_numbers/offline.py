"""Build a local, read-only interactive report for the four historical examples."""

import json
from pathlib import Path

from research_app.tw_workbench import analyst_example

from .replay import CODES

WEB = Path(__file__).resolve().parents[3] / "research_app" / "web"


def render():
    data = {code: analyst_example(code, "review") for code in CODES}
    encoded = json.dumps(
        data, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).replace("<", "\\u003c")
    html = (WEB / "analyst-numbers.html").read_text(encoding="utf-8")
    for file in ("tw-earnings.css", "analyst-numbers.css"):
        css = (WEB / file).read_text(encoding="utf-8")
        html = html.replace(
            f'<link rel="stylesheet" href="/workbench-assets/{file}">',
            f"<style>{css}</style>",
        )
    script = (WEB / "analyst-numbers.js").read_text(encoding="utf-8")
    html = html.replace(
        '<script type="module" src="/workbench-assets/analyst-numbers.js"></script>', ""
    )
    return html.replace(
        "</body>",
        f'<script type="application/json" id="examples">{encoded}</script><script>{script}</script></body>',
    )


if __name__ == "__main__":
    print(render())
