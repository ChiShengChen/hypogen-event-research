"""Nr4: Nr's prompt, plus the flagged-number step and a rule that every threshold be checkable.

Nr3 (research/economic_eval_revise_v3.py) cleared the draft's untraceable numbers and then lost ground
with the judge: its rule that each threshold be attributable to the event moved the predictions to
measures public filings do not report. Nr4 goes back to Nr's prompt and changes two things only.

1. Nr3's flagged-number step, unchanged: the audit rule runs on the draft, the numbers it cannot trace
   go into the prompt, and a card that still carries one is sent back once with the reason.
2. One added rule, the opposite of Nr3's: every measure in the prediction and the invalidation must be
   obtainable from documents that companies of this kind file or publish. Where only non-public data
   would settle the question, the card uses the closest public measure and names its other drivers.

The prompt is built from Nr's text by insertion, so the rest stays word for word. The schema is Nr's.
Both changes were written from results on dev72 and the cohort's development events, so a run on them
checks for regression; it is not a test.

    python -m research.economic_eval_revise_v4 generate --study dev72 --backbones Terra --dry-run
    python -m research.economic_eval_revise_v4 generate --study dev72 --backbones Terra
    python -m research.economic_eval_revise_v4 judge --study dev72 --backbones Terra --pair Nr4vNr
    python -m research.economic_eval_revise_v4 report --study dev72 --backbones Terra --pair Nr4vNr
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from research import economic_eval as ev
from research import economic_eval_audit as au
from research import economic_eval_cohort as cohort
from research import economic_eval_revise as rv
from research import economic_eval_revise_v3 as r3
from research_app.research import build_context

ARM, DRAFT, PRIOR, GENERIC = "Nr4", rv.DRAFT, rv.ARM, "Ng"
PAIRS = {"Nr4vN": (ARM, DRAFT), "Nr4vNr": (ARM, PRIOR), "Nr4vNg": (ARM, GENERIC)}
SEAL = "revise-v4-seal.json"
SEALED_CODE = ("research/economic_eval_revise_v4.py", "research/economic_eval_revise_v3.py") + rv.SEALED_CODE
CODES, SCHEMA = rv.CODES, rv.SCHEMA
# Each addition follows a sentence of Nr's prompt; the last one is a new final rule.
ADDITIONS = (
    ("先審稿，再只修補有缺陷的地方，用繁體中文交回定稿。",
     "refused 若存在，是你上一份定稿被退回的原因，這次必須修正。"),
    ("- unsupported_number：出現 evidence 沒有、也無法由 evidence 推算的數字或事實。",
     "flagged_numbers 是程式在 draft 中對不到 evidence 來源的數字，每一項都屬於這類，必須列入。"),
    ("6. 不得新增 evidence 沒有的數字或事件；推算要寫出算式。",
     "flagged_numbers 的每個數字擇一處理：換成 evidence 的數字；用 evidence 的數字寫出算式，"
     "例如「5,000 萬美元 × 8% ＝ 400 萬美元」；或刪除。假設性的例子改用 evidence 中的實際金額。"
     "這些數字所在的欄位視為有缺陷，可以改寫。"),
)
CHECKABLE = (
    "8. prediction 與 invalidation 用到的每個指標，都必須能從這類公司實際會申報或公布的文件取得"
    "（定期報告、8-K、公開說明書、主管機關紀錄、新聞稿）。不可要求通常不公開的資料，"
    "例如單筆資金的實際去向、同一批客戶、門市、人員或投資人的前後變化、管理層的時間分配。"
    "需要這類資料才能判定時，改用公開文件中最接近的指標，並在 condition 說明它還會受哪些因素影響。\n")


def _build(text: str) -> str:
    for anchor, addition in ADDITIONS:
        if text.count(anchor) != 1:
            raise ValueError(f"Nr's prompt no longer carries the sentence: {anchor}")
        text = text.replace(anchor, anchor + addition)
    return text + CHECKABLE


PROMPT = _build(rv.PROMPT)


def prompt(row: dict, draft: dict, flagged: list[dict], refused: str | None = None) -> str:
    context = build_context(ev.make_event(row))
    data = {key: context[key] for key in ("event_text", "as_of", "target", "horizon", "evidence", "claims",
                                          "supply_edges")}
    data["draft"] = {field: draft.get(field) or "" for field in ev.FIELDS}
    data["flagged_numbers"] = flagged
    if refused:
        data["refused"] = refused
    return PROMPT + ev.SUFFIX + json.dumps(data, ensure_ascii=False)


def check(answer: dict, draft: dict, row: dict, seen) -> tuple[dict, list[dict], list[str]]:
    """Nr's check, which also reports the untraceable numbers the card still carries."""
    card, issues = rv.check(answer, draft, row, seen)
    return card, issues, [number["number"] for number in r3.untraceable(card, row, seen)]


