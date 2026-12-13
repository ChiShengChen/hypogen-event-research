"""Supplement to the Nr4 confirmation: Nr4 against the production top card (A0, #61) on the same cohort.

The plan is docs/experiments/economic-mechanism-generation/CONFIRM-NR4-A0.md, sealed by hash. The Nr4
cards are the ones the confirmation recorded; they are copied, not regenerated. A0 is generated here by
the unchanged harness (`economic_eval.generate_one`), which runs #61's generator, validation and
shortlist and keeps the first selected card.

    python -m research.economic_eval_fresh_a0 plan
    python -m research.economic_eval_fresh_a0 generate
    python -m research.economic_eval_fresh_a0 judge --judge sol
    python -m research.economic_eval_fresh_a0 report
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from research import economic_eval as ev
from research import economic_eval_audit as au
from research import economic_eval_cohort as cohort
from research import economic_eval_fresh as fr
from research import economic_eval_revise as rv
from research import economic_eval_revise_v3 as r3

ARM, BASE, NAME = fr.ARM, "A0", "Nr4vA0"
PAIR, BACKBONES, JUDGES = (ARM, BASE), fr.BACKBONES, fr.JUDGES
PLAN = "docs/experiments/economic-mechanism-generation/CONFIRM-NR4-A0.md"
SEAL, BUDGET_USD, MAX_PENDING = "fresh-a0-seal.json", 9.0, .10
SEALED_CODE = tuple(dict.fromkeys(("research/economic_eval_fresh_a0.py", PLAN, "research/economic_eval_fresh.py",
                                   "research/economic_eval_revise.py", "research/economic_eval_audit.py")
                                  + ev.SEALED_CODE))
# Used only to size a step before a receipt of its kind exists: #72's cost per Terra event, and the
# confirmation's cost per ballot.
FALLBACK_USD = {BASE: ev.PRIOR_USD["hypogen"]["Terra"], "sol": .0293, "opus": .0458}


def make_orders(events: list[dict]) -> dict:
    rng = random.Random("econgen-order-fresh-nr4-a0")
    return {f"{e['id']}-{b}-{NAME}": rng.choice([list(PAIR), list(PAIR[::-1])]) for e in events for b in BACKBONES}


def seal(root: Path, out: Path, source: Path, events: list[dict], cohort_seal: str) -> dict:
    """Fix the plan, the code, the source run and the presentation orders before the first call."""
    orders = make_orders(events)
    spec = {"study": fr.STUDY, "pair": list(PAIR), "backbones": list(BACKBONES), "judges": list(JUDGES),
            "budget_usd": BUDGET_USD, "attempts": ev.ATTEMPTS, "cohort_seal": cohort_seal,
            "source_seal": cohort.sha256((source / fr.SEAL).read_bytes()),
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
        raise ValueError(f"Nr4-vs-A0 seal mismatch in {changed}; the plan forbids changes after the first call")
    return orders


def generate(source: ev.Store, store: ev.Store, events: list[dict], workers: int) -> dict:
    """Copy the recorded Nr4 cards, then write the production card for each event."""
    for row in events:
        for backbone in BACKBONES:
            rv.copy_card(source, store, row, backbone, ARM)
    jobs = [(row, backbone, BASE) for row in events for backbone in BACKBONES]
    ev.dispatch(store, ev.generate_one, jobs, workers, "econgen-fresh-a0")
    records = [store.read(f"cards/{e['id']}-{b}-{BASE}.json") for e in events for b in BACKBONES]
    return {ARM: sum(bool((store.read(f"cards/{e['id']}-{b}-{ARM}.json") or {}).get("card"))
                     for e in events for b in BACKBONES),
            BASE: sum(bool(r and r.get("card")) for r in records), "a0_finished": sum(r is not None for r in records)}


# ---------------------------------------------------------------- cost


def spent(out: Path) -> float:
    return sum(fr._price(json.loads(path.read_text())) for path in out.glob("calls/*.json"))


def unit_costs(output: Path, source: Path) -> dict:
    """US$ per A0 event from earlier Terra receipts; US$ per ballot from the confirmation's own."""
    def mean(folder: Path, pattern: str, fallback: float) -> float:
        costs = [fr._price(json.loads(path.read_text())) for path in folder.glob(pattern)]
        return statistics.mean(costs) if costs else fallback

    calls = list(output.glob(f"*/calls/*-Terra-{BASE}-[0-9].json"))
    events = {path.name.rsplit("-", 1)[0] + path.parent.parent.name for path in calls}
    a0 = sum(fr._price(json.loads(p.read_text())) for p in calls) / len(events) if events else FALLBACK_USD[BASE]
    return {BASE: a0} | {judge: mean(source, f"calls/*-{judge}-vote[01].json", FALLBACK_USD[judge])
                         for judge in JUDGES}


