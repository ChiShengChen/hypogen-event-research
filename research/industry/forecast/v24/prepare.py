"""Recreate the transfer panel from archived SEC Company Facts. No network access."""

import argparse
from datetime import datetime
from pathlib import Path

from pydantic import ValidationError

from research.industry.forecast.v23.prepare import HERE as OLD
from research.industry.forecast.v23.prepare import event_for, read, save
from research_app import active_forecast as v
from research_app.sec_quarters import extract

HERE = Path(__file__).resolve().parent
GROUPS = {t: g for g, group in read(HERE / "groups.json").items() for t in group}
PRIOR = read(OLD / "2026-Q2" / "inputs.json")["cases"]
NEW = sorted(set(GROUPS) - PRIOR.keys())


def source(folder, ticker, item):
    return extract(
        (folder / f"{ticker}.json").read_bytes(),
        ticker,
        item["cik"],
        datetime.fromisoformat(item["captured_at"]),
    )


def prepare(folder):
    meta = read(folder / "metadata.json")
    cases, excluded = {}, {}
    for t in NEW:
        if "error" in meta[t]:
            excluded[t] = "SEC download failed"
            continue
        try:
            s = source(folder, t, meta[t])
        except ValidationError as exc:
            if exc.errors()[0]["type"] != "too_short":
                raise
            excluded[t] = "無符合條件的單季損益表"
            continue
        e = event_for(s, "2026-Q2")
        try:
            if not e:
                raise ValueError("無唯一事件季")
            history = sorted((q for q in s.quarters if q.filed <= e.filed), key=lambda q: q.end)
            current, _, base, past = v.context(history, e.published, None)
            if e != current or len(list(v.training(past, e.fp))) < 3:
                raise ValueError("事件季不符或不足三組配對")
            next_q = v.following(s.quarters, e)
            if (
                not next_q
                or next_q.published > s.captured_at
                or not 350 <= (next_q.end - base.end).days <= 380
            ):
                raise ValueError("無可核對的下一季")
        except ValueError as exc:
            excluded[t] = str(exc)
            continue
        cases[t] = s.model_copy(update={"quarters": history}).model_dump(mode="json", exclude_none=True)
    print(len(cases), excluded)
    out = HERE / "transfer" / "inputs.json"
    data = dict(cases=cases, excluded=excluded)
    if out.exists() and data != read(out):
        raise ValueError("Archived inputs changed")
    save(out, data)


def unseal(folder):
    from .study import lock

    dest = HERE / "transfer"
    if read(dest / "locked.json") != lock("transfer"):
        raise ValueError("Lock mismatch")
    answers = {}
    for t, item in read(dest / "inputs.json")["cases"].items():
        book = source(folder, t, item)
        if book.sha256 != item["sha256"]:
            raise ValueError("Raw source mismatch")
        answers[t] = v.following(book.quarters, event_for(book, "2026-Q2")).model_dump(
            mode="json", exclude_none=True
        )
    save(dest / "outcomes.json", answers)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "unseal"])
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    (prepare if args.action == "prepare" else unseal)(args.folder)