def revise_one(out: ev.Store, row: dict, backbone: str) -> None:
    key = f"{row['id']}-{backbone}"
    if out.read(f"cards/{key}-{ARM}.json") or out.stop.is_set():
        return
    draft = (out.read(f"cards/{key}-{DRAFT}.json") or {}).get("card")
    if not draft:
        return  # native card missing: leave pending
    seen = au.visible(row)
    flagged = r3.untraceable(draft, row, seen)
    accepted, errors, refused, attempt, start = None, [], None, 0, time.monotonic()
    for attempt in range(ev.ATTEMPTS):
        try:
            answer = out.call(f"{key}-{ARM}-{attempt}", ev.MODELS[backbone], prompt(row, draft, flagged, refused),
                              SCHEMA)
            accepted = check(answer, draft, row, seen)
            if not accepted[2]:
                break
            refused = f"定稿仍有對不到 evidence 來源的數字：{accepted[2]}。請換成 evidence 的數字、寫出算式或刪除。"
            errors.append(f"Leftover: {accepted[2]}")
        except (ev.Unavailable, ev.BudgetExhausted):
            return
        except Exception as exc:
            refused = f"{exc}"[:500]
            errors.append(f"{type(exc).__name__}: {exc}"[:1000])
    card, issues, left = accepted or (None, [], [number["number"] for number in flagged])
    out.write(f"cards/{key}-{ARM}.json", {
        "card": card or draft, "patched": card is not None and not rv.same(card, draft), "fallback": card is None,
        "issues": issues, "flagged": [number["number"] for number in flagged], "unsourced_left": left,
        "errors": errors, "attempts": attempt + 1, "seconds": time.monotonic() - start})


def make_orders(study: str, events: list[dict]) -> dict:
    rng = random.Random(f"econgen-order-{study}-revise-v4")
    return {f"{e['id']}-{b}-{name}": rng.choice([list(pair), list(pair[::-1])])
            for e in events for b in ev.MODELS for name, pair in PAIRS.items()}


