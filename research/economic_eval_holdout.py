"""Holdout confirmation of the research-lead instruction (HOLDOUT.md).

dev72 showed that A1x's gain over N came from its instruction, not from Hypogen's shortlist: Nx, a
single native call with the same instruction, did as well or better. This module runs the arms
preregistered in HOLDOUT.md on the sealed cohort, reusing the dev72 code unchanged (its hashes are
sealed), so the holdout tests exactly the prompts and rules that were tuned on dev72.

Stage 1 is the unchanged harness, for N and A1:

    python -m research.economic_eval_holdout redact            # once, before any run is sealed
    python -m research.economic_eval generate --study holdout --arms N,A1 --out <output>/holdout

Stage 2 works in <output>/<study>-confirm:

    python -m research.economic_eval_holdout plan              # cost of each step, from dev72 receipts
    python -m research.economic_eval_holdout generate          # A1sr (no calls), then A1x and Nx
    python -m research.economic_eval_holdout judge --judge sol --pairs NxvN
    python -m research.economic_eval_holdout judge --judge opus --pairs NxvN   # GPT backbones only
    python -m research.economic_eval_holdout audit             # dev72's number audit, rule 2, unchanged
    python -m research.economic_eval_holdout report            # sol and cross-family, plus the decision
    python -m research.economic_eval_holdout spend

`--study dev --events DEV01` runs the same pipeline on a development event as a smoke test.
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from research import economic_eval as ev
from research import economic_eval_audit as au
from research import economic_eval_cohort as cohort
from research import economic_eval_control as cx
from research import economic_eval_derived as dv
from research import economic_eval_synthesis as sx

STUDIES = ("dev", "holdout")
NATIVE, BASE, ARM, CONTROL = ev.NATIVE, sx.BASE, sx.ARM, cx.CONTROL  # N, A1sr, A1x, Nx
PAIRS = {"NxvN": (CONTROL, NATIVE), "A1xvNx": (ARM, CONTROL), "A1xvN": (ARM, NATIVE)}
ROLES = {"NxvN": "primary", "A1xvNx": "secondary", "A1xvN": "exploratory"}
DEFAULT_PAIRS = "NxvN,A1xvNx"
PLAN = "docs/experiments/economic-mechanism-generation/HOLDOUT.md"
SEALED_CODE = ("research/economic_eval_holdout.py", "research/economic_eval_audit.py", PLAN) + cx.SEALED_CODE
SEAL = "confirm-seal.json"
BUDGET_USD = 200.0
GPT = tuple(b for b, model in ev.MODELS.items() if ev.family(model) == "gpt")


def folders(output: Path, study: str) -> tuple[Path, Path]:
    """Stage 1 (the unchanged harness) and stage 2 (this module)."""
    return output / study, output / f"{study}-confirm"


# ---------------------------------------------------------------- cohort seal and run seal


def redact(root: Path, output: Path) -> bool:
    """The cohort seal records the EDGAR User-Agent, which carries a contact email, and the repository
    is public: keep only its hash. Refuses once a run has sealed the unredacted file's hash."""
    sealed = [study for study in STUDIES if (output / study / "run-seal.json").exists()]
    path = root / cohort.OUT / "seal.json"
    seal = json.loads(path.read_text())
    agent = seal.get("user_agent")
    if not isinstance(agent, str):
        return False
    if sealed:
        raise ValueError(f"Runs {sealed} already sealed the unredacted cohort seal; redact by hand and reseal")
    seal["user_agent"] = {"sha256": cohort.sha256(agent.encode()), "redacted": "contact email; public repository"}
    path.write_text(json.dumps(seal, ensure_ascii=False, indent=1) + "\n")
    return True


