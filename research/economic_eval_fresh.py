"""Preregistered confirmation of Nr4 on a cohort drawn after every earlier run.

The plan is docs/experiments/economic-mechanism-generation/CONFIRM-NR4.md. This module seals its hash
and refuses to run if it changes. No arm code is edited: N, Nr4, Ng and Nx are the recorded modules,
called as they are. The cohort builder is the sealed one too; its settings are swapped only inside
`fresh_cohort()`, so the earlier cohort still verifies.

    SEC_USER_AGENT="Name contact@example.com" python -m research.economic_eval_fresh cohort
    python -m research.economic_eval_fresh plan
    python -m research.economic_eval_fresh generate
    python -m research.economic_eval_fresh judge --pair Nr4vN --judge sol
    python -m research.economic_eval_fresh report
"""
from __future__ import annotations

import argparse
import json
import os
import random
import statistics
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from research import economic_eval as ev
from research import economic_eval_audit as au
from research import economic_eval_cohort as cohort
from research import economic_eval_control as cx
from research import economic_eval_revise as rv
from research import economic_eval_revise_control as rc
from research import economic_eval_revise_v3 as r3
from research import economic_eval_revise_v4 as r4

STUDY, BACKBONES = "fresh", ("Terra",)
NATIVE, ARM, GENERIC, LEAD = ev.NATIVE, r4.ARM, rc.CONTROL, cx.CONTROL
PAIRS = {"Nr4vN": (ARM, NATIVE), "Nr4vNg": (ARM, GENERIC), "Nr4vNx": (ARM, LEAD)}
ROLES = {"Nr4vN": "primary", "Nr4vNg": "secondary", "Nr4vNx": "secondary"}
JUDGES = ("sol", "opus")
PLAN = "docs/experiments/economic-mechanism-generation/CONFIRM-NR4.md"
COHORT_OUT = Path("docs/experiments/economic-mechanism-generation/cohort-fresh")
# The sealed builder's settings for this cohort. The window opens the day after the earlier cohort's
# closes; one split, no development events, because nothing may be tuned on this cohort.
SETTINGS = {"SALT": "econgen-2026q4-fresh", "WINDOW": ("2026-12-05", "2026-12-11"), "SIZES": {STUDY: 48},
            "CAPS": {STUDY: 12}, "PREFIX": {STUDY: "FR"},
            "SEALED_FILES": (f"{STUDY}.json", "exclusions.json", "cohort-log.csv")}
SEAL, BUDGET_USD, MAX_PENDING = "fresh-seal.json", 25.0, .10
SEALED_CODE = tuple(dict.fromkeys(("research/economic_eval_fresh.py", PLAN, "research/economic_eval_control.py")
                                  + r4.SEALED_CODE + rc.SEALED_CODE))
# Used only to size a step before any receipt of its kind exists: REVISE.md's cost section.
FALLBACK_USD = {NATIVE: .0074, ARM: .011, GENERIC: .011, LEAD: .011, "sol": .029, "opus": .043}


@contextmanager
def fresh_cohort():
    saved = {name: getattr(cohort, name) for name in SETTINGS}
    try:
        for name, value in SETTINGS.items():
            setattr(cohort, name, value)
        yield
    finally:
        for name, value in saved.items():
            setattr(cohort, name, value)


def build_cohort(root: Path, cache: Path, user_agent: str, workers: int = 4) -> dict:
    """Draw and seal the cohort, then keep only the hash of the User-Agent: it carries a contact email
    and the repository is public."""
    if not user_agent.strip():
        raise SystemExit("EDGAR needs a declared contact: set SEC_USER_AGENT or pass --user-agent")
    with fresh_cohort():
        cohort.build(root, COHORT_OUT, cache, user_agent, workers)
    path = root / COHORT_OUT / "seal.json"
    seal = json.loads(path.read_text())
    seal["user_agent"] = {"sha256": cohort.sha256(user_agent.encode()), "redacted": "contact email; public repository"}
    path.write_text(json.dumps(seal, ensure_ascii=False, indent=1) + "\n")
    return seal


def load_events(root: Path) -> tuple[list[dict], str]:
    with fresh_cohort():
        events = cohort.load(root, STUDY, COHORT_OUT)
    return events, cohort.sha256((root / COHORT_OUT / "seal.json").read_bytes())


def make_orders(events: list[dict]) -> dict:
    rng = random.Random("econgen-order-fresh-nr4")
    return {f"{e['id']}-{b}-{name}": rng.choice([list(pair), list(pair[::-1])])
            for e in events for b in BACKBONES for name, pair in PAIRS.items()}


