"""N+ control on dev72: the native arm with S3's instruction and no Hypogen candidates (arm Nx).

A1x (research/economic_eval_synthesis.py) beat N on most backbones, but its instruction asks for the
judge's criteria and its cards ran longer. Nx gets N's inputs, the same safety suffix and the same
instruction minus the parts that refer to candidates, gaps and basis_ids. A1x versus Nx then asks
whether the validated shortlist adds anything beyond the instruction. A1x still makes one call more
than Nx; Nx is the stronger control for the instruction and card length, not for compute.

    python -m research.economic_eval_control generate --dry-run
    python -m research.economic_eval_control generate --max-calls 400
    python -m research.economic_eval_control judge --judge sol
    python -m research.economic_eval_control report --judge cross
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
from research import economic_eval_cohort as cohort
from research import economic_eval_derived as dv
from research import economic_eval_synthesis as sx
from research_app.research import build_context

ARM, CONTROL = sx.ARM, "Nx"
PAIR = (ARM, CONTROL)
SYNTHESIS = sx.OUT
OUT = ev.OUTPUT / "dev72-control"
SEALED_CODE = ("research/economic_eval_control.py",) + sx.SEALED_CODE
_LINES = sx.PROMPT.splitlines(keepends=True)
PROMPT = ("你是研究主筆。下列 evidence 是截止日可見的原始證據。請用繁體中文寫出一項首選假說，填入欄位：\n"
          + _LINES[1].replace("；可合併多張候選", "") + "".join(_LINES[2:5])
          + "5. 只用 evidence 中的事實；推算要標明，不得新增數字或事件。沒有依據的欄位留空。\n")


def prompt(row: dict) -> str:
    context = build_context(ev.make_event(row))
    data = {key: context[key] for key in ("event_text", "as_of", "target", "horizon", "evidence", "claims",
                                          "supply_edges")}
    return PROMPT + ev.SUFFIX + json.dumps(data, ensure_ascii=False)


def control_one(out: ev.Store, row: dict, backbone: str) -> None:
    key = f"{row['id']}-{backbone}"
    if out.read(f"cards/{key}-{CONTROL}.json") or out.stop.is_set():
        return
    card, errors, attempt, start = None, [], 0, time.monotonic()
    for attempt in range(ev.ATTEMPTS):
        try:
            answer = out.call(f"{key}-{CONTROL}-{attempt}", ev.MODELS[backbone], prompt(row), ev.CARD_SCHEMA)
            if not answer["mechanism"].strip():
                raise ValueError("empty hypothesis")
            card = answer
            break
        except (ev.Unavailable, ev.BudgetExhausted):
            return
        except Exception as exc:
            errors.append(f"{type(exc).__name__}: {exc}"[:1000])
    out.write(f"cards/{key}-{CONTROL}.json", {"card": card, "errors": errors, "attempts": attempt + 1,
                                              "seconds": time.monotonic() - start})


def copy_arm(synthesis: ev.Store, out: ev.Store, row: dict, backbone: str) -> None:
    name = f"cards/{row['id']}-{backbone}-{ARM}.json"
    record = synthesis.read(name)
    if record and not out.read(name):
        out.write(name, record)


def seal(root: Path, out: Path, synthesis: Path, derived: Path, source: Path, events, event_source) -> dict:
    sx.seal(root, synthesis, derived, source, events, event_source)
    rng = random.Random("econgen-order-dev72-control")
    orders = {f"{e['id']}-{b}-{ARM}v{CONTROL}": rng.choice([list(PAIR), list(PAIR[::-1])])
              for e in events for b in ev.MODELS}
    spec = {"synthesis": str(synthesis),
            "synthesis_seal": cohort.sha256((synthesis / "synthesis-seal.json").read_bytes()),
            "prompt_sha256": cohort.sha256(PROMPT.encode()), "attempts": ev.ATTEMPTS,
            "orders_sha256": cohort.sha256(json.dumps(orders, sort_keys=True).encode()),
            "code": {path: cohort.sha256((root / path).read_bytes()) for path in SEALED_CODE}}
    path = out / "control-seal.json"
    if not path.exists():
        out.mkdir(parents=True, exist_ok=True)
        (out / "orders.json").write_text(json.dumps(orders, indent=1))
        path.write_text(json.dumps(spec | {"sealed_at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
                                   ensure_ascii=False, indent=1))
    sealed = json.loads(path.read_text())
    changed = [key for key in spec if spec[key] != sealed.get(key)]
    if changed or json.loads((out / "orders.json").read_text()) != orders:
        raise ValueError(f"Control seal mismatch in {changed or ['orders.json']}; start a new --out folder instead")
    return orders


def _chars(card: dict | None) -> int | None:
    return sum(len(value or "") for value in card.values()) if card else None


def report(store: ev.Store, events, orders, judge="sol", claude_judge="opus", backbones=None) -> dict:
    backbones = list(backbones or ev.MODELS)
    pairs, comparisons = [], []
    for backbone in backbones:
        voter = ev.judge_for(backbone, judge, claude_judge)
        rows = []
        for event in events:
            key = f"{event['id']}-{backbone}"
            finished = {arm: store.read(f"cards/{key}-{arm}.json") for arm in PAIR}
            cards = {arm: (record or {}).get("card") for arm, record in finished.items()}
            votes = [((store.read(f"calls/{ev.ballot_key(event['id'], backbone, PAIR, voter, flip)}.json")
                       or {}).get("result") or {}).get("vote") for flip in (0, 1)]
            order = orders[f"{key}-{ARM}v{CONTROL}"]
            mapped = ev.arm_votes(votes, order)
            rows.append({"id": event["id"], "issuer": event["target"], "backbone": backbone, "judge": voter,
                         "synthesized": (finished[ARM] or {}).get("synthesized"),
                         "outcome": ev.outcome(cards, votes, order, PAIR) if all(finished.values()) else None,
                         "order": "".join(order), "vote_1": mapped[0], "vote_2": mapped[1],
                         "chars_a1x": _chars(cards[ARM]), "chars_nx": _chars(cards[CONTROL])})
        pairs.extend(rows)
        done = [row for row in rows if row["outcome"] is not None]
        win, loss = (sum(row["outcome"] == arm for row in done) for arm in PAIR)
        scores = [{ARM: 1.0, CONTROL: 0.0}.get(row["outcome"], .5) for row in done]
        low, high = ev.bootstrap(scores, f"{backbone}-{ARM}v{CONTROL}") if scores else (float("nan"),) * 2
        median = lambda name: statistics.median([r[name] for r in rows if r[name]] or [float("nan")])
        comparisons.append({
            "backbone": backbone, "judge": voter, "comparison": f"{ARM} vs {CONTROL}", "events": len(rows),
            "pending": len(rows) - len(done), "win": win, "tie": len(done) - win - loss, "loss": loss,
            "score": sum(scores) / len(scores) if scores else float("nan"), "ci_low": low, "ci_high": high,
            "p": ev.sign_test(win, loss), "median_chars_a1x": median("chars_a1x"),
            "median_chars_nx": median("chars_nx")})
    for row, adjusted in zip(comparisons, ev.holm([row["p"] for row in comparisons])):
        row["holm_p"] = adjusted
    generation = [json.loads(p.read_text()) for p in store.root.glob(f"calls/*-{CONTROL}-[0-9].json")]
    ballots = [json.loads(p.read_text()) for p in store.root.glob("calls/*-vote[01].json")]
    priced = lambda records: round(sum(c for c in (ev.usd(r["receipt"], r["model"]) for r in records) if c == c), 2)
    summary = {"judge": judge, "comparisons": comparisons,
               "generation": {"calls": len(generation), "usd": priced(generation)},
               "ballots": {"count": len(ballots), "usd_priced": priced(ballots)}}
    folder = store.root / "report" / judge
    folder.mkdir(parents=True, exist_ok=True)
    ev._write_csv(folder / "pairs.csv", pairs)
    ev._write_csv(folder / "comparisons.csv", comparisons)
    (folder / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("phase", choices=("generate", "judge", "report"))
    parser.add_argument("--source", type=Path, default=dv.SOURCE)
    parser.add_argument("--derived", type=Path, default=dv.OUT)
    parser.add_argument("--synthesis", type=Path, default=SYNTHESIS)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--backbones", help=f"comma-separated subset of {','.join(ev.MODELS)}")
    parser.add_argument("--events", help="comma-separated event ids (smoke runs)")
    parser.add_argument("--judge", default="sol", help=f"one of {','.join(ev.JUDGES)}; report also accepts 'cross'")
    parser.add_argument("--claude-judge", default="opus")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--max-calls", type=int)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    root = Path.cwd()
    all_events, event_source = ev.load_events(root, "dev72")
    events = [e for e in all_events if e["id"] in ev.subset([e["id"] for e in all_events], args.events)]
    backbones = ev.subset(ev.MODELS, args.backbones)
    if args.judge not in ev.JUDGES and not (args.phase == "report" and args.judge == "cross"):
        raise SystemExit(f"--judge must be one of {sorted(ev.JUDGES)}")
    orders = seal(root, args.out, args.synthesis, args.derived, args.source, all_events, event_source)
    if args.phase == "generate":
        if args.dry_run:
            native = {b: statistics.mean([ev.usd(json.loads(p.read_text())["receipt"], ev.MODELS[b])
                                          for p in args.source.glob(f"calls/*-{b}-N-[01].json")]) for b in backbones}
            print(json.dumps({"jobs": len(events) * len(backbones),
                              "usd_estimate": round(1.3 * len(events) * sum(native.values()), 2)}))
            return
        synthesis, out = ev.Store(args.synthesis), ev.Store(args.out, max_calls=args.max_calls)
        for row in events:
            for backbone in backbones:
                copy_arm(synthesis, out, row, backbone)
        ev.dispatch(out, control_one, [(row, b) for row in events for b in backbones], args.workers,
                    "econgen-control")
        print(json.dumps({"new_calls": out.calls, "stopped": out.stop.is_set(),
                          "cards": len(list(args.out.glob(f"cards/*-{CONTROL}.json")))}))
    elif args.phase == "judge":
        store = ev.Store(args.out, max_calls=args.max_calls)
        if args.dry_run:
            count = 2 * len(events) * len(backbones)
            print(json.dumps({"ballots": count, "usd_estimate": round(count * dv.ballot_usd(args.source, args.judge), 2)}))
            return
        jobs = [(row, b, PAIR, args.judge, flip, orders) for row in events for b in backbones for flip in (0, 1)]
        ev.dispatch(store, ev.judge_one, jobs, args.workers, f"econgen-control-judge-{args.judge}")
        print(json.dumps({"calls": store.calls, "stopped": store.stop.is_set()}))
    else:
        summary = report(ev.Store(args.out), events, orders, args.judge, args.claude_judge, backbones)
        print(json.dumps([{k: row[k] for k in ("backbone", "judge", "win", "tie", "loss", "pending", "score",
                                               "median_chars_a1x", "median_chars_nx")}
                          for row in summary["comparisons"]], ensure_ascii=False, indent=1))
        print(json.dumps({"generation": summary["generation"], "ballots": summary["ballots"]}))


if __name__ == "__main__":
    main()
