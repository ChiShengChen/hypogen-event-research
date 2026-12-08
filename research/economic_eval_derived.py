"""Derived dev72 arms from recorded outputs, with no new generation calls (S1 selection, S2 repair).

The sealed dev72 run showed every Hypogen arm losing to the native answer. The selected card came
from `hypotheses`, which never fills financial_effect, baseline or public_check, while fully filled
`stance_cases` and `business_linkages` candidates sat unselected in most shortlists. These arms test
two product changes on the same recorded generator outputs, so compute and evidence stay equal to N:

S1 "complete card first": from the same validated #61 shortlist, keep the first candidate, in the
shortlist's own order, whose seven judged fields are all non-empty; fall back to the #61 first
selection when none is.

S2 "format repair": before the unchanged #61 build_report, copy the research target and horizon into
each hypothesis, and drop assessment entries whose evidence citations are invisible or repeated.
Content omissions (no bull/bear pair, identical mechanisms) are not repaired. The first recorded
attempt that passes is kept, as a product with the repair built in would.

Arms (base arm, repair): A0s and A1s apply S1; A0sr and A1sr apply S1 and S2. Each is judged against
the recorded N card with #72's judge prompt, projection and two order-swapped ballots, in the source
run's presentation order for the base comparison. A ballot whose prompt is byte-identical to one
already recorded (same cards, order and judge) reuses that ballot at no cost and records its source.

    python -m research.economic_eval_derived derive
    python -m research.economic_eval_derived judge --judge sol --dry-run
    python -m research.economic_eval_derived judge --judge sol --max-calls 800
    python -m research.economic_eval_derived report --judge cross
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from research import economic_eval as ev
from research import economic_eval_cohort as cohort
from research_app.research import build_context, build_report

VARIANTS = {"A0s": ("A0", False), "A1s": ("A1", False), "A0sr": ("A0", True), "A1sr": ("A1", True)}
SOURCE = ev.OUTPUT / "dev72"
OUT = ev.OUTPUT / "dev72-derived"
SEALED_CODE = ("research/economic_eval_derived.py",) + ev.SEALED_CODE


def complete(card: dict) -> bool:
    return all(str(card.get(field) or "").strip() for field in ev.FIELDS)


def complete_first(shortlist: dict) -> tuple[dict, str]:
    """S1: the first fully filled candidate in shortlist order, else the #61 first selection."""
    chosen = next((card for card in shortlist["candidates"] if complete(card)), None)
    if chosen:
        return chosen, "complete_first"
    first = shortlist["selected_ids"][0]  # IndexError on an empty shortlist, as in #61
    return next(card for card in shortlist["candidates"] if card["id"] == first), "fallback_first_selected"


def repair(raw: dict, context: dict) -> tuple[dict, list[str]]:
    """S2: format-only changes before #61 validation; returns the repaired draft and what changed."""
    raw, actions = copy.deepcopy(raw), []
    visible = {item["id"] for item in context["evidence"] if item["kind"] != "scenario"}
    for index, hypothesis in enumerate(raw.get("hypotheses") or []):
        for field in ("target", "horizon"):
            if hypothesis.get(field) != context[field]:
                hypothesis[field] = context[field]
                actions.append(f"hypotheses/{index}/{field}")
    assessment = raw.get("assessment") or {}
    seen, limits = set(), []
    for index, entry in enumerate(assessment.get("evidence_limits") or []):
        ref = entry.get("evidence_id")
        if ref in visible and ref not in seen:
            seen.add(ref)
            limits.append(entry)
        else:
            actions.append(f"assessment/evidence_limits/{index}")
    if "evidence_limits" in assessment:
        assessment["evidence_limits"] = limits
    for field in ("public_checks", "supply_chain"):
        if field in assessment:
            kept = [entry for entry in assessment[field] if set(entry.get("evidence_ids") or []) <= visible]
            actions += [f"assessment/{field}/{index}" for index, entry in enumerate(assessment[field])
                        if entry not in kept]
            assessment[field] = kept
    return raw, actions


class Replay(ev.EconomicScenarioCodex):
    """The production generator answering from a recorded draft instead of a model call."""

    def __init__(self, draft: dict, arm: str):
        super().__init__(arm)
        self.draft = draft

    def _generate(self, schema, instruction, data):
        return schema.model_validate(self.draft)