def seal(root: Path, out: Path, events: list[dict], source: str) -> dict:
    """Fix the plan, the prompts, the code and the presentation orders before the first call."""
    orders = make_orders(events)
    prompts = {NATIVE: ev.NATIVE_PROMPT, ARM: r4.PROMPT, GENERIC: rc.PROMPT, LEAD: cx.PROMPT, "judge": ev.JUDGE_PROMPT}
    spec = {"study": STUDY, "backbones": list(BACKBONES), "pairs": {k: list(v) for k, v in PAIRS.items()},
            "judges": list(JUDGES), "budget_usd": BUDGET_USD, "attempts": ev.ATTEMPTS, "cohort_seal": source,
            "prompts_sha256": {name: cohort.sha256(text.encode()) for name, text in prompts.items()},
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
        raise ValueError(f"Fresh-cohort seal mismatch in {changed}; the plan forbids changes after the first call")
    return orders


def _write_one(store: ev.Store, kind: str, row: dict, backbone: str) -> None:
    if kind == NATIVE:
        ev.generate_one(store, row, backbone, NATIVE)
    elif kind == ARM:
        r4.revise_one(store, row, backbone)
    elif kind == GENERIC:
        rc.control_one(store, row, backbone)
    else:
        cx.control_one(store, row, backbone)


def generate(store: ev.Store, events: list[dict], workers: int) -> dict:
    """N first, because Nr4 and Ng revise its card; then the three second cards."""
    for stage, kinds in (("native", (NATIVE,)), ("second", (ARM, GENERIC, LEAD))):
        jobs = [(kind, row, b) for row in events for b in BACKBONES for kind in kinds]
        ev.dispatch(store, _write_one, jobs, workers, f"econgen-fresh-{stage}")
    return {arm: sum(bool((store.read(f"cards/{e['id']}-{b}-{arm}.json") or {}).get("card"))
                     for e in events for b in BACKBONES) for arm in (NATIVE, ARM, GENERIC, LEAD)}


# ---------------------------------------------------------------- cost


def _price(record: dict) -> float:
    cost = ev.usd(record["receipt"], record["model"])
    if cost != cost:  # sol ballots carry no token price: #72's mean cost per ballot, as HOLDOUT.md
        return ev.PRIOR_USD["ballot"]["sol"] if record["model"] == ev.JUDGES["sol"] else 0.0
    return cost


def spent(out: Path) -> float:
    return sum(_price(json.loads(path.read_text())) for path in out.glob("calls/*.json"))


def unit_costs(output: Path) -> dict:
    """Mean US$ per Terra card and per ballot, from every receipt already under `output`."""
    def mean(pattern: str, fallback: float) -> float:
        costs = [_price(json.loads(path.read_text())) for path in output.glob(f"*/calls/{pattern}")]
        return statistics.mean(costs) if costs else fallback

    units = {arm: mean(f"*-Terra-{arm}-[0-9].json", FALLBACK_USD[arm]) for arm in (NATIVE, ARM, GENERIC, LEAD)}
    return units | {judge: mean(f"*-Terra-*-{judge}-vote[01].json", FALLBACK_USD[judge]) for judge in JUDGES}


def plan(output: Path, events: int) -> dict:
    """The order of spending in CONFIRM-NR4.md, each step priced from earlier receipts."""
    unit, jobs = unit_costs(output), events * len(BACKBONES)
    steps = [("generate: N, Nr4, Ng, Nx", jobs * sum(unit[arm] for arm in (NATIVE, ARM, GENERIC, LEAD)))]
    steps += [(f"{name}: {judge}", 2 * jobs * unit[judge]) for name in PAIRS for judge in JUDGES]
    running, rows = 0.0, []
    for name, cost in steps:
        running += cost
        rows.append({"step": name, "usd": round(cost, 2), "cumulative": round(running, 2)})
    return {"events": events, "unit_usd": {k: round(v, 4) for k, v in unit.items()}, "steps": rows,
            "budget_usd": BUDGET_USD}


def guard(out: Path, estimate: float) -> None:
    """Stopping rule: a step whose estimate would pass the budget does not start."""
    total = spent(out)
    if total + estimate > BUDGET_USD:
        raise SystemExit(f"Spent US${total:.2f}; this step's estimate US${estimate:.2f} would pass the "
                         f"US${BUDGET_USD:.0f} budget. Stopping, as CONFIRM-NR4.md requires.")


# ---------------------------------------------------------------- report and decision


def _verdict(low: float, high: float) -> str:
    return "above" if low > .5 else "below" if high < .5 else "inconclusive"


def _summary(scores: list[float], seed: str) -> dict:
    if not scores:
        return {"decided": 0, "win": 0, "tie": 0, "loss": 0, "score": float("nan"), "ci_low": float("nan"),
                "ci_high": float("nan"), "p": 1.0, "verdict": "inconclusive"}
    win, loss = sum(s == 1 for s in scores), sum(s == 0 for s in scores)
    low, high = ev.bootstrap(scores, seed)
    return {"decided": len(scores), "win": win, "tie": len(scores) - win - loss, "loss": loss,
            "score": statistics.mean(scores), "ci_low": low, "ci_high": high, "p": ev.sign_test(win, loss),
            "verdict": _verdict(low, high)}


def compare(store: ev.Store, events: list[dict], orders: dict, name: str, judge: str) -> tuple[list[dict], dict]:
    """One comparison under one judge. Events are one per issuer, so the bootstrap over events is the
    issuer bootstrap. A pair whose native card is missing has nothing to compare and stays out."""
    pair, rows = PAIRS[name], []
    first, second = pair
    for event in events:
        for backbone in BACKBONES:
            key = f"{event['id']}-{backbone}"
            records = {arm: store.read(f"cards/{key}-{arm}.json") or {} for arm in pair}
            cards = {arm: record.get("card") for arm, record in records.items()}
            votes = [((store.read(f"calls/{ev.ballot_key(event['id'], backbone, pair, judge, flip)}.json") or {})
                      .get("result") or {}).get("vote") for flip in (0, 1)]
            result = None
            if all(cards.values()):
                order = orders[f"{key}-{name}"]
                result = "tie" if rv.same(cards[first], cards[second]) else ev.outcome(cards, votes, order, pair)
            rows.append({"id": event["id"], "issuer": event["target"], "group": event.get("group"),
                         "backbone": backbone, "comparison": name, "judge": judge, "outcome": result,
                         "score": None if result is None else {first: 1.0, second: 0.0}.get(result, .5),
                         "delivered": all(cards.values()), "attempts": records[ARM].get("attempts"),
                         "fallback": records[ARM].get("fallback"), "patched": records[ARM].get("patched")})
    delivered = [row for row in rows if row["delivered"]]
    done = [row for row in delivered if row["outcome"] is not None]
    summary = _summary([row["score"] for row in done], f"fresh-{name}-{judge}")
    once = _summary([row["score"] for row in done if row["attempts"] == 1], f"fresh-{name}-{judge}-once")
    pending = len(delivered) - len(done)
    summary |= {"comparison": name, "role": ROLES[name], "judge": judge, "events": len(rows),
                "no_pair": len(rows) - len(delivered), "pending": pending,
                "incomplete": pending > MAX_PENDING * max(1, len(delivered)),
                "single_attempt": {k: once[k] for k in ("decided", "win", "tie", "loss", "score")}}
    return rows, summary


def audit(store: ev.Store, events: list[dict]) -> dict:
    """Numbers the audit rule cannot trace to the evidence, per card, and Nr4 against N by event."""
    counts = {arm: {} for arm in (NATIVE, ARM, GENERIC, LEAD)}
    for event in events:
        seen = au.visible(event)
        for backbone in BACKBONES:
            for arm in counts:
                card = (store.read(f"cards/{event['id']}-{backbone}-{arm}.json") or {}).get("card")
                if card:
                    counts[arm][f"{event['id']}-{backbone}"] = len(r3.untraceable(card, event, seen))
    both = [key for key in counts[ARM] if key in counts[NATIVE]]
    more, fewer = (sum(test(counts[ARM][key], counts[NATIVE][key]) for key in both)
                   for test in (int.__gt__, int.__lt__))
    p = ev.sign_test(more, fewer)
    return {"per_card": {arm: round(statistics.mean(v.values()), 4) if v else None for arm, v in counts.items()},
            "cards": {arm: len(v) for arm, v in counts.items()}, "nr4_more": more, "nr4_fewer": fewer, "p": p,
            "degraded": more > fewer and p < .05}


def decide(results: dict, numbers: dict) -> dict:
    """CONFIRM-NR4.md's decision rules. `results[name][judge]` is a summary from `compare`."""
    def verdicts(name: str) -> list[str]:
        return [results[name][judge]["verdict"] for judge in JUDGES]

    primary, incomplete = verdicts("Nr4vN"), any(results["Nr4vN"][judge]["incomplete"] for judge in JUDGES)
    if primary == ["above", "above"]:
        outcome = "confirmed_less_faithful" if numbers["degraded"] else "confirmed"
    elif "above" in primary and "below" in primary:
        outcome = "judges_disagree"
    elif "above" in primary:
        outcome = "supported_by_one_judge"
    elif "below" in primary:
        outcome = "nr4_loses"
    else:
        outcome = "not_confirmed"
    decision = {"primary": {"comparison": "Nr4 vs N", "sol": primary[0], "opus": primary[1], "outcome": outcome,
                            "faithfulness_degraded": numbers["degraded"], "incomplete": incomplete}}
    for name, label in (("Nr4vNg", "defect_list"), ("Nr4vNx", "research_lead")):
        both = verdicts(name)
        decision[label] = {"comparison": name.replace("v", " vs ", 1), "sol": both[0], "opus": both[1],
                           "outcome": "nr4_ahead" if both == ["above", "above"] else
                           "nr4_behind" if both == ["below", "below"] else "no_detectable_difference",
                           "incomplete": any(results[name][judge]["incomplete"] for judge in JUDGES)}
    return decision


def report(store: ev.Store, events: list[dict], orders: dict) -> dict:
    results, rows = {name: {} for name in PAIRS}, []
    for name in PAIRS:
        for judge in JUDGES:
            pair_rows, results[name][judge] = compare(store, events, orders, name, judge)
            rows += pair_rows
    for judge in JUDGES:  # Holm across the two secondary comparisons, within a judge
        names = [name for name in PAIRS if ROLES[name] == "secondary"]
        for name, adjusted in zip(names, ev.holm([results[name][judge]["p"] for name in names])):
            results[name][judge]["p_holm"] = adjusted
    numbers = audit(store, events)
    records = [store.read(f"cards/{e['id']}-{b}-{ARM}.json") or {} for e in events for b in BACKBONES]
    summary = {"comparisons": [results[name][judge] for name in PAIRS for judge in JUDGES], "numbers": numbers,
               "nr4_cards": {"delivered": sum(bool(r.get("card")) for r in records),
                             "patched": sum(bool(r.get("patched")) for r in records),
                             "fallback": sum(bool(r.get("fallback")) for r in records),
                             "retried": sum((r.get("attempts") or 0) > 1 for r in records)},
               "spent_usd": round(spent(store.root), 2), "decision": decide(results, numbers)}
    folder = store.root / "report"
    folder.mkdir(exist_ok=True)
    ev._write_csv(folder / "pairs.csv", rows)
    (folder / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    (folder / "decision.json").write_text(json.dumps(summary["decision"], ensure_ascii=False, indent=1))
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("phase", choices=("cohort", "plan", "generate", "judge", "report"))
    parser.add_argument("--output", type=Path, default=ev.OUTPUT, help="folder that holds every study's records")
    parser.add_argument("--out", type=Path, help="default <output>/fresh-nr4")
    parser.add_argument("--cache", type=Path, help="EDGAR downloads; default <output>/edgar-fresh")
    parser.add_argument("--user-agent", default=os.getenv(cohort.USER_AGENT_ENV, ""))
    parser.add_argument("--pair", choices=tuple(PAIRS))
    parser.add_argument("--judge", choices=JUDGES)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-calls", type=int)
    args = parser.parse_args()
    root, out = Path.cwd(), args.out or args.output / "fresh-nr4"
    if args.phase == "cohort":
        built = build_cohort(root, args.cache or args.output / "edgar-fresh", args.user_agent, args.workers)
        print(json.dumps({key: built[key] for key in ("window", "outcomes", "groups", "excluded_issuers")}))
        return
    if args.phase == "plan":
        print(json.dumps(plan(args.output, SETTINGS["SIZES"][STUDY]) | {"spent_usd": round(spent(out), 2)}, indent=1))
        return
    events, source = load_events(root)
    orders = seal(root, out, events, source)
    store = ev.Store(out, max_calls=args.max_calls)
    if args.phase == "generate":
        guard(out, plan(args.output, len(events))["steps"][0]["usd"])
        print(json.dumps(generate(store, events, args.workers) | {"new_calls": store.calls,
                                                                 "stopped": store.stop.is_set()}))
    elif args.phase == "judge":
        if not (args.pair and args.judge):
            raise SystemExit("judge needs --pair and --judge")
        ballots = rv.ballot_jobs(store, events, BACKBONES, PAIRS[args.pair], args.judge, orders)
        guard(out, len(ballots) * unit_costs(args.output)[args.judge])
        ev.dispatch(store, ev.judge_one, ballots, args.workers, f"econgen-fresh-judge-{args.pair}-{args.judge}")
        print(json.dumps({"ballots": len(ballots), "new_calls": store.calls, "stopped": store.stop.is_set()}))
    else:
        summary = report(store, events, orders)
        print(json.dumps(summary["decision"], ensure_ascii=False, indent=1))
        print(json.dumps({"numbers": summary["numbers"], "nr4_cards": summary["nr4_cards"],
                          "spent_usd": summary["spent_usd"]}))


if __name__ == "__main__":
    main()