def seal(root: Path, out: Path, source: Path, study: str, events: list[dict]) -> dict:
    orders = make_orders(study, events)
    spec = {"study": study, "source_seal": cohort.sha256((source / r3.SOURCE_SEAL).read_bytes()),
            "prompt_sha256": cohort.sha256(PROMPT.encode()), "schema": SCHEMA, "attempts": ev.ATTEMPTS,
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
        raise ValueError(f"Revise-v4 seal mismatch in {changed}; start a new --out folder instead")
    return orders


def report(store: ev.Store, events, orders, pair_name="Nr4vN", judge="sol", claude_judge="opus",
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
            record = finished[ARM] or {}
            rows.append({"id": event["id"], "issuer": event["target"], "group": event.get("group"),
                         "backbone": backbone, "judge": voter, "comparison": f"{first} vs {second}",
                         "patched": record.get("patched"), "fallback": record.get("fallback"),
                         "attempts": record.get("attempts"), "identical": unchanged,
                         "issues": ",".join(issue["code"] for issue in record.get("issues") or []),
                         "flagged": len(record.get("flagged") or []),
                         "unsourced_left": len(record.get("unsourced_left") or []),
                         "outcome": result, "order": "".join(order), "vote_1": mapped[0], "vote_2": mapped[1],
                         f"chars_{first}": r3._chars(cards[first]), f"chars_{second}": r3._chars(cards[second])})
        pairs.extend(rows)
        done = [row for row in rows if row["outcome"] is not None]
        win, loss = (sum(row["outcome"] == arm for row in done) for arm in pair)
        scores = [{first: 1.0, second: 0.0}.get(row["outcome"], .5) for row in done]
        low, high = ev.bootstrap(scores, f"{backbone}-{pair_name}") if scores else (float("nan"),) * 2
        comparisons.append({
            "backbone": backbone, "judge": voter, "comparison": f"{first} vs {second}", "events": len(rows),
            "pending": len(rows) - len(done), "win": win, "tie": len(done) - win - loss, "loss": loss,
            "score": sum(scores) / len(scores) if scores else float("nan"), "ci_low": low, "ci_high": high,
            "p": ev.sign_test(win, loss), "patched": sum(bool(row["patched"]) for row in rows),
            "identical": sum(row["identical"] for row in rows), "fallback": sum(bool(row["fallback"]) for row in rows),
            "retried": sum((row["attempts"] or 0) > 1 for row in rows),
            "issues": dict(Counter(code for row in rows for code in row["issues"].split(",") if code)),
            "flagged": sum(row["flagged"] for row in rows), "unsourced_left": sum(row["unsourced_left"] for row in rows),
            "no_source_per_card": {arm: rv._no_source(store, events, backbone, arm) for arm in pair},
            "median_chars": {arm: statistics.median([row[f"chars_{arm}"] for row in rows if row[f"chars_{arm}"]]
                                                    or [float("nan")]) for arm in pair}})
    generation = [json.loads(p.read_text()) for p in store.root.glob(f"calls/*-{ARM}-[0-9].json")]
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
    parser.add_argument("--source", type=Path,
                        help="the study's Ng run, which holds the N, Nr and Ng cards; default <output>/<study>-revise-control")
    parser.add_argument("--out", type=Path, help="default <output>/<study>-revise-v4")
    parser.add_argument("--pair", choices=tuple(PAIRS), default="Nr4vN")
    parser.add_argument("--backbones", help=f"comma-separated subset of {','.join(ev.MODELS)}")
    parser.add_argument("--events", help="comma-separated event ids")
    parser.add_argument("--judge", default="sol", help=f"one of {','.join(ev.JUDGES)}; report also accepts 'cross'")
    parser.add_argument("--claude-judge", default="opus")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-calls", type=int)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    root = Path.cwd()
    source = args.source or args.output / f"{args.study}-revise-control"
    out = args.out or args.output / f"{args.study}-revise-v4"
    all_events, _ = ev.load_events(root, args.study)
    events = [e for e in all_events if e["id"] in ev.subset([e["id"] for e in all_events], args.events)]
    backbones = ev.subset(ev.MODELS, args.backbones)
    if args.judge not in ev.JUDGES and not (args.phase == "report" and args.judge == "cross"):
        raise SystemExit(f"--judge must be one of {sorted(ev.JUDGES)}")
    jobs = [(row, b) for row in events for b in backbones]
    if args.phase == "generate" and args.dry_run:
        held = ev.Store(source)
        drafts = [((held.read(f"cards/{row['id']}-{b}-{DRAFT}.json") or {}).get("card"), row) for row, b in jobs]
        flagged = [len(r3.untraceable(card, row, au.visible(row))) for card, row in drafts if card]
        print(json.dumps({"jobs": len(flagged), "drafts_with_flagged_numbers": sum(bool(n) for n in flagged),
                          "flagged_numbers": sum(flagged)}))
        return
    orders = seal(root, out, source, args.study, all_events)
    store = ev.Store(out, max_calls=args.max_calls)
    if args.phase == "generate":
        held = ev.Store(source)
        for row, backbone in jobs:
            for arm in (DRAFT, PRIOR, GENERIC):
                rv.copy_card(held, store, row, backbone, arm)
        ev.dispatch(store, revise_one, jobs, args.workers, f"econgen-revise-v4-{args.study}")
        cards = [store.read(f"cards/{row['id']}-{b}-{ARM}.json") for row, b in jobs]
        print(json.dumps({"new_calls": store.calls, "stopped": store.stop.is_set(),
                          "cards": sum(bool(c) for c in cards),
                          "patched": sum(bool(c and c["patched"]) for c in cards),
                          "fallback": sum(bool(c and c["fallback"]) for c in cards),
                          "retried": sum(bool(c and c["attempts"] > 1) for c in cards),
                          "flagged": sum(len(c["flagged"]) for c in cards if c),
                          "unsourced_left": sum(len(c["unsourced_left"]) for c in cards if c)}))
    elif args.phase == "judge":
        ballots = rv.ballot_jobs(store, events, backbones, PAIRS[args.pair], args.judge, orders)
        if args.dry_run:
            print(json.dumps({"ballots": len(ballots),
                              "usd_estimate": round(len(ballots) * ev.PRIOR_USD["ballot"].get(args.judge, .05), 2)}))
            return
        ev.dispatch(store, ev.judge_one, ballots, args.workers, f"econgen-revise-v4-judge-{args.pair}-{args.judge}")
        print(json.dumps({"calls": store.calls, "stopped": store.stop.is_set()}))
    else:
        summary = report(store, events, orders, args.pair, args.judge, args.claude_judge, backbones)
        print(json.dumps(summary["comparisons"], ensure_ascii=False, indent=1))
        print(json.dumps({"generation": summary["generation"], "ballots": summary["ballots"]}))


if __name__ == "__main__":
    main()