def derive_one(source: ev.Store, out: ev.Store, row: dict, backbone: str, variant: str) -> None:
    base, repaired = VARIANTS[variant]
    key = f"{row['id']}-{backbone}"
    original = source.read(f"cards/{key}-{base}.json")
    if original is None or out.read(f"cards/{key}-{variant}.json"):
        return  # source job unfinished, or already derived
    shortlist, attempt, actions, errors = None, None, [], []
    if not repaired:
        if original["card"]:
            attempt = original["attempts"] - 1
            shortlist = source.read(f"shortlists/{key}-{base}-{attempt}.json")
        errors = list(original["errors"])
    else:
        event = ev.make_event(row)
        context = build_context(event)
        for index in range(original["attempts"]):
            recorded = source.read(f"calls/{key}-{base}-{index}.json")
            if not recorded:
                errors.append(original["errors"][index] if index < len(original["errors"]) else "no recorded output")
                continue
            draft, changed = repair(recorded["result"], context)
            try:
                candidate = build_report(event, Replay(draft, base))["hypothesis_shortlist"]
                complete_first(candidate)
            except Exception as exc:
                errors.append(f"{type(exc).__name__}: {exc}"[:1000])
                continue
            if not changed and original["card"] and index == original["attempts"] - 1:
                if candidate != source.read(f"shortlists/{key}-{base}-{index}.json"):
                    raise ValueError(f"replay of {key}-{base}-{index} differs from the recorded shortlist")
            shortlist, attempt, actions = candidate, index, changed
            break
    card, rule, field = None, None, None
    if shortlist is not None:
        chosen, rule = complete_first(shortlist)
        card, field = {name: chosen[name] for name in ev.FIELDS}, chosen["source_field"]
        out.write(f"shortlists/{key}-{variant}.json", shortlist)
    out.write(f"cards/{key}-{variant}.json", {
        "card": card, "errors": errors, "base": base, "source_attempt": attempt, "rule": rule,
        "selection": field, "repairs": actions, "same_as_source": card is not None and card == original["card"],
        "seconds": original["seconds"]})


def copy_native(source: ev.Store, out: ev.Store, row: dict, backbone: str) -> None:
    name = f"cards/{row['id']}-{backbone}-{ev.NATIVE}.json"
    record = source.read(name)
    if record and not out.read(name):
        out.write(name, record)


def derived_orders(source_orders: dict, events: list[dict]) -> dict:
    """Each derived arm takes its base arm's sealed presentation order against N."""
    return {f"{e['id']}-{b}-{v}v{ev.NATIVE}": [v if arm == base else arm
                                               for arm in source_orders[f"{e['id']}-{b}-{base}v{ev.NATIVE}"]]
            for e in events for b in ev.MODELS for v, (base, _) in VARIANTS.items()}