def plan(output: Path, source: Path, events: int) -> dict:
    unit, jobs = unit_costs(output, source), events * len(BACKBONES)
    steps = [("generate: A0", jobs * unit[BASE])] + [(f"{NAME}: {judge}", 2 * jobs * unit[judge]) for judge in JUDGES]
    running, rows = 0.0, []
    for name, cost in steps:
        running += cost
        rows.append({"step": name, "usd": round(cost, 2), "cumulative": round(running, 2)})
    return {"events": events, "unit_usd": {k: round(v, 4) for k, v in unit.items()}, "steps": rows,
            "budget_usd": BUDGET_USD}


def guard(out: Path, estimate: float) -> None:
    total = spent(out)
    if total + estimate > BUDGET_USD:
        raise SystemExit(f"Spent US${total:.2f}; this step's estimate US${estimate:.2f} would pass the "
                         f"US${BUDGET_USD:.0f} budget. Stopping, as CONFIRM-NR4-A0.md requires.")


# ---------------------------------------------------------------- report


def compare(store: ev.Store, events: list[dict], orders: dict, judge: str) -> tuple[list[dict], dict]:
    """#72's scoring, including its delivery rule: when only one arm delivers a card, that arm wins
    without ballots. `valid_pairs` repeats the score on the events where both delivered."""
    rows = []
    for event in events:
        for backbone in BACKBONES:
            key = f"{event['id']}-{backbone}"
            records = {arm: store.read(f"cards/{key}-{arm}.json") for arm in PAIR}
            cards = {arm: (record or {}).get("card") for arm, record in records.items()}
            votes = [((store.read(f"calls/{ev.ballot_key(event['id'], backbone, PAIR, judge, flip)}.json") or {})
                      .get("result") or {}).get("vote") for flip in (0, 1)]
            result = None
            if all(record is not None for record in records.values()):
                result = ev.outcome(cards, votes, orders[f"{key}-{NAME}"], PAIR)
            rows.append({"id": event["id"], "issuer": event["target"], "group": event.get("group"),
                         "backbone": backbone, "comparison": NAME, "judge": judge, "outcome": result,
                         "score": None if result is None else {ARM: 1.0, BASE: 0.0}.get(result, .5),
                         "both_delivered": all(cards.values()),
                         "a0_delivered": bool(cards[BASE]), "a0_selection": (records[BASE] or {}).get("selection")})
    done = [row for row in rows if row["outcome"] is not None]
    summary = fr._summary([row["score"] for row in done], f"fresh-{NAME}-{judge}")
    valid = fr._summary([row["score"] for row in done if row["both_delivered"]], f"fresh-{NAME}-{judge}-valid")
    pending = len(rows) - len(done)
    summary |= {"comparison": NAME, "judge": judge, "events": len(rows), "pending": pending,
                "incomplete": pending > MAX_PENDING * len(rows),
                "valid_pairs": {k: valid[k] for k in ("decided", "win", "tie", "loss", "score", "ci_low", "ci_high",
                                                      "verdict")}}
    return rows, summary


def decide(results: dict) -> dict:
    verdicts = [results[judge]["verdict"] for judge in JUDGES]
    outcome = ("nr4_ahead" if verdicts == ["above", "above"] else
               "nr4_behind" if verdicts == ["below", "below"] else
               "judges_disagree" if set(verdicts) == {"above", "below"} else "no_detectable_difference")
    incomplete = any(results[judge]["incomplete"] for judge in JUDGES)
    return {"comparison": "Nr4 vs A0", "sol": verdicts[0], "opus": verdicts[1], "outcome": outcome,
            "incomplete": incomplete,
            # The gate set in the plan for merging the pull request that carries this work.
            "merge_gate_passed": not incomplete and "below" not in verdicts}


