"""S3 on dev72: one synthesis call that writes the top card from the validated A1sr shortlist.

The derived arms showed that complete cards still lose: judges preferred native cards that ask the
most material question and name the rival explanation their check would rule out, while Hypogen's
candidates each argue one narrow point. A1x adds one call per event on the same backbone. It gets the
native arm's inputs plus every validated A1sr candidate and the report's open gaps, and returns one
card in the native fields with the candidate ids it builds on. If both attempts fail (no card, or
no valid basis id), the A1sr card is kept, as the product would show it.

A1x makes one call more than N, so compute is no longer equal. The instruction asks for materiality,
a rival explanation and a discriminating check, which overlap with the judge's criteria. The judge
prompt is unchanged. A win here is a tuning result to confirm on the fresh holdout, with a native
control that gets the same instruction.

    python -m research.economic_eval_synthesis generate --dry-run
    python -m research.economic_eval_synthesis generate --max-calls 400
    python -m research.economic_eval_synthesis judge --judge sol
    python -m research.economic_eval_synthesis report --judge cross
"""
from __future__ import annotations

import argparse
import json
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

from research import economic_eval as ev
from research import economic_eval_cohort as cohort
from research import economic_eval_derived as dv
from research_app.research import build_context

ARM, BASE, SOURCE_ARM = "A1x", "A1sr", "A1"
DERIVED = dv.OUT
OUT = ev.OUTPUT / "dev72-synthesis"
SEALED_CODE = ("research/economic_eval_synthesis.py",) + dv.SEALED_CODE
PROMPT = ("你是研究主筆。下列 candidates 是同一事件經驗證的候選假說，gaps 是尚待查的缺口，evidence 是截止日可見的原始證據。"
          "請用繁體中文整合出一項首選假說，填入欄位：\n"
          "1. 選最可能改變對研究標的營運或現金流判斷的問題，不選只是最容易驗證的細節；可合併多張候選。\n"
          "2. mechanism：事件如何傳到營收、成本、現金或資本結構；能由證據推算的規模，寫出推算方式。\n"
          "3. 寫出最主要的替代解釋，並在 condition 或 public_check 指出哪項當日就能開始查的公開資料可以區分兩者。\n"
          "4. prediction 與 invalidation 須能在研究期間內核對，且彼此不能同時成立。\n"
          "5. 只用 candidates 與 evidence 中的事實；推算要標明，不得新增數字或事件。沒有依據的欄位留空。"
          "basis_ids 列出所依據的候選 id。\n")
SCHEMA = ev._object(**{field: {"type": "string"} for field in ev.FIELDS},
                    basis_ids={"type": "array", "items": {"type": "string"}})
CANDIDATE_KEYS = ("id", "source_field", "stance", "title") + ev.FIELDS + ("evidence_ids",)


def prompt(row: dict, shortlist: dict) -> str:
    context = build_context(ev.make_event(row))
    data = {key: context[key] for key in ("event_text", "as_of", "target", "horizon", "evidence", "claims",
                                          "supply_edges")}
    data["candidates"] = [{key: card[key] for key in CANDIDATE_KEYS if card.get(key)}
                          for card in shortlist["candidates"]]
    data["gaps"] = [gap["text"] for gap in shortlist.get("gaps", [])]
    return PROMPT + ev.SUFFIX + json.dumps(data, ensure_ascii=False)


def check(answer: dict, shortlist: dict) -> dict:
    """The synthesized card in the judged fields; refuses an empty mechanism or an unknown basis."""
    known = {card["id"] for card in shortlist["candidates"]}
    basis = answer.get("basis_ids") or []
    if not answer.get("mechanism", "").strip():
        raise ValueError("empty mechanism")
    if not basis or set(basis) - known:
        raise ValueError(f"basis_ids must name shortlist candidates: {basis}")
    return {field: answer[field] for field in ev.FIELDS}