def seal(root: Path, out: Path, source: Path, events: list[dict], event_source: str) -> dict:
    """Check the source run against today's code, then fix this run's spec and orders."""
    source_orders = ev.seal_run(root, source, "dev72", events, event_source)
    orders = derived_orders(source_orders, events)
    spec = {"source": str(source), "source_run_seal": cohort.sha256((source / "run-seal.json").read_bytes()),
            "variants": {name: list(value) for name, value in VARIANTS.items()},
            "orders_sha256": cohort.sha256(json.dumps(orders, sort_keys=True).encode()),
            "code": {path: cohort.sha256((root / path).read_bytes()) for path in SEALED_CODE}}
    path = out / "derived-seal.json"
    if not path.exists():
        out.mkdir(parents=True, exist_ok=True)
        (out / "orders.json").write_text(json.dumps(orders, indent=1))
        path.write_text(json.dumps(spec | {"sealed_at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
                                   ensure_ascii=False, indent=1))
    sealed = json.loads(path.read_text())
    changed = [key for key in spec if spec[key] != sealed.get(key)]
    if changed:
        raise ValueError(f"Derived seal mismatch in {changed}; start a new --out folder instead")
    return orders


# ---------------------------------------------------------------- judging


def ballot_prompt(row: dict, cards: dict, order: list, flip: int) -> str:
    """The prompt ev.judge_one sends, for counting and reuse lookups."""
    order = order[::-1 if flip else 1]
    data = {"event": row["evidence"], "issuer": row["target"], "as_of": row["date"],
            "horizon_days": ev.HORIZON_DAYS,
            **{label: {field: value for field, value in cards[arm].items() if value}
               for label, arm in zip(("A", "B"), order)}}
    return ev.JUDGE_PROMPT + json.dumps(data, ensure_ascii=False)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


class Reuse:
    """Transport that answers a byte-identical recorded ballot from disk, else calls the judge."""

    def __init__(self, folders: list[Path], transport=ev.route):
        self.index, self.transport = {}, transport
        for folder in folders:
            for path in sorted(folder.glob("calls/*-vote[01].json")):
                record = json.loads(path.read_text())
                if record.get("receipt", {}).get("reused_from"):
                    continue
                self.index.setdefault((record["model"], record["prompt_sha256"]),
                                      (f"{folder.name}/{path.stem}", record["result"]))

    def find(self, model: str, prompt: str):
        return self.index.get((model, _sha(prompt)))

    def __call__(self, model: str, prompt: str, schema: dict):
        hit = self.find(model, prompt)
        if hit:
            return hit[1], {"seconds": 0.0, "usage": {}, "cost_usd": 0.0, "reused_from": hit[0]}
        return self.transport(model, prompt, schema)


def ballots(store: ev.Store, reuse: Reuse, events, backbones, variants, judge: str, orders: dict) -> dict:
    """Ballots still to cast: how many a recorded ballot answers and how many need the judge."""
    counts = {"recorded": 0, "reusable": 0, "new": 0, "no_pair": 0}
    for row in events:
        for backbone in backbones:
            key = f"{row['id']}-{backbone}"
            for variant in variants:
                cards = {arm: (store.read(f"cards/{key}-{arm}.json") or {}).get("card")
                         for arm in (variant, ev.NATIVE)}
                for flip in (0, 1):
                    if not all(cards.values()):
                        counts["no_pair"] += 1
                    elif store.read(f"calls/{ev.ballot_key(row['id'], backbone, (variant, ev.NATIVE), judge, flip)}.json"):
                        counts["recorded"] += 1
                    elif reuse.find(ev.JUDGES[judge], ballot_prompt(row, cards, orders[f"{key}-{variant}vN"], flip)):
                        counts["reusable"] += 1
                    else:
                        counts["new"] += 1
    return counts


def ballot_usd(folder: Path, judge: str) -> float:
    """Mean recorded cost of this judge's ballots in the source run (#72's table for sol)."""
    costs = [ev.usd(record["receipt"], record["model"]) for record in
             (json.loads(p.read_text()) for p in folder.glob(f"calls/*-{judge}-vote[01].json"))
             if not record["receipt"].get("reused_from")]
    costs = [cost for cost in costs if cost == cost]
    return sum(costs) / len(costs) if costs else ev.PRIOR_USD["ballot"].get(judge, float("nan"))


# ---------------------------------------------------------------- report


def report(store: ev.Store, source: ev.Store, events, orders, judge="sol", claude_judge="opus",
           backbones=None, variants=None) -> dict:
    backbones, variants = list(backbones or ev.MODELS), list(variants or VARIANTS)
    before = {}
    for name in {ev.judge_for(b, judge, claude_judge) for b in backbones} | {judge}:
        summary = source.read(f"report/{name}/summary.json") or {}
        before.update({(row["backbone"], row["judge"], row["comparison"]): row["score"]
                       for row in summary.get("comparisons", [])})
    pairs, comparisons, derivation = [], [], []
    for backbone in backbones:
        voter = ev.judge_for(backbone, judge, claude_judge)
        for variant in variants:
            pair, rows = (variant, ev.NATIVE), []
            for event in events:
                key = f"{event['id']}-{backbone}"
                finished = {arm: store.read(f"cards/{key}-{arm}.json") for arm in pair}
                cards = {arm: (record or {}).get("card") for arm, record in finished.items()}
                votes = [((store.read(f"calls/{ev.ballot_key(event['id'], backbone, pair, voter, flip)}.json")
                           or {}).get("result") or {}).get("vote") for flip in (0, 1)]
                order = orders[f"{key}-{variant}vN"]
                mapped = ev.arm_votes(votes, order)
                rows.append({"id": event["id"], "issuer": event["target"], "backbone": backbone, "judge": voter,
                             "comparison": f"{variant} vs N", "valid_pair": all(cards.values()),
                             "outcome": ev.outcome(cards, votes, order, pair) if all(finished.values()) else None,
                             "order": "".join(order), "vote_1": mapped[0], "vote_2": mapped[1],
                             "selection": (finished[variant] or {}).get("selection"),
                             "rule": (finished[variant] or {}).get("rule")})
            pairs.extend(rows)
            done = [row for row in rows if row["outcome"] is not None]
            win, loss = (sum(row["outcome"] == arm for row in done) for arm in pair)
            scores = [{variant: 1.0, ev.NATIVE: 0.0}.get(row["outcome"], .5) for row in done]
            low, high = ev.bootstrap(scores, f"{backbone}-{variant}vN") if scores else (float("nan"),) * 2
            comparisons.append({
                "backbone": backbone, "judge": voter, "comparison": f"{variant} vs N", "events": len(rows),
                "pending": len(rows) - len(done), "win": win, "tie": len(done) - win - loss, "loss": loss,
                "score": sum(scores) / len(scores) if scores else float("nan"), "ci_low": low, "ci_high": high,
                "p": ev.sign_test(win, loss),
                "source_score": before.get((backbone, voter, f"{VARIANTS[variant][0]} vs N"), float("nan")),
                "valid_pairs": sum(row["valid_pair"] for row in done)})
            records = [store.read(f"cards/{e['id']}-{backbone}-{variant}.json") or {} for e in events]
            derivation.append({"backbone": backbone, "variant": variant,
                               "delivered": sum(bool(r.get("card")) for r in records),
                               "complete_first": sum(r.get("rule") == "complete_first" for r in records),
                               "fallback": sum(r.get("rule") == "fallback_first_selected" for r in records),
                               "repaired": sum(bool(r.get("repairs")) for r in records),
                               "same_as_source": sum(bool(r.get("same_as_source")) for r in records)})
    for variant in variants:
        rows = [row for row in comparisons if row["comparison"] == f"{variant} vs N"]
        for row, adjusted in zip(rows, ev.holm([row["p"] for row in rows])):
            row["holm_p"] = adjusted
    reused = new = 0
    spent = 0.0
    for path in store.root.glob("calls/*-vote[01].json"):
        record = json.loads(path.read_text())
        if record["receipt"].get("reused_from"):
            reused += 1
        else:
            new += 1
            cost = ev.usd(record["receipt"], record["model"])
            spent += cost if cost == cost else 0.0
    summary = {"judge": judge, "comparisons": comparisons, "derivation": derivation,
               "ballots": {"reused": reused, "new": new, "usd_priced": round(spent, 2)}}
    folder = store.root / "report" / judge
    folder.mkdir(parents=True, exist_ok=True)
    for name, rows in (("pairs", pairs), ("comparisons", comparisons), ("derivation", derivation)):
        ev._write_csv(folder / f"{name}.csv", rows)
    (folder / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    return summary


# ---------------------------------------------------------------- command line


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("phase", choices=("derive", "judge", "report"))
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--backbones", help=f"comma-separated subset of {','.join(ev.MODELS)}")
    parser.add_argument("--variants", help=f"comma-separated subset of {','.join(VARIANTS)}")
    parser.add_argument("--judge", default="sol", help=f"one of {','.join(ev.JUDGES)}; report also accepts 'cross'")
    parser.add_argument("--claude-judge", default="opus")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--max-calls", type=int, help="stop dispatch after this many ballots (reused ones count)")
    parser.add_argument("--dry-run", action="store_true", help="judge: count ballots and estimate cost only")
    args = parser.parse_args()
    root = Path.cwd()
    events, event_source = ev.load_events(root, "dev72")
    backbones, variants = ev.subset(ev.MODELS, args.backbones), ev.subset(VARIANTS, args.variants)
    if args.judge not in ev.JUDGES and not (args.phase == "report" and args.judge == "cross"):
        raise SystemExit(f"--judge must be one of {sorted(ev.JUDGES)}")
    orders = seal(root, args.out, args.source, events, event_source)
    source = ev.Store(args.source)
    if args.phase == "derive":
        out = ev.Store(args.out)
        for row in events:
            for backbone in backbones:
                copy_native(source, out, row, backbone)
                for variant in variants:
                    derive_one(source, out, row, backbone, variant)
        print(json.dumps(report(out, source, events, orders, backbones=backbones,
                                variants=variants)["derivation"], indent=1))
    elif args.phase == "judge":
        # Plain variants first, so a repaired card identical to its plain card reuses that ballot.
        for group in ([v for v in variants if not VARIANTS[v][1]], [v for v in variants if VARIANTS[v][1]]):
            reuse = Reuse([args.source, args.out])
            store = ev.Store(args.out, transport=reuse, max_calls=args.max_calls)
            if args.dry_run:
                counts = ballots(store, reuse, events, backbones, group, args.judge, orders)
                print(json.dumps({"variants": group, **counts,
                                  "usd_estimate": round(counts["new"] * ballot_usd(args.source, args.judge), 2)}))
                continue
            jobs = [(row, b, (v, ev.NATIVE), args.judge, flip, orders)
                    for row in events for b in backbones for v in group for flip in (0, 1)]
            ev.dispatch(store, ev.judge_one, jobs, args.workers, f"econgen-derived-judge-{args.judge}")
            print(json.dumps({"variants": group, "calls": store.calls, "stopped": store.stop.is_set()}))
            if store.stop.is_set():
                break
    else:
        summary = report(ev.Store(args.out), source, events, orders, args.judge, args.claude_judge,
                         backbones, variants)
        print(json.dumps([{k: row[k] for k in ("backbone", "judge", "comparison", "win", "tie", "loss", "pending",
                                               "score", "source_score")} for row in summary["comparisons"]],
                         ensure_ascii=False, indent=1))
        print(json.dumps(summary["ballots"]))


if __name__ == "__main__":
    main()