def _card_usd(folder: Path, events: list[dict], arms: tuple[str, ...]) -> float:
    """Mean generation US$ per event for the calls that wrote these arms' cards."""
    total = sum(fr._price(json.loads(path.read_text()))
                for arm in arms for path in folder.glob(f"calls/*-Terra-{arm}-[0-9].json"))
    return total / len(events)


def report(store: ev.Store, source: Path, events: list[dict], orders: dict) -> dict:
    results, rows = {}, []
    for judge in JUDGES:
        judge_rows, results[judge] = compare(store, events, orders, judge)
        rows += judge_rows
    records = {arm: [store.read(f"cards/{e['id']}-{b}-{arm}.json") or {} for e in events for b in BACKBONES]
               for arm in PAIR}
    cards = {arm: [(event, record["card"]) for event, record in zip(events, records[arm]) if record.get("card")]
             for arm in PAIR}
    summary = {
        "comparisons": [results[judge] for judge in JUDGES],
        "a0": {"delivered": len(cards[BASE]),
               "finished": sum(bool(r) for r in records[BASE]),
               "retried": sum((r.get("attempts") or 0) > 1 for r in records[BASE]),
               "selection": dict(Counter(r.get("selection") for r in records[BASE] if r.get("card"))),
               "errors": dict(Counter((r.get("errors") or [""])[-1].split(":")[0]
                                      for r in records[BASE] if r and not r.get("card")))},
        "untraceable_per_card": {arm: round(statistics.mean(
            len(r3.untraceable(card, event, au.visible(event))) for event, card in cards[arm]), 4)
            if cards[arm] else None for arm in PAIR},
        "median_chars": {arm: statistics.median(sum(len(v or "") for v in card.values()) for _, card in cards[arm])
                         if cards[arm] else None for arm in PAIR},
        "generation_usd_per_event": {ARM: round(_card_usd(source, events, (fr.NATIVE, ARM)), 4),
                                     BASE: round(_card_usd(store.root, events, (BASE,)), 4)},
        "spent_usd": round(spent(store.root), 2), "decision": decide(results)}
    folder = store.root / "report"
    folder.mkdir(exist_ok=True)
    ev._write_csv(folder / "pairs.csv", rows)
    (folder / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    (folder / "decision.json").write_text(json.dumps(summary["decision"], ensure_ascii=False, indent=1))
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("phase", choices=("plan", "generate", "judge", "report"))
    parser.add_argument("--output", type=Path, default=ev.OUTPUT, help="folder that holds every study's records")
    parser.add_argument("--source", type=Path, help="the confirmation run; default <output>/fresh-nr4")
    parser.add_argument("--out", type=Path, help="default <output>/fresh-nr4-a0")
    parser.add_argument("--judge", choices=JUDGES)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-calls", type=int)
    args = parser.parse_args()
    root = Path.cwd()
    source, out = args.source or args.output / "fresh-nr4", args.out or args.output / "fresh-nr4-a0"
    if args.phase == "plan":
        print(json.dumps(plan(args.output, source, fr.SETTINGS["SIZES"][fr.STUDY])
                         | {"spent_usd": round(spent(out), 2)}, indent=1))
        return
    events, cohort_seal = fr.load_events(root)
    orders = seal(root, out, source, events, cohort_seal)
    store = ev.Store(out, max_calls=args.max_calls)
    if args.phase == "generate":
        guard(out, plan(args.output, source, len(events))["steps"][0]["usd"])
        print(json.dumps(generate(ev.Store(source), store, events, args.workers)
                         | {"new_calls": store.calls, "stopped": store.stop.is_set()}))
    elif args.phase == "judge":
        if not args.judge:
            raise SystemExit("judge needs --judge")
        ballots = rv.ballot_jobs(store, events, BACKBONES, PAIR, args.judge, orders)
        guard(out, len(ballots) * unit_costs(args.output, source)[args.judge])
        ev.dispatch(store, ev.judge_one, ballots, args.workers, f"econgen-fresh-a0-judge-{args.judge}")
        print(json.dumps({"ballots": len(ballots), "new_calls": store.calls, "stopped": store.stop.is_set()}))
    else:
        summary = report(store, source, events, orders)
        print(json.dumps(summary["decision"], ensure_ascii=False, indent=1))
        print(json.dumps({key: summary[key] for key in ("a0", "untraceable_per_card", "median_chars",
                                                        "generation_usd_per_event", "spent_usd")},
                         ensure_ascii=False))


if __name__ == "__main__":
    main()
