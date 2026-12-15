"""Run prepare, lock and score separately. lock reads no future filings."""

import argparse
import json
import re
from datetime import datetime, timezone
from decimal import Decimal as D
from decimal import localcontext
from pathlib import Path
from random import Random

from research_app import active_forecast as v
from research_app.earnings_baseline import fmt, statement
from research_app.enrichment import digest
from research_app.sec_quarters import Quarter, Snapshot, extract

HERE = Path(__file__).resolve().parent
ORDER = re.findall(r"\b[A-Z]{2,5}\b", (HERE / "PLAN.md").read_text().split("**事件")[0])
ARMS = ["none", *v.DRIVERS, "uniform", "active", "all"]


def save(name, obj):
    (HERE / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def read(name):
    return json.loads((HERE / name).read_text())


def prepare(folder, year=2025):
    """Project out only the pre-cutoff quarters before exposing data to the policy."""
    included, skipped = {}, {}
    tickers = ORDER if year == 2025 else json.loads((HERE.parent / "inputs.json").read_text())["cases"]
    for ticker in tickers:
        path = folder / (ticker + ".json")
        if not path.exists():
            skipped[ticker] = "無本機 SEC 快照"
            continue
        raw = path.read_bytes()
        cik = str(json.loads(raw)["cik"]).zfill(10)
        try:
            snapshot = extract(raw, ticker, cik, datetime.fromtimestamp(path.stat().st_mtime, timezone.utc))
            event = v.unique(q for q in snapshot.quarters if q.filed.year == year and q.fp == "Q1")
            if not event:
                raise ValueError(f"無唯一合格的 {year} 年申報第一財季")
            rows = sorted([q for q in snapshot.quarters if q.filed <= event.filed], key=lambda q: q.end)
            _, _, _, history = v.context(rows, event.published, None)
            if len(list(v.training(history, "Q1"))) < 3:
                raise ValueError("少於三組歷史樣本")
            if not v.following(snapshot.quarters, event):
                raise ValueError("無可核對的下一季 10-Q")
        except ValueError as e:
            skipped[ticker] = (
                str(e)
                if isinstance(e, v.EarningsError) or type(e) is ValueError
                else "缺完整可對帳的單季財報"
            )
            continue
        included[ticker] = snapshot.model_copy(update={"quarters": rows}).model_dump(mode="json")
        if len(included) == 20:
            break
    save("inputs.json", dict(cases=included, excluded=skipped))


def lock():
    cases = read("inputs.json")["cases"]
    locked = {}
    for ticker, raw in cases.items():
        s = Snapshot.model_validate(raw)
        as_of = s.quarters[-1].published
        event, previous, base, _ = v.context(s.quarters, as_of, None)
        result = v.predict(v.Request(snapshot=s), as_of)
        with localcontext() as ctx:
            ctx.prec = 60
            inputs = v.baseline(base)
            forecasts = dict(none=statement(inputs)["eps"], active=result["rows"]["eps"]["revised"])
            for d in [*v.DRIVERS, "all"]:
                model, _, _ = v.apply_signal(inputs, event, previous, v.DRIVERS if d == "all" else [d])
                forecasts[d] = statement(model)["eps"]
        locked[ticker] = dict(forecast=result, predictions=forecasts)
    return dict(fingerprint=digest(locked), cases=locked)


def unseal(folder):
    records = read("locked.json")
    assert records == lock()
    targets = {}
    for ticker, case in records["cases"].items():
        f = case["forecast"]
        raw = (folder / (ticker + ".json")).read_bytes()
        s = extract(raw, ticker, f["cik"], datetime.fromisoformat(f["captured_at"]))
        assert s.sha256 == f["snapshot_sha256"]
        event = next(q for q in s.quarters if q.end.isoformat() == f["sources"]["event"]["period_end"])
        targets[ticker] = v.following(s.quarters, event).model_dump(mode="json")
    save("outcomes.json", targets)


def score(records, outcomes):
    cases = {}
    for ticker, entry in records["cases"].items():
        forecast = entry["forecast"]
        raw = read("inputs.json")["cases"][ticker]
        actual = Quarter.model_validate(outcomes[ticker])
        s = Snapshot.model_validate(raw | {"quarters": [outcomes[ticker]]})
        result = v.resolve(forecast, s)
        errors = {k: abs(actual.eps - D(y)) for k, y in entry["predictions"].items()}
        errors["uniform"] = sum(errors[d] for d in v.DRIVERS) / 3
        assert fmt(errors["none"] - errors["active"]) == result["residuals"]["eps"]["improvement"]
        cases[ticker] = dict(
            selected=forecast["selected"],
            queries=forecast["queries"],
            actual=fmt(actual.eps),
            predictions=entry["predictions"],
            errors={k: fmt(e) for k, e in errors.items()},
            source=result["source"],
            improvement=result["residuals"]["eps"]["improvement"],
        )
    n = len(cases)
    rng = Random(22)
    samples = [rng.choices(range(n), k=n) for _ in range(10000)]
    summary = {}
    for arm in ARMS:
        diff = [float(c["errors"][arm]) - float(c["errors"]["active"]) for c in cases.values()]
        draws = sorted(sum(diff[i] for i in sample) / n for sample in samples)
        summary[arm] = dict(
            mae=round(sum(float(c["errors"][arm]) for c in cases.values()) / n, 6),
            queries=dict(none=0, all=3, active=sum(c["queries"] for c in cases.values()) / n).get(arm, 1),
            active_gain=round(sum(diff) / n, 6),
            gain_ci95=[round(draws[i], 6) for i in (249, 9749)],
            active_wins=sum(d > 0 for d in diff),
            ties=diff.count(0),
            active_losses=sum(d < 0 for d in diff),
        )
    return dict(n=n, fingerprint=records["fingerprint"], summary=summary, cases=cases)


def matched(results):
    """Descriptive check added after opening the 2025 outcomes. Keep the query mask fixed."""
    rows = results["cases"]
    excluded = sorted(rows, key=lambda k: -D(rows[k]["improvement"]))[:2]

    def mean(names, arm):
        def key(c):
            return ("revenue" if c["queries"] else "none") if arm == "matched_revenue" else arm

        return fmt(sum(D(rows[k]["errors"][key(rows[k])]) for k in names) / len(names))

    return dict(
        matched_revenue_mae=mean(list(rows), "matched_revenue"),
        queries=sum(c["queries"] for c in rows.values()),
        removed=excluded,
        trimmed_mae={
            a: mean([k for k in rows if k not in excluded], a)
            for a in ("none", "active", "matched_revenue", "revenue")
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["prepare", "lock", "unseal", "score", "verify"])
    p.add_argument("--folder", type=Path)
    p.add_argument("--year", type=int, choices=[2025, 2026], default=2025)
    args = p.parse_args()
    if args.year == 2026:
        HERE = HERE / "later"
        HERE.mkdir(exist_ok=True)
    if args.stage == "prepare":
        prepare(args.folder, args.year)
    elif args.stage == "lock":
        save("locked.json", lock())
    elif args.stage == "unseal":
        unseal(args.folder)
    else:
        records = lock()
        assert read("locked.json") == records
        results = score(records, read("outcomes.json"))
        if args.stage == "score":
            save("results.json", results)
            save("matched.json", matched(results))
        else:
            assert results == read("results.json")
            assert matched(results) == read("matched.json")
        print(results["n"], results["summary"])
