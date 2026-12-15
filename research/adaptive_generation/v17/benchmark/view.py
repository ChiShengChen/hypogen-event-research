"""Refresh just the data island of the offline comparison."""

import json
from .design import EVENTS, HERE, facts
from .diagnostic import audit
from .replay import run, displayed
from .score import decode, evaluate

PAGE = HERE / "Hypogen_V17_Benchmark.html"
START = '<script type="application/json" id="data">'


def contents():
    answers, ratings, scores = run(), decode(), evaluate()
    data = dict(
        summary=scores["full"],
        audit=audit(),
        cases={
            k: dict(
                facts=facts(k),
                arms={
                    v: dict(cards=displayed(row), ratings=ratings[k][v])
                    for v, row in answers[k].items()
                },
            )
            for k in EVENTS
        },
    )
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("<", r"\u003c")


def updated():
    pre, body = PAGE.read_text(encoding="utf-8").split(START)
    _, post = body.split("</script>", 1)
    return pre + START + contents() + "</script>" + post


if __name__ == "__main__":
    PAGE.write_text(updated(), encoding="utf-8")
