"""Ng: a generic second pass on the native card, the compute and length control for Nr.

Nr (research/economic_eval_revise.py) makes one call more than N and its cards run about half as long
again. Ng gets the same draft, the same inputs, the same extra call and the same two refusals (a blanked
field, an unsourced number), but no defect list: it is asked to review the draft and improve what needs
improving. Nr versus Ng then asks whether the defect list adds anything beyond a second pass.

    python -m research.economic_eval_revise_control generate --study dev72 --backbones Terra
    python -m research.economic_eval_revise_control judge --study dev72 --backbones Terra --judge sol
    python -m research.economic_eval_revise_control report --study dev72 --backbones Terra --judge sol
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

from research import economic_eval as ev
from research import economic_eval_audit as au
from research import economic_eval_cohort as cohort
from research import economic_eval_revise as rv
from research_app.research import build_context

ARM, CONTROL, DRAFT = rv.ARM, "Ng", rv.DRAFT
PAIRS = {"NrvNg": (ARM, CONTROL), "NgvN": (CONTROL, DRAFT)}
SEAL = "revise-control-seal.json"
SEALED_CODE = ("research/economic_eval_revise_control.py",) + rv.SEALED_CODE
PROMPT = ("你是研究審稿人。draft 是研究員就此事件寫的首選假說，evidence 是截止日可見的原始證據。"
          "請審閱 draft，改進你認為需要改進的地方，用繁體中文交回定稿。可以補充內容。"
          "不得新增 evidence 沒有的數字或事件；推算要寫出算式。\n")


def prompt(row: dict, draft: dict) -> str:
    context = build_context(ev.make_event(row))
    data = {key: context[key] for key in ("event_text", "as_of", "target", "horizon", "evidence", "claims",
                                          "supply_edges")}
    data["draft"] = {field: draft.get(field) or "" for field in ev.FIELDS}
    return PROMPT + ev.SUFFIX + json.dumps(data, ensure_ascii=False)


def check(answer: dict, draft: dict, row: dict, seen) -> dict:
    """Nr's two refusals, without the defect list."""
    card = {field: (answer.get(field) or "").strip() for field in ev.FIELDS}
    blanked = [field for field in ev.FIELDS if (draft.get(field) or "").strip() and not card[field]]
    if blanked:
        raise ValueError(f"revision blanks {blanked}")
    added = rv.unsourced_additions(card, draft, row, seen)
    if added:
        raise ValueError(f"revision adds numbers with no source: {added}")
    return card


def control_one(out: ev.Store, row: dict, backbone: str) -> None:
    key = f"{row['id']}-{backbone}"
    if out.read(f"cards/{key}-{CONTROL}.json") or out.stop.is_set():
        return
    draft = (out.read(f"cards/{key}-{DRAFT}.json") or {}).get("card")
    if not draft:
        return
    card, errors, attempt, start = None, [], 0, time.monotonic()
    seen, text = au.visible(row), prompt(row, draft)
    for attempt in range(ev.ATTEMPTS):
        try:
            card = check(out.call(f"{key}-{CONTROL}-{attempt}", ev.MODELS[backbone], text, ev.CARD_SCHEMA),
                         draft, row, seen)
            break
        except (ev.Unavailable, ev.BudgetExhausted):
            return
        except Exception as exc:
            card = None
            errors.append(f"{type(exc).__name__}: {exc}"[:1000])
    out.write(f"cards/{key}-{CONTROL}.json", {
        "card": card or draft, "patched": card is not None and not rv.same(card, draft),
        "fallback": card is None, "errors": errors, "attempts": attempt + 1, "seconds": time.monotonic() - start})


def make_orders(study: str, events: list[dict]) -> dict:
    rng = random.Random(f"econgen-order-{study}-revise-control")
    return {f"{e['id']}-{b}-{name}": rng.choice([list(pair), list(pair[::-1])])
            for e in events for b in ev.MODELS for name, pair in PAIRS.items()}