def synthesize_one(derived: ev.Store, out: ev.Store, row: dict, backbone: str) -> None:
    key = f"{row['id']}-{backbone}"
    if out.read(f"cards/{key}-{ARM}.json") or out.stop.is_set():
        return
    base = derived.read(f"cards/{key}-{BASE}.json")
    shortlist = derived.read(f"shortlists/{key}-{BASE}.json")
    if base is None:
        return  # derived job missing: leave pending
    card, basis, errors, attempt, start = None, [], [], 0, time.monotonic()
    if base["card"] and shortlist:
        text = prompt(row, shortlist)
        for attempt in range(ev.ATTEMPTS):
            try:
                answer = out.call(f"{key}-{ARM}-{attempt}", ev.MODELS[backbone], text, SCHEMA)
                card, basis = check(answer, shortlist), answer["basis_ids"]
                break
            except (ev.Unavailable, ev.BudgetExhausted):
                return
            except Exception as exc:
                errors.append(f"{type(exc).__name__}: {exc}"[:1000])
    out.write(f"cards/{key}-{ARM}.json", {
        "card": card or base["card"], "synthesized": card is not None, "fallback": card is None and bool(base["card"]),
        "basis_ids": basis, "errors": errors, "attempts": attempt + 1 if base["card"] else 0,
        "seconds": time.monotonic() - start})


def orders_for(derived_orders: dict, events: list[dict]) -> dict:
    return {f"{e['id']}-{b}-{ARM}vN": [ARM if arm == BASE else arm for arm in derived_orders[f"{e['id']}-{b}-{BASE}vN"]]
            for e in events for b in ev.MODELS}


