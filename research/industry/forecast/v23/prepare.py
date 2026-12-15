"""Prepare inputs up to the event 10-Q. Keep third-quarter answers in the source archive until lock."""

import argparse
import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from research_app import active_forecast as v
from research_app.sec_quarters import extract

HERE = Path(__file__).resolve().parent
PANELS = ("2025-Q1", "2026-Q1", "2025-Q2", "2026-Q2")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def originals(folder):
    records = read(HERE.parent / "v22/inputs.json")["cases"]
    for ticker, row in records.items():
        raw = (folder / f"{ticker}.json").read_bytes()
        if sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError(f"Original SEC download changed for {ticker}")
        yield extract(raw, ticker, row["cik"], datetime.fromisoformat(row["captured_at"]))


def event_for(snapshot, panel):
    year, fp = panel.split("-")
    return v.unique(q for q in snapshot.quarters if q.filed.year == int(year) and q.fp == fp)


def prepare(folder):
    later = read(HERE.parent / "v22/later/inputs.json")["cases"]
    panels = {name: {"cases": {}, "excluded": {}} for name in PANELS}
    for s in originals(folder):
        for panel, data in panels.items():
            if panel == "2026-Q1" and s.issuer not in later:
                continue
            event = event_for(s, panel)
            try:
                if not event:
                    raise ValueError("無唯一事件季申報")
                history = sorted((q for q in s.quarters if q.filed <= event.filed), key=lambda q: q.end)
                _, _, base, past = v.context(history, event.published, None)
                if len(list(v.training(past, event.fp))) < 3:
                    raise ValueError("不足三組歷史配對")
                future = v.following(s.quarters, event)
                if (
                    not future
                    or not 350 <= (future.end - base.end).days <= 380
                    or future.published > s.captured_at
                ):
                    raise ValueError("無可核對的下季申報")
            except ValueError as exc:
                data["excluded"][s.issuer] = str(exc)
                continue
            data["cases"][s.issuer] = s.model_copy(update={"quarters": history}).model_dump(
                mode="json", exclude_none=True
            )
    for panel, data in panels.items():
        print(panel, len(data["cases"]), data["excluded"])
        save(HERE / panel / "inputs.json", data)


def unseal(folder):
    from .study import lock

    for panel in PANELS:
        if read(HERE / panel / "locked.json") != lock(panel):
            raise ValueError("Forecast lock mismatch")
    books = list(originals(folder))
    for panel in PANELS:
        tickers = read(HERE / panel / "inputs.json")["cases"]
        outcomes = {
            s.issuer: v.following(s.quarters, event_for(s, panel)).model_dump(mode="json", exclude_none=True)
            for s in books
            if s.issuer in tickers
        }
        save(HERE / panel / "outcomes.json", outcomes)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("prepare", "unseal"))
    p.add_argument("folder", type=Path)
    args = p.parse_args()
    (prepare if args.action == "prepare" else unseal)(args.folder)
