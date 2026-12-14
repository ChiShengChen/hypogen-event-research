"""A synthetic regression suite and a separate, blinded fixed-document task exporter."""
from __future__ import annotations

import argparse
import csv
import json
import random
from decimal import Decimal
from pathlib import Path

from research import counterfactual as cf
from research_app.schema import Document, Event

DAY = "2026-01-05T12:00:00Z"
VARIANTS = ("base", "flip", "irrelevant", "missing")
N = 8


def sample(kind: str, index: int, *, noise=1000) -> tuple[cf.Case, str, Decimal, Decimal]:
    """Set analytically known break-even points without calling the implementation under test."""
    i = index
    volume = 100 * (i + 1)
    if kind == "disposal":
        # At p = c + 2, fixed savings net of recurring expenses equal 2Q.
        fixed = dict(Q=volume, c=8 + i, F=3 * volume)
        key, pivot, step, other, centre = "p", Decimal(10 + i), Decimal(1), "T", volume
        basis = "保有工廠並繼續自製相同數量"
    elif kind == "refinancing":
        # At r = s - 0.01, savings exactly pay the new annual expense.
        fixed = dict(D=100 * volume, R=100 * volume, s=Decimal("0.05") + Decimal(i) / 1000)
        key, pivot, step, other, centre = "r", fixed["s"] - Decimal(".01"), Decimal(".005"), "A", volume
        basis = "維持原本金與舊票息，無新增年費"
    elif kind == "supply":
        # At P = v + 3, the contribution covers fixed cost 2Q and displacement Q.
        fixed = dict(Q=volume, v=10 + i, K=2 * volume)
        key, pivot, step, other, centre = "P", Decimal(13 + i), Decimal(1), "L", volume
        basis = "不承接新訂單並保留原業務"
    else:
        raise ValueError("unknown template")
    name = f"fixture-{kind}-{i}"
    ranges = {k: (v, v) for k, v in fixed.items()}
    ranges[other] = (centre - 10, centre + 10)
    ranges[key] = (pivot - 2 * step, pivot + 2 * step)
    text = " ".join(f"{k} = {lo} to {hi} ." for k, (lo, hi) in ranges.items())
    doc = Document(id="start", synthetic=True, kind="disclosure", source="fixture:initial", published_at=DAY, obtained_at=DAY,
                   paragraphs={"1": text, "2": f"Unrelated noncash adjustment = {noise} ."})
    event = Event(event_text="比較同年同口徑的增量方向。票息率為小數，一次性調整不影響經常性結果。",
                  research_target=name, as_of=DAY, documents=[doc])
    queries = []
    for symbol, split in [(key, pivot), (other, centre)]:
        rising = symbol in {"P", "r", "A"}
        queries.append(cf.Query(id=f"check-{symbol}", field=symbol,
                                question=f"比較{cf.VARIABLES[kind][symbol]}與 {split}。",
                                split=split, high_if_positive=.8 if rising else .2,
                                high_if_negative=.2 if rising else .8, availability=.9, cost=1))
    if i % 2:
        queries.reverse()
    case = cf.Case(id=name, kind=kind, event=event, period="FY2026", currency="USD", quantity_unit="lot",
                   baseline=basis, inputs={k: cf.Input(low=a, high=b, reference="start:1")
                                           for k, (a, b) in ranges.items()},
                   queries=queries, scale=volume * 2, budget=1, synthetic=True)
    return case, key, pivot, step


def observation(case: cf.Case, field: str, amount: Decimal) -> cf.Reading:
    doc = Document(id="answer", synthetic=True, kind="disclosure", source=f"fixture:read-{field}", published_at=DAY,
                   obtained_at=DAY, paragraphs={"1": f"FY2026 {field} = {amount} {case.unit(field)} ."})
    return cf.Reading(query_id=f"check-{field}", issuer=case.event.research_target, period=case.period,
                      field=field, unit=case.unit(field), document=doc, paragraph="1", quality="direct",
                      bounds=cf.Bounds(low=amount, high=amount))


def fixtures():
    for kind in cf.VARIABLES:
        for i in range(N):
            for variant in VARIANTS:
                case, field, pivot, step = sample(kind, i, noise=500000 if variant == "irrelevant" else 1000)
                above = (i % 2 == 0) != (variant == "flip")
                reading = None if variant == "missing" else observation(case, field, pivot + (step if above else -step))
                positive = above != (kind == "disposal")
                truth = "unknown" if not reading else "positive" if positive else "negative"
                # Do not encode variant or case order in the exported task id.
                token = cf.digest({"case": case.id, "version": variant})[:16]
                yield token, variant, case, reading, truth


def blind():
    """Common documents, no likelihoods, split values, derived answers, sibling IDs or variant names."""
    tasks = []
    for token, _, case, reading, _ in fixtures():
        tasks.append({"id": token, "period": case.period, "currency": case.currency,
                      "task": case.event.event_text, "target": cf.MECHANISMS[case.kind][0],
                      "baseline": case.baseline, "definitions": cf.VARIABLES[case.kind],
                      "initial": case.event.documents[0].paragraphs,
                      "additional": reading.document.paragraphs if reading else {},
                      "choices": ["positive", "negative", "flat", "unknown"]})
    random.Random(20261214).shuffle(tasks)
    return tasks


def score(answers: dict | None = None) -> tuple[dict, list]:
    """The built-in run uses its own selector. Imported answers are a distinct fixed-evidence task."""
    rows = {}
    ids = set()
    for token, variant, case, reading, truth in fixtures():
        ids.add(token)
        row = rows.setdefault(case.id, {"id": case.id, "kind": case.kind})
        if answers is None:
            sealed = cf.plan(case)
            if reading and reading.query_id != sealed["selected"]:
                reading = None
            result = cf.update(case, sealed, reading)
            pred = result["after"]["direction"]
            row[variant + "_query"] = sealed["selected"]
        else:
            pred = answers.get(token)
        row[variant] = pred
        row[variant + "_ok"] = pred == truth
    if answers is not None and set(answers) - ids:
        raise ValueError("unexpected task IDs")
    for r in rows.values():
        r["all_correct"] = all(r[v + "_ok"] for v in VARIANTS)
    return ({"mode": "synthetic-selector" if answers is None else "fixed-evidence",
             "events": len(rows), "tasks": len(ids),
             "correct": {v: sum(r[v + "_ok"] for r in rows.values()) for v in VARIANTS},
             "all_correct": sum(r["all_correct"] for r in rows.values()),
             "unanswered": sum(r[v] is None for r in rows.values() for v in VARIANTS)}, list(rows.values()))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--blind", action="store_true")
    mode.add_argument("--answers", type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.blind:
        with (args.out / "tasks.jsonl").open("w") as out:
            for task in blind():
                out.write(json.dumps(task, ensure_ascii=False) + "\n")
        return
    summary, rows = score(json.loads(args.answers.read_text()) if args.answers else None)
    with (args.out / "events.csv").open("w", newline="") as out:
        writer = csv.DictWriter(out, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
