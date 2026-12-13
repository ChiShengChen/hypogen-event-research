"""Form control for Nr4 against production: the product's first complete card (A0s) instead of its first card.

Plan: docs/experiments/economic-mechanism-generation/CONFIRM-NR4-A0S.md, sealed by hash.

A0s is dev72's S1 rule (`economic_eval_derived.complete_first`) applied to the shortlists the A0 run
recorded: the first candidate with all seven judged fields filled, else #61's first selection. It makes
no generation call. Where A0s is the card A0 already was, the pair has been judged in the A0 run and
its outcome is carried over; new ballots are cast only where the card differs.

    python -m research.economic_eval_fresh_a0s plan
    python -m research.economic_eval_fresh_a0s derive
    python -m research.economic_eval_fresh_a0s judge --judge sol
    python -m research.economic_eval_fresh_a0s report
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
from datetime import datetime, timezone
from pathlib import Path

from research import economic_eval as ev
from research import economic_eval_cohort as cohort
from research import economic_eval_derived as dv
from research import economic_eval_fresh as fr
from research import economic_eval_fresh_a0 as fa
from research import economic_eval_revise as rv

ARM, BASE, VARIANT, NAME = fa.ARM, fa.BASE, "A0s", "Nr4vA0s"
PAIR, BACKBONES, JUDGES = (ARM, VARIANT), fa.BACKBONES, fa.JUDGES
PLAN = "docs/experiments/economic-mechanism-generation/CONFIRM-NR4-A0S.md"
SEAL, BUDGET_USD = "fresh-a0s-seal.json", 3.0
SEALED_CODE = tuple(dict.fromkeys(("research/economic_eval_fresh_a0s.py", PLAN, "research/economic_eval_fresh_a0.py",
                                   "research/economic_eval_derived.py") + fa.SEALED_CODE))


def make_orders(events: list[dict]) -> dict:
    rng = random.Random("econgen-order-fresh-nr4-a0s")
    return {f"{e['id']}-{b}-{NAME}": rng.choice([list(PAIR), list(PAIR[::-1])]) for e in events for b in BACKBONES}


def seal(root: Path, out: Path, source: Path, events: list[dict], cohort_seal: str) -> dict:
    orders = make_orders(events)
    spec = {"study": fr.STUDY, "pair": list(PAIR), "judges": list(JUDGES), "budget_usd": BUDGET_USD,
            "cohort_seal": cohort_seal, "source_seal": cohort.sha256((source / fa.SEAL).read_bytes()),
            "judge_prompt_sha256": cohort.sha256(ev.JUDGE_PROMPT.encode()),
            "orders_sha256": cohort.sha256(json.dumps(orders, sort_keys=True).encode()),
            "code": {path: cohort.sha256((root / path).read_bytes()) for path in SEALED_CODE}}
    path = out / SEAL
    if not path.exists():
        out.mkdir(parents=True, exist_ok=True)
        (out / "orders.json").write_text(json.dumps(orders, indent=1))
        path.write_text(json.dumps(spec | {"sealed_at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
                                   ensure_ascii=False, indent=1))
    sealed = json.loads(path.read_text())
    changed = [key for key in spec if spec[key] != sealed.get(key)]
    if changed:
        raise ValueError(f"Nr4-vs-A0s seal mismatch in {changed}; the plan forbids changes after the first call")
    return orders


def derive(source: ev.Store, store: ev.Store, events: list[dict]) -> dict:
    """Copy the Nr4 and A0 cards, then pick A0s from each recorded shortlist. No model call."""
    for row in events:
        for backbone in BACKBONES:
            for arm in (ARM, BASE):
                rv.copy_card(source, store, row, backbone, arm)
            dv.derive_one(source, store, row, backbone, VARIANT)
    records = [store.read(f"cards/{e['id']}-{b}-{VARIANT}.json") or {} for e in events for b in BACKBONES]
    return {"delivered": sum(bool(r.get("card")) for r in records),
            "complete_first": sum(r.get("rule") == "complete_first" for r in records),
            "same_as_a0": sum(bool(r.get("same_as_source")) for r in records),
            "no_card": sum(not r.get("card") for r in records)}


def new_pairs(store: ev.Store, events: list[dict]) -> list[dict]:
    """Events whose A0s card differs from the A0 card: the only pairs that need ballots."""
    return [e for e in events for b in BACKBONES
            if (record := store.read(f"cards/{e['id']}-{b}-{VARIANT}.json") or {}).get("card")
            and not record.get("same_as_source")]


def _votes(store: ev.Store, event: dict, backbone: str, pair: tuple[str, str], judge: str) -> list:
    return [((store.read(f"calls/{ev.ballot_key(event['id'], backbone, pair, judge, flip)}.json") or {})
             .get("result") or {}).get("vote") for flip in (0, 1)]


def compare(store: ev.Store, source: ev.Store, events: list[dict], orders: dict, source_orders: dict,
            judge: str) -> tuple[list[dict], dict]:
    rows = []
    for event in events:
        for backbone in BACKBONES:
            key = f"{event['id']}-{backbone}"
            record = store.read(f"cards/{key}-{VARIANT}.json")
            cards = {ARM: (store.read(f"cards/{key}-{ARM}.json") or {}).get("card"),
                     BASE: (store.read(f"cards/{key}-{BASE}.json") or {}).get("card"),
                     VARIANT: (record or {}).get("card")}
            earlier = ev.outcome({ARM: cards[ARM], BASE: cards[BASE]}, _votes(source, event, backbone, fa.PAIR, judge),
                                 source_orders[f"{key}-{fa.NAME}"], fa.PAIR)
            if record is None:
                result, origin = None, "pending"
            elif not cards[VARIANT] or record.get("same_as_source"):
                # No card (delivery rule) or the very card the A0 run judged: that run's outcome stands.
                result, origin = (VARIANT if earlier == BASE else earlier), "carried"
            else:
                result = ev.outcome({ARM: cards[ARM], VARIANT: cards[VARIANT]},
                                    _votes(store, event, backbone, PAIR, judge), orders[f"{key}-{NAME}"], PAIR)
                origin = "new"
            score = lambda value, loser: None if value is None else {ARM: 1.0, loser: 0.0}.get(value, .5)
            rows.append({"id": event["id"], "issuer": event["target"], "group": event.get("group"),
                         "backbone": backbone, "comparison": NAME, "judge": judge, "origin": origin,
                         "rule": (record or {}).get("rule"), "outcome": result, "score": score(result, VARIANT),
                         "earlier_outcome_vs_a0": earlier, "earlier_score": score(earlier, BASE)})
    done = [row for row in rows if row["outcome"] is not None]
    fresh = [row for row in done if row["origin"] == "new"]
    summary = fr._summary([row["score"] for row in done], f"fresh-{NAME}-{judge}")
    complete = fr._summary([row["score"] for row in fresh], f"fresh-{NAME}-{judge}-complete")
    before = [row["earlier_score"] for row in fresh if row["earlier_score"] is not None]
    pending = len(rows) - len(done)
    summary |= {"comparison": NAME, "judge": judge, "events": len(rows), "pending": pending,
                "incomplete": pending > fa.MAX_PENDING * len(rows),
                "complete_card_pairs": {k: complete[k] for k in ("decided", "win", "tie", "loss", "score", "ci_low",
                                                                 "ci_high", "p", "verdict")},
                "same_events_vs_four_field_card": round(statistics.mean(before), 4) if before else None}
    return rows, summary


def decide(results: dict) -> dict:
    """The label rests on the pairs where production has a complete card; the rest repeat the A0 run."""
    verdicts = [results[judge]["complete_card_pairs"]["verdict"] for judge in JUDGES]
    outcome = ("nr4_ahead" if verdicts == ["above", "above"] else
               "nr4_behind" if verdicts == ["below", "below"] else
               "judges_disagree" if set(verdicts) == {"above", "below"} else "no_detectable_difference")
    return {"comparison": "Nr4 vs A0s, complete production cards only", "sol": verdicts[0], "opus": verdicts[1],
            "outcome": outcome, "pairs": results[JUDGES[0]]["complete_card_pairs"]["decided"],
            "incomplete": any(results[judge]["incomplete"] for judge in JUDGES)}


def report(store: ev.Store, source: ev.Store, events: list[dict], orders: dict, source_orders: dict) -> dict:
    results, rows = {}, []
    for judge in JUDGES:
        judge_rows, results[judge] = compare(store, source, events, orders, source_orders, judge)
        rows += judge_rows
    fresh = new_pairs(store, events)
    chars = lambda arm: statistics.median(
        sum(len(v or "") for v in store.read(f"cards/{e['id']}-{b}-{arm}.json")["card"].values())
        for e in fresh for b in BACKBONES) if fresh else None
    records = [store.read(f"cards/{e['id']}-{b}-{VARIANT}.json") or {} for e in events for b in BACKBONES]
    summary = {"comparisons": [results[judge] for judge in JUDGES],
               "a0s": {"delivered": sum(bool(r.get("card")) for r in records),
                       "complete_first": sum(r.get("rule") == "complete_first" for r in records),
                       "fallback_same_card": sum(bool(r.get("same_as_source")) for r in records),
                       "no_card": sum(not r.get("card") for r in records)},
               "median_chars_on_complete_pairs": {arm: chars(arm) for arm in (ARM, VARIANT, BASE)},
               "spent_usd": round(fa.spent(store.root), 2), "decision": decide(results)}
    folder = store.root / "report"
    folder.mkdir(exist_ok=True)
    ev._write_csv(folder / "pairs.csv", rows)
    (folder / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    (folder / "decision.json").write_text(json.dumps(summary["decision"], ensure_ascii=False, indent=1))
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("phase", choices=("plan", "derive", "judge", "report"))
    parser.add_argument("--output", type=Path, default=ev.OUTPUT, help="folder that holds every study's records")
    parser.add_argument("--source", type=Path, help="the A0 run; default <output>/fresh-nr4-a0")
    parser.add_argument("--out", type=Path, help="default <output>/fresh-nr4-a0s")
    parser.add_argument("--judge", choices=JUDGES)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    root = Path.cwd()
    source_root, out = args.source or args.output / "fresh-nr4-a0", args.out or args.output / "fresh-nr4-a0s"
    events, cohort_seal = fr.load_events(root)
    unit = fa.unit_costs(args.output, args.output / "fresh-nr4")
    if args.phase == "plan":
        pairs = sum(dv.complete_first(shortlist)[1] == "complete_first"
                    for path in source_root.glob(f"cards/*-{BASE}.json")
                    if (record := json.loads(path.read_text())).get("card")
                    and (shortlist := json.loads((source_root / "shortlists" /
                                                  f"{path.stem}-{record['attempts'] - 1}.json").read_text())))
        steps = [{"step": f"{NAME}: {judge}", "usd": round(2 * pairs * unit[judge], 2)} for judge in JUDGES]
        print(json.dumps({"pairs_needing_ballots": pairs, "steps": steps,
                          "total_usd": round(sum(step["usd"] for step in steps), 2), "budget_usd": BUDGET_USD,
                          "spent_usd": round(fa.spent(out), 2)}, indent=1))
        return
    orders = seal(root, out, source_root, events, cohort_seal)
    source, store = ev.Store(source_root), ev.Store(out)
    if args.phase == "derive":
        print(json.dumps(derive(source, store, events)))
    elif args.phase == "judge":
        if not args.judge:
            raise SystemExit("judge needs --judge")
        ballots = rv.ballot_jobs(store, new_pairs(store, events), BACKBONES, PAIR, args.judge, orders)
        estimate = len(ballots) * unit[args.judge]
        if fa.spent(out) + estimate > BUDGET_USD:
            raise SystemExit(f"This step's estimate US${estimate:.2f} would pass the US${BUDGET_USD:.0f} budget.")
        ev.dispatch(store, ev.judge_one, ballots, args.workers, f"econgen-fresh-a0s-judge-{args.judge}")
        print(json.dumps({"ballots": len(ballots), "new_calls": store.calls, "stopped": store.stop.is_set()}))
    else:
        source_orders = json.loads((source_root / "orders.json").read_text())
        summary = report(store, source, events, orders, source_orders)
        print(json.dumps(summary["decision"], ensure_ascii=False, indent=1))
        print(json.dumps({key: summary[key] for key in ("a0s", "median_chars_on_complete_pairs", "spent_usd")},
                         ensure_ascii=False))


if __name__ == "__main__":
    main()