def seal(root: Path, output: Path, study: str, events: list[dict], event_source: str) -> dict:
    """Check stage 1 against today's code, then fix this stage's spec and presentation orders."""
    source, out = folders(output, study)
    if isinstance(json.loads((root / cohort.OUT / "seal.json").read_text()).get("user_agent"), str):
        raise ValueError("The cohort seal still holds the User-Agent; run the redact phase first")
    if not (source / "run-seal.json").exists():
        raise ValueError(f"Run stage 1 first: economic_eval generate --study {study} --arms N,A1 --out {source}")
    ev.seal_run(root, source, study, events, event_source)
    rng = random.Random(f"econgen-order-{study}-confirm")
    orders = {f"{e['id']}-{b}-{x}v{y}": rng.choice([[x, y], [y, x]])
              for e in events for b in ev.MODELS for x, y in PAIRS.values()}
    spec = {"study": study, "source": str(source),
            "source_run_seal": cohort.sha256((source / "run-seal.json").read_bytes()),
            "pairs": {name: list(pair) for name, pair in PAIRS.items()}, "roles": ROLES,
            "prompts": {ARM: cohort.sha256(sx.PROMPT.encode()), CONTROL: cohort.sha256(cx.PROMPT.encode())},
            "attempts": ev.ATTEMPTS, "budget_usd": BUDGET_USD,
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
    if changed or json.loads((out / "orders.json").read_text()) != orders:
        raise ValueError(f"Holdout seal mismatch in {changed or ['orders.json']}; start a new --output instead")
    return orders


# ---------------------------------------------------------------- generation and judging


def _write_one(store: ev.Store, kind: str, row: dict, backbone: str) -> None:
    if kind == ARM:
        sx.synthesize_one(store, store, row, backbone)
    else:
        cx.control_one(store, row, backbone)


def generate(source: ev.Store, out: ev.Store, events, backbones, workers: int, seed: str) -> dict:
    """Copy N, derive A1sr from the recorded A1 outputs (no calls), then write A1x and Nx."""
    for row in events:
        for backbone in backbones:
            dv.copy_native(source, out, row, backbone)
            dv.derive_one(source, out, row, backbone, BASE)
    jobs = [(kind, row, b) for row in events for b in backbones for kind in (ARM, CONTROL)]
    ev.dispatch(out, _write_one, jobs, workers, seed)
    return {arm: sum(bool(out.read(f"cards/{e['id']}-{b}-{arm}.json")) for e in events for b in backbones)
            for arm in (NATIVE, BASE, ARM, CONTROL)}


def judge_backbones(judge: str, chosen: str | None) -> list[str]:
    """A Claude judge scores only the GPT backbones (cross-family); sol scores all seven."""
    default = GPT if ev.family(ev.JUDGES[judge]) == "claude" else tuple(ev.MODELS)
    return ev.subset(default, chosen)


def ballots_needed(store: ev.Store, events, backbones, pairs, judge: str) -> int:
    count = 0
    for row in events:
        for backbone in backbones:
            for name in pairs:
                pair = PAIRS[name]
                cards = [(store.read(f"cards/{row['id']}-{backbone}-{arm}.json") or {}).get("card") for arm in pair]
                count += sum(all(cards) and not store.read(f"calls/{ev.ballot_key(row['id'], backbone, pair, judge, f)}.json")
                             for f in (0, 1))
    return count


# ---------------------------------------------------------------- cost


def _receipts(folder: Path, pattern: str):
    for path in folder.glob(f"calls/{pattern}"):
        record = json.loads(path.read_text())
        if not record["receipt"].get("reused_from"):
            yield path, record


def _price(record: dict) -> float:
    cost = ev.usd(record["receipt"], record["model"])
    if cost != cost:  # sol ballots have no token price: #72's mean cost per ballot
        return ev.PRIOR_USD["ballot"]["sol"] if record["model"] == ev.JUDGES["sol"] else 0.0
    return cost


def spent(output: Path) -> dict:
    """US$ so far across both studies, sol ballots at #72's rate."""
    totals = {}
    for study in STUDIES:
        for folder in folders(output, study):
            generation = ballots = 0.0
            for path, record in _receipts(folder, "*.json"):
                if path.stem.endswith(("-vote0", "-vote1")):
                    ballots += _price(record)
                else:
                    generation += _price(record)
            if generation or ballots:
                totals[folder.name] = {"generation": round(generation, 2), "ballots": round(ballots, 2)}
    return {"folders": totals, "total": round(sum(v["generation"] + v["ballots"] for v in totals.values()), 2),
            "budget": BUDGET_USD}


def unit_costs(output: Path) -> dict:
    """Mean US$ per event and backbone for each arm, and per ballot for each judge, from dev72."""
    def per_card(folder: Path, arm: str) -> float:
        cards = list(folder.glob(f"cards/*-{arm}.json"))
        cost = sum(_price(record) for _, record in _receipts(folder, f"*-{arm}-[0-9].json"))
        return cost / len(cards) if cards else float("nan")

    def per_ballot(folder: Path, judge: str) -> float:
        costs = [_price(record) for _, record in _receipts(folder, f"*-{judge}-vote[01].json")]
        return statistics.mean(costs) if costs else float("nan")

    control = output / cx.OUT.name
    return {"N": per_card(output / dv.SOURCE.name, NATIVE), "A1": per_card(output / dv.SOURCE.name, "A1"),
            ARM: per_card(output / sx.OUT.name, ARM), CONTROL: per_card(control, CONTROL),
            "sol": per_ballot(control, "sol"), "opus": per_ballot(control, "opus")}


def plan(output: Path, events: int, backbones=tuple(ev.MODELS)) -> dict:
    """Preregistered order of spending (HOLDOUT.md), each step priced from dev72 receipts."""
    unit, jobs = unit_costs(output), events * len(backbones)
    gpt = events * sum(b in GPT for b in backbones)
    steps = [("stage 1: N and A1", jobs * (unit["N"] + unit["A1"])),
             ("stage 2: A1x and Nx", jobs * (unit[ARM] + unit[CONTROL]))]
    for name in ("NxvN", "A1xvNx"):
        steps += [(f"{name}: sol", 2 * jobs * unit["sol"]), (f"{name}: opus on GPT backbones", 2 * gpt * unit["opus"])]
    steps.append(("A1xvN: sol (only if the budget allows)", 2 * jobs * unit["sol"]))
    running, rows = 0.0, []
    for name, cost in steps:
        running += cost
        rows.append({"step": name, "usd": round(cost, 2), "cumulative": round(running, 2)})
    return {"events": events, "backbones": len(backbones), "unit_usd": {k: round(v, 4) for k, v in unit.items()},
            "steps": rows}


def guard(output: Path, estimate: float) -> None:
    """HOLDOUT.md stopping rule: a step whose estimate would pass the budget does not start."""
    total = spent(output)["total"]
    if total + estimate > BUDGET_USD:
        raise SystemExit(f"Spent US${total:.2f}; this step's estimate US${estimate:.2f} would pass the "
                         f"US${BUDGET_USD:.0f} budget. Stopping, as HOLDOUT.md requires.")


# ---------------------------------------------------------------- report and decision


def _verdict(low: float, high: float) -> str:
    return "above" if low > .5 else "below" if high < .5 else "inconclusive"


def pooled(rows: list[dict], seed: str) -> dict:
    """Event-level score: the mean over an event's decided backbones, then over events. Events are one
    per issuer, so resampling events is the issuer cluster bootstrap."""
    by_event = {}
    for row in rows:
        if row["outcome"] is not None:
            by_event.setdefault(row["id"], []).append(row["score"])
    scores = [statistics.mean(values) for values in by_event.values()]
    if not scores:
        return {"events": 0, "score": float("nan"), "ci_low": float("nan"), "ci_high": float("nan"),
                "above": 0, "below": 0, "p": 1.0, "verdict": "inconclusive"}
    low, high = ev.bootstrap(scores, seed)
    above, below = sum(s > .5 for s in scores), sum(s < .5 for s in scores)
    return {"events": len(scores), "score": statistics.mean(scores), "ci_low": low, "ci_high": high,
            "above": above, "below": below, "p": ev.sign_test(above, below), "verdict": _verdict(low, high)}


def _chars(card: dict | None) -> int | None:
    return sum(len(value or "") for value in card.values()) if card else None


def report(store: ev.Store, events, orders, judge: str, study: str, backbones=None, pairs=None) -> dict:
    """Per backbone (Holm across backbones within each pair) and pooled over events, for one judge
    setting: sol on every backbone, or cross (Opus on GPT backbones, sol on Claude backbones)."""
    backbones, pairs = list(backbones or ev.MODELS), list(pairs or PAIRS)
    all_rows, comparisons, pooled_rows = [], [], {}
    for name in pairs:
        pair, rows_for_pair, per_backbone = PAIRS[name], [], []
        for backbone in backbones:
            voter = ev.judge_for(backbone, judge)
            rows = []
            for event in events:
                key = f"{event['id']}-{backbone}"
                finished = {arm: store.read(f"cards/{key}-{arm}.json") for arm in pair}
                cards = {arm: (record or {}).get("card") for arm, record in finished.items()}
                votes = [((store.read(f"calls/{ev.ballot_key(event['id'], backbone, pair, voter, flip)}.json")
                           or {}).get("result") or {}).get("vote") for flip in (0, 1)]
                order = orders[f"{key}-{pair[0]}v{pair[1]}"]
                result = ev.outcome(cards, votes, order, pair) if all(finished.values()) else None
                mapped = ev.arm_votes(votes, order)
                rows.append({"id": event["id"], "issuer": event["target"], "group": event.get("group"),
                             "backbone": backbone, "judge": voter, "comparison": name, "outcome": result,
                             "score": None if result is None else {pair[0]: 1.0, pair[1]: 0.0}.get(result, .5),
                             "valid_pair": all(cards.values()), "order": "".join(order),
                             "vote_1": mapped[0], "vote_2": mapped[1],
                             "chars_first": _chars(cards[pair[0]]), "chars_second": _chars(cards[pair[1]])})
            done = [row for row in rows if row["outcome"] is not None]
            win, loss = (sum(row["outcome"] == arm for row in done) for arm in pair)
            scores = [row["score"] for row in done]
            low, high = ev.bootstrap(scores, f"{study}-{name}-{backbone}-{judge}") if scores else (float("nan"),) * 2
            median = lambda field: statistics.median([r[field] for r in rows if r[field]] or [float("nan")])
            per_backbone.append({
                "comparison": name, "role": ROLES[name], "backbone": backbone, "judge": voter, "events": len(rows),
                "pending": len(rows) - len(done), "win": win, "tie": len(done) - win - loss, "loss": loss,
                "score": statistics.mean(scores) if scores else float("nan"), "ci_low": low, "ci_high": high,
                "p": ev.sign_test(win, loss), "valid_pairs": sum(row["valid_pair"] for row in done),
                "median_chars_first": median("chars_first"), "median_chars_second": median("chars_second")})
            rows_for_pair += rows
        for row, adjusted in zip(per_backbone, ev.holm([row["p"] for row in per_backbone])):
            row["holm_p"] = adjusted
        comparisons += per_backbone
        all_rows += rows_for_pair
        pooled_rows[name] = {"comparison": name, "role": ROLES[name], "judge": judge, "pairs": len(rows_for_pair),
                             "pending": sum(row["outcome"] is None for row in rows_for_pair),
                             **pooled(rows_for_pair, f"{study}-{name}-{judge}-events")}
    summary = {"judge": judge, "study": study, "comparisons": comparisons, "pooled": pooled_rows}
    folder = store.root / "report" / judge
    folder.mkdir(parents=True, exist_ok=True)
    ev._write_csv(folder / "pairs.csv", all_rows)
    ev._write_csv(folder / "comparisons.csv", comparisons)
    ev._write_csv(folder / "pooled.csv", list(pooled_rows.values()))
    (folder / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    return summary


def decide(sol: dict, cross: dict, audit: dict | None) -> dict:
    """The decision rules of HOLDOUT.md, applied to finished reports."""
    def verdicts(name):
        return tuple(summary["pooled"].get(name, {}).get("verdict") for summary in (sol, cross))

    def incomplete(name):
        """HOLDOUT.md: more than 10% of a comparison's pairs still pending after the retry pass."""
        rows = [summary["pooled"][name] for summary in (sol, cross) if name in summary["pooled"]]
        return any(row["pending"] > .1 * row["pairs"] for row in rows)

    def audit_row(name):
        return next((row for row in (audit or {}).get("comparisons", [])
                     if row["comparison"] == name and row["measure"] == "no_source"), None)

    result = {}
    if "NxvN" in sol["pooled"] and "NxvN" in cross["pooled"]:
        pair = verdicts("NxvN")
        faith = audit_row(f"{CONTROL} vs {NATIVE}")
        degraded = None if faith is None else faith["p"] < .05 and faith["more"] > faith["fewer"]
        if pair == ("above", "above"):
            outcome = ("pending_audit" if degraded is None else
                       "confirmed_but_less_faithful" if degraded else "confirmed")
        elif "above" in pair and "below" in pair:
            outcome = "judges_disagree"
        elif "above" in pair:
            outcome = "one_judge"
        elif "below" in pair:
            outcome = "nx_loses"
        else:
            outcome = "not_confirmed"
        wins = [row["backbone"] for row in sol["comparisons"]
                if row["comparison"] == "NxvN" and row["score"] > .5 and row["holm_p"] < .05]
        result["primary"] = {"comparison": "Nx vs N", "sol": pair[0], "cross": pair[1], "faithfulness_degraded": degraded,
                             "outcome": outcome, "backbones_won_sol_holm": wins, "incomplete": incomplete("NxvN")}
    if "A1xvNx" in sol["pooled"] and "A1xvNx" in cross["pooled"]:
        pair = verdicts("A1xvNx")
        outcome = ("shortlist_adds" if pair == ("above", "above") else
                   "shortlist_costs" if pair == ("below", "below") else "no_detectable_difference")
        result["secondary"] = {"comparison": "A1x vs Nx", "sol": pair[0], "cross": pair[1], "outcome": outcome,
                               "faithfulness_gain": (audit or {}).get("decision", {}).get("faithfulness_gain"),
                               "incomplete": incomplete("A1xvNx")}
    if "A1xvN" in sol["pooled"]:
        result["exploratory"] = {"comparison": "A1x vs N", "sol": sol["pooled"]["A1xvN"], "incomplete": incomplete("A1xvN")}
    return result


# ---------------------------------------------------------------- number audit


@contextmanager
def audit_folders(study: str):
    """Point the unchanged dev72 audit (rule 2) at this study's folder."""
    saved = au.ARMS, au.SHORTLIST, au.OUT
    folder = f"{study}-confirm"
    au.ARMS = {arm: (folder, SEAL) for arm in saved[0]}
    au.SHORTLIST = folder + "/shortlists/{key}-" + BASE + ".json"
    au.OUT = f"{study}-audit"
    try:
        yield
    finally:
        au.ARMS, au.SHORTLIST, au.OUT = saved


# ---------------------------------------------------------------- command line


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("phase", choices=("redact", "plan", "generate", "judge", "audit", "report", "spend"))
    parser.add_argument("--study", choices=STUDIES, default="holdout")
    parser.add_argument("--output", type=Path, default=ev.OUTPUT)
    parser.add_argument("--events", help="comma-separated event ids (smoke runs)")
    parser.add_argument("--backbones", help=f"comma-separated subset of {','.join(ev.MODELS)}")
    parser.add_argument("--pairs", default=DEFAULT_PAIRS, help=f"comma-separated subset of {','.join(PAIRS)}")
    parser.add_argument("--judge", default="sol", help=f"judge phase: one of {','.join(ev.JUDGES)}")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--max-calls", type=int)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    root = Path.cwd()
    if args.phase == "redact":
        print(json.dumps({"redacted": redact(root, args.output)}))
        return
    if args.phase == "plan":
        print(json.dumps(plan(args.output, cohort.SIZES[args.study]), indent=1))
        return
    if args.phase == "spend":
        print(json.dumps(spent(args.output), indent=1))
        return
    all_events, event_source = ev.load_events(root, args.study)
    events = [e for e in all_events if e["id"] in ev.subset([e["id"] for e in all_events], args.events)]
    pairs = ev.subset(PAIRS, args.pairs)
    orders = seal(root, args.output, args.study, all_events, event_source)
    source, out = folders(args.output, args.study)
    if args.phase == "generate":
        backbones = ev.subset(ev.MODELS, args.backbones)
        unit = unit_costs(args.output)
        missing = {arm: sum(not (out / "cards" / f"{e['id']}-{b}-{arm}.json").exists()
                            for e in events for b in backbones) for arm in (ARM, CONTROL)}
        estimate = sum(count * unit[arm] for arm, count in missing.items())
        if args.dry_run:
            print(json.dumps({"jobs": missing, "usd_estimate": round(estimate, 2), **spent(args.output)}))
            return
        guard(args.output, estimate)
        store = ev.Store(out, max_calls=args.max_calls)
        cards = generate(ev.Store(source), store, events, backbones, args.workers, f"econgen-{args.study}-confirm")
        print(json.dumps({"cards": cards, "new_calls": store.calls, "stopped": store.stop.is_set()}))
    elif args.phase == "judge":
        if args.judge not in ev.JUDGES:
            raise SystemExit(f"--judge must be one of {sorted(ev.JUDGES)}")
        backbones = judge_backbones(args.judge, args.backbones)
        store = ev.Store(out, max_calls=args.max_calls)
        count = ballots_needed(store, events, backbones, pairs, args.judge)
        estimate = count * unit_costs(args.output)[args.judge if args.judge in ("sol", "opus") else "opus"]
        if args.dry_run:
            print(json.dumps({"ballots": count, "usd_estimate": round(estimate, 2), **spent(args.output)}))
            return
        guard(args.output, estimate)
        jobs = [(row, b, PAIRS[name], args.judge, flip, orders)
                for row in events for b in backbones for name in pairs for flip in (0, 1)]
        ev.dispatch(store, ev.judge_one, jobs, args.workers, f"econgen-{args.study}-confirm-judge-{args.judge}")
        print(json.dumps({"calls": store.calls, "stopped": store.stop.is_set(),
                          "still_needed": ballots_needed(store, events, backbones, pairs, args.judge)}))
    elif args.phase == "audit":
        with audit_folders(args.study):
            summary = au.audit(args.output, events, root, ev.subset(ev.MODELS, args.backbones))
        print(json.dumps({"decision": summary["decision"], "arms": summary["arms"]}, ensure_ascii=False, indent=1))
    else:
        store = ev.Store(out)
        backbones = ev.subset(ev.MODELS, args.backbones)
        summaries = {judge: report(store, events, orders, judge, args.study, backbones, pairs)
                     for judge in ("sol", "cross")}
        audit = json.loads(p.read_text()) if (p := args.output / f"{args.study}-audit" / "summary.json").exists() else None
        decision = decide(summaries["sol"], summaries["cross"], audit)
        (out / "decision.json").write_text(json.dumps(decision, ensure_ascii=False, indent=1))
        for judge, summary in summaries.items():
            print(judge, json.dumps(list(summary["pooled"].values()), ensure_ascii=False))
        print(json.dumps(decision, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