def seal(root: Path, out: Path, revise: Path, study: str, events: list[dict]) -> dict:
    orders = make_orders(study, events)
    spec = {"study": study, "revise_seal": cohort.sha256((revise / rv.SEAL).read_bytes()),
            "prompt_sha256": cohort.sha256(PROMPT.encode()), "attempts": ev.ATTEMPTS,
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
        raise ValueError(f"Revise-control seal mismatch in {changed}; start a new --out folder instead")
    return orders


def _chars(card: dict | None) -> int | None:
    return sum(len(value or "") for value in card.values()) if card else None


def report(store: ev.Store, events, orders, pair_name="NrvNg", judge="sol", claude_judge="opus",
           backbones=None) -> dict:
    backbones, pair = list(backbones or ev.MODELS), PAIRS[pair_name]
    first, second = pair
    pairs, comparisons = [], []
    for backbone in backbones:
        voter = ev.judge_for(backbone, judge, claude_judge)
        rows = []
        for event in events:
            key = f"{event['id']}-{backbone}"
            finished = {arm: store.read(f"cards/{key}-{arm}.json") for arm in pair}
            cards = {arm: (record or {}).get("card") for arm, record in finished.items()}
            unchanged = all(cards.values()) and rv.same(cards[first], cards[second])
            votes = [((store.read(f"calls/{ev.ballot_key(event['id'], backbone, pair, voter, flip)}.json")
                       or {}).get("result") or {}).get("vote") for flip in (0, 1)]
            order = orders[f"{key}-{pair_name}"]
            mapped = ev.arm_votes(votes, order)
            result = None
            if all(finished.values()):
                result = "tie" if unchanged else ev.outcome(cards, votes, order, pair)
            rows.append({"id": event["id"], "issuer": event["target"], "group": event.get("group"),
                         "backbone": backbone, "judge": voter, "comparison": f"{first} vs {second}",
                         "outcome": result, "order": "".join(order), "vote_1": mapped[0], "vote_2": mapped[1],
                         f"chars_{first}": _chars(cards[first]), f"chars_{second}": _chars(cards[second])})
        pairs.extend(rows)
        done = [row for row in rows if row["outcome"] is not None]
        win, loss = (sum(row["outcome"] == arm for row in done) for arm in pair)
        scores = [{first: 1.0, second: 0.0}.get(row["outcome"], .5) for row in done]
        low, high = ev.bootstrap(scores, f"{backbone}-{pair_name}") if scores else (float("nan"),) * 2
        records = [store.read(f"cards/{e['id']}-{backbone}-{CONTROL}.json") for e in events]
        comparisons.append({
            "backbone": backbone, "judge": voter, "comparison": f"{first} vs {second}", "events": len(rows),
            "pending": len(rows) - len(done), "win": win, "tie": len(done) - win - loss, "loss": loss,
            "score": sum(scores) / len(scores) if scores else float("nan"), "ci_low": low, "ci_high": high,
            "p": ev.sign_test(win, loss),
            "control_patched": sum(bool(r and r["patched"]) for r in records),
            "control_fallback": sum(bool(r and r["fallback"]) for r in records),
            "median_chars": {arm: statistics.median([r[f"chars_{arm}"] for r in rows if r[f"chars_{arm}"]]
                                                    or [float("nan")]) for arm in pair},
            "no_source_per_card": {arm: rv._no_source(store, events, backbone, arm) for arm in pair}})
    generation = [json.loads(p.read_text()) for p in store.root.glob(f"calls/*-{CONTROL}-[0-9].json")]
    ballots = {}
    for name in ev.JUDGES:
        records = [json.loads(p.read_text()) for p in store.root.glob(f"calls/*-{pair_name}-{name}-vote[01].json")]
        if records:
            ballots[name] = {"count": len(records), "usd": round(sum(rv.ballot_usd(r, name) for r in records), 2)}
    summary = {"judge": judge, "pair": pair_name, "comparisons": comparisons,
               "generation": {"calls": len(generation),
                              "usd": round(sum(ev.usd(r["receipt"], r["model"]) for r in generation), 2)},
               "ballots": ballots}
    folder = store.root / "report" / f"{pair_name}-{judge}"
    folder.mkdir(parents=True, exist_ok=True)
    ev._write_csv(folder / "pairs.csv", pairs)
    (folder / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("phase", choices=("generate", "judge", "report"))
    parser.add_argument("--study", choices=rv.STUDIES, required=True)
    parser.add_argument("--output", type=Path, default=ev.OUTPUT, help="folder that holds every study's records")
    parser.add_argument("--revise", type=Path, help="the study's Nr run; default <output>/<study>-revise")
    parser.add_argument("--out", type=Path, help="default <output>/<study>-revise-control")
    parser.add_argument("--pair", choices=tuple(PAIRS), default="NrvNg")
    parser.add_argument("--backbones", help=f"comma-separated subset of {','.join(ev.MODELS)}")
    parser.add_argument("--events", help="comma-separated event ids")
    parser.add_argument("--judge", default="sol", help=f"one of {','.join(ev.JUDGES)}; report also accepts 'cross'")
    parser.add_argument("--claude-judge", default="opus")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-calls", type=int)
    args = parser.parse_args()
    root = Path.cwd()
    revise = args.revise or args.output / f"{args.study}-revise"
    out = args.out or args.output / f"{args.study}-revise-control"
    all_events, _ = ev.load_events(root, args.study)
    events = [e for e in all_events if e["id"] in ev.subset([e["id"] for e in all_events], args.events)]
    backbones = ev.subset(ev.MODELS, args.backbones)
    if args.judge not in ev.JUDGES and not (args.phase == "report" and args.judge == "cross"):
        raise SystemExit(f"--judge must be one of {sorted(ev.JUDGES)}")
    orders = seal(root, out, revise, args.study, all_events)
    store = ev.Store(out, max_calls=args.max_calls)
    if args.phase == "generate":
        source = ev.Store(revise)
        for row in events:
            for backbone in backbones:
                for arm in (DRAFT, ARM):
                    rv.copy_card(source, store, row, backbone, arm)
        ev.dispatch(store, control_one, [(row, b) for row in events for b in backbones], args.workers,
                    f"econgen-revise-control-{args.study}")
        cards = [store.read(f"cards/{row['id']}-{b}-{CONTROL}.json") for row in events for b in backbones]
        print(json.dumps({"new_calls": store.calls, "stopped": store.stop.is_set(),
                          "cards": sum(bool(c) for c in cards),
                          "patched": sum(bool(c and c["patched"]) for c in cards),
                          "fallback": sum(bool(c and c["fallback"]) for c in cards)}))
    elif args.phase == "judge":
        jobs = rv.ballot_jobs(store, events, backbones, PAIRS[args.pair], args.judge, orders)
        ev.dispatch(store, ev.judge_one, jobs, args.workers, f"econgen-revise-control-judge-{args.pair}-{args.judge}")
        print(json.dumps({"calls": store.calls, "stopped": store.stop.is_set()}))
    else:
        summary = report(store, events, orders, args.pair, args.judge, args.claude_judge, backbones)
        print(json.dumps([{k: row[k] for k in ("backbone", "judge", "comparison", "win", "tie", "loss", "pending",
                                               "score", "ci_low", "ci_high", "p", "control_patched",
                                               "control_fallback", "median_chars", "no_source_per_card")}
                          for row in summary["comparisons"]], ensure_ascii=False, indent=1))
        print(json.dumps({"generation": summary["generation"], "ballots": summary["ballots"]}))


if __name__ == "__main__":
    main()