def seal(root: Path, out: Path, derived: Path, source: Path, events: list[dict], event_source: str) -> dict:
    orders = orders_for(dv.seal(root, derived, source, events, event_source), events)
    spec = {"derived": str(derived), "derived_seal": cohort.sha256((derived / "derived-seal.json").read_bytes()),
            "prompt_sha256": cohort.sha256(PROMPT.encode()), "schema": SCHEMA, "attempts": ev.ATTEMPTS,
            "orders_sha256": cohort.sha256(json.dumps(orders, sort_keys=True).encode()),
            "code": {path: cohort.sha256((root / path).read_bytes()) for path in SEALED_CODE}}
    path = out / "synthesis-seal.json"
    if not path.exists():
        out.mkdir(parents=True, exist_ok=True)
        (out / "orders.json").write_text(json.dumps(orders, indent=1))
        path.write_text(json.dumps(spec | {"sealed_at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
                                   ensure_ascii=False, indent=1))
    sealed = json.loads(path.read_text())
    changed = [key for key in spec if spec[key] != sealed.get(key)]
    if changed:
        raise ValueError(f"Synthesis seal mismatch in {changed}; start a new --out folder instead")
    return orders


def estimate(source: Path, derived: ev.Store, events, backbones) -> dict:
    """Jobs, and a cost guess from the native arm's recorded per-call cost on each backbone."""
    jobs = [(e, b) for e in events for b in backbones
            if ((derived.read(f"cards/{e['id']}-{b}-{BASE}.json") or {}).get("card"))]
    per_call = {}
    for backbone in backbones:
        costs = [ev.usd(json.loads(p.read_text())["receipt"], ev.MODELS[backbone])
                 for p in source.glob(f"calls/*-{backbone}-N-[01].json")]
        per_call[backbone] = statistics.mean(costs) if costs else float("nan")
    # The synthesis prompt carries the candidates as well, roughly twice the native input.
    usd = sum(2 * per_call[b] for _, b in jobs)
    return {"jobs": len(jobs), "usd_estimate": round(usd, 2), "native_usd_per_call": per_call}


def report(store: ev.Store, derived: ev.Store, events, orders, judge="sol", claude_judge="opus",
           backbones=None) -> dict:
    backbones = list(backbones or ev.MODELS)
    before = {}
    for name in {ev.judge_for(b, judge, claude_judge) for b in backbones} | {judge}:
        for row in (derived.read(f"report/{name}/summary.json") or {}).get("comparisons", []):
            before[(row["backbone"], row["judge"], row["comparison"])] = row["score"]
    pairs, comparisons = [], []
    pair = (ARM, ev.NATIVE)
    for backbone in backbones:
        voter = ev.judge_for(backbone, judge, claude_judge)
        rows = []
        for event in events:
            key = f"{event['id']}-{backbone}"
            finished = {arm: store.read(f"cards/{key}-{arm}.json") for arm in pair}
            cards = {arm: (record or {}).get("card") for arm, record in finished.items()}
            votes = [((store.read(f"calls/{ev.ballot_key(event['id'], backbone, pair, voter, flip)}.json")
                       or {}).get("result") or {}).get("vote") for flip in (0, 1)]
            order = orders[f"{key}-{ARM}vN"]
            mapped = ev.arm_votes(votes, order)
            rows.append({"id": event["id"], "issuer": event["target"], "backbone": backbone, "judge": voter,
                         "synthesized": (finished[ARM] or {}).get("synthesized"),
                         "outcome": ev.outcome(cards, votes, order, pair) if all(finished.values()) else None,
                         "order": "".join(order), "vote_1": mapped[0], "vote_2": mapped[1]})
        pairs.extend(rows)
        done = [row for row in rows if row["outcome"] is not None]
        win, loss = (sum(row["outcome"] == arm for row in done) for arm in pair)
        scores = [{ARM: 1.0, ev.NATIVE: 0.0}.get(row["outcome"], .5) for row in done]
        low, high = ev.bootstrap(scores, f"{backbone}-{ARM}vN") if scores else (float("nan"),) * 2
        synthesized = [row for row in done if row["synthesized"]]
        comparisons.append({
            "backbone": backbone, "judge": voter, "comparison": f"{ARM} vs N", "events": len(rows),
            "pending": len(rows) - len(done), "win": win, "tie": len(done) - win - loss, "loss": loss,
            "score": sum(scores) / len(scores) if scores else float("nan"), "ci_low": low, "ci_high": high,
            "p": ev.sign_test(win, loss), "synthesized": len(synthesized),
            "score_synthesized_only": (sum({ARM: 1.0, ev.NATIVE: 0.0}.get(r["outcome"], .5) for r in synthesized)
                                       / len(synthesized)) if synthesized else float("nan"),
            "a1sr_score": before.get((backbone, voter, f"{BASE} vs N"), float("nan"))})
    for row, adjusted in zip(comparisons, ev.holm([row["p"] for row in comparisons])):
        row["holm_p"] = adjusted
    generation = [json.loads(p.read_text()) for p in store.root.glob(f"calls/*-{ARM}-[0-9].json")]
    ballots = [json.loads(p.read_text()) for p in store.root.glob("calls/*-vote[01].json")]
    priced = lambda records: round(sum(c for c in (ev.usd(r["receipt"], r["model"]) for r in records) if c == c), 2)
    summary = {"judge": judge, "comparisons": comparisons,
               "generation": {"calls": len(generation), "usd": priced(generation),
                              "by_backbone": {b: sum(r["model"] == ev.MODELS[b] for r in generation) for b in backbones}},
               "ballots": {"reused": sum(bool(r["receipt"].get("reused_from")) for r in ballots),
                           "new": sum(not r["receipt"].get("reused_from") for r in ballots),
                           "usd_priced": priced([r for r in ballots if not r["receipt"].get("reused_from")])}}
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
    parser.add_argument("--derived", type=Path, default=DERIVED)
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
    orders = seal(root, args.out, args.derived, args.source, all_events, event_source)
    derived = ev.Store(args.derived)
    if args.phase == "generate":
        if args.dry_run:
            print(json.dumps(estimate(args.source, derived, events, backbones), indent=1))
            return
        out = ev.Store(args.out, max_calls=args.max_calls)
        for row in events:
            for backbone in backbones:
                dv.copy_native(derived, out, row, backbone)
        ev.dispatch(out, lambda store, row, backbone: synthesize_one(derived, store, row, backbone),
                    [(row, b) for row in events for b in backbones], args.workers, "econgen-synthesis")
        print(json.dumps({"new_calls": out.calls, "stopped": out.stop.is_set(),
                          "cards": len(list(args.out.glob(f"cards/*-{ARM}.json")))}))
    elif args.phase == "judge":
        reuse = dv.Reuse([args.derived, args.out])
        store = ev.Store(args.out, transport=reuse, max_calls=args.max_calls)
        if args.dry_run:
            counts = dv.ballots(store, reuse, events, backbones, [ARM], args.judge, orders)
            print(json.dumps({**counts, "usd_estimate": round(counts["new"] * dv.ballot_usd(args.source, args.judge), 2)}))
            return
        jobs = [(row, b, (ARM, ev.NATIVE), args.judge, flip, orders) for row in events for b in backbones
                for flip in (0, 1)]
        ev.dispatch(store, ev.judge_one, jobs, args.workers, f"econgen-synthesis-judge-{args.judge}")
        print(json.dumps({"calls": store.calls, "stopped": store.stop.is_set()}))
    else:
        summary = report(ev.Store(args.out), derived, events, orders, args.judge, args.claude_judge, backbones)
        print(json.dumps([{k: row[k] for k in ("backbone", "judge", "win", "tie", "loss", "pending", "score",
                                               "score_synthesized_only", "a1sr_score")}
                          for row in summary["comparisons"]], ensure_ascii=False, indent=1))
        print(json.dumps({"generation": summary["generation"], "ballots": summary["ballots"]}))


if __name__ == "__main__":
    main()
