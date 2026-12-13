"""Nr: the native card, reviewed against a fixed defect list and patched by the same backbone.

On the holdout, Hypogen's top card stayed behind the native answer N on Terra, and the research-lead
instruction Nx reached only 0.56 against it. The Terra ballots show one pattern for both arms. N wins
when its mechanism names a concrete operating step and its prediction has a threshold that the rival
explanation would not meet; it loses when it names no rival and its check waits for future filings. Nx
adds the rival and the same-day check, and often loses the concrete step.

Nr keeps N's card as the draft and adds one call on the same backbone: list the draft's defects from a
fixed list, then patch only those fields. A patch is refused, and the draft kept, when it blanks a
field the draft had filled or adds a number that has no source in the evidence. With no defect listed,
the draft is returned unchanged and the pair counts as a tie without ballots.

Nr makes one call more than N. The defect list was written after reading the holdout's Terra ballots,
so the holdout is a tuning set for this arm. dev72 and the cohort's development events are its first
test. Neither is a confirmation, and the judge prompt is unchanged.

    python -m research.economic_eval_revise generate --study holdout --backbones Terra --dry-run
    python -m research.economic_eval_revise generate --study holdout --backbones Terra
    python -m research.economic_eval_revise judge --study holdout --backbones Terra --judge sol
    python -m research.economic_eval_revise report --study holdout --backbones Terra --judge sol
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
from research_app.research import build_context

ARM, DRAFT, CONTROL = "Nr", ev.NATIVE, "Nx"
PAIRS = {"NrvN": (ARM, DRAFT), "NrvNx": (ARM, CONTROL)}
STUDIES = ev.STUDIES
SEAL = "revise-seal.json"
SEALED_CODE = ("research/economic_eval_revise.py", "research/economic_eval.py", "research/economic_eval_audit.py")
# Where each study's recorded Nx cards live, relative to the output root.
CONTROL_FOLDERS = {"dev72": "dev72-control", "dev": "dev-confirm", "holdout": "holdout-confirm"}
CODES = ("vague_mechanism", "unsupported_leap", "no_rival", "trivial_prediction", "self_report_only",
         "wrong_metric", "period_mismatch", "check_not_today", "unsupported_number")
PROMPT = (
    "你是研究審稿人。draft 是研究員就此事件寫的首選假說，evidence 是截止日可見的原始證據。"
    "先審稿，再只修補有缺陷的地方，用繁體中文交回定稿。\n"
    "一、審稿。在 issues 列出 draft 確實存在的缺陷，每項給 code 與一句說明；沒有缺陷就留空陣列。\n"
    "- vague_mechanism：沒有寫出事件經由哪個具體營運環節（客戶、產品、專案、合約條款或資金用途）"
    "傳到營收、成本、現金或資本結構，或只是複述公告條款。\n"
    "- unsupported_leap：機制的關鍵一步在 evidence 中沒有任何依據。\n"
    "- no_rival：沒有寫出最主要的替代解釋，或沒有說明哪項觀察能區分兩者。\n"
    "- trivial_prediction：prediction 在替代解釋下同樣會成立、靠例行申報幾乎必然成立、"
    "列出多項而任一項即算成立，或門檻沒有定義（例如「重大」「可辨識」）。\n"
    "- self_report_only：必須等公司自己承認因果，才能判定 prediction 或 invalidation。\n"
    "- wrong_metric：指標不適合這類公司或事件，例如對投資公司用營運現金流衡量配息能力。\n"
    "- period_mismatch：要核對的資料不會在研究期間內公布，或期間對不上。\n"
    "- check_not_today：public_check 沒有今天就能做、而且結果可能改變判斷的步驟；"
    "只列未來文件，或今天能查的資料與核心主張無關。\n"
    "- unsupported_number：出現 evidence 沒有、也無法由 evidence 推算的數字或事實。\n"
    "二、修補。\n"
    "1. 沒有被列為缺陷的欄位照抄 draft 原文。不要為求保險把具體說法改成籠統說法，"
    "也不要刪掉 draft 已有的具體營運環節、門檻、日期或算式。\n"
    "2. no_rival：在 condition 補上主要替代解釋，以及哪項公開觀察能區分兩者。\n"
    "3. trivial_prediction、self_report_only：把 prediction 改成首選假說成立時在研究期間內會出現、"
    "替代解釋下不會出現的結果；invalidation 寫相反而且同樣可以核對的結果。"
    "門檻只能用與主張有直接經濟關係的數字、日期或基準，不可借用無關的數字。"
    "evidence 沒有合用的門檻時，保留 draft 的具體預測，改為指明要比較的指標、基準期間和方向。"
    "不可把預測改得比證據所能支持的更激進，也不可改成「目前無法設定預測」。\n"
    "4. check_not_today：public_check 第一步寫今天就能查的既有公開文件"
    "（例如最近一期 10-Q 或 10-K、公告附件、主管機關公開紀錄），指明要取的數字或條款，"
    "以及查到什麼會改變判斷；不可只是重讀 evidence 已提供的內容。研究期間的後續追蹤列在其後。\n"
    "5. vague_mechanism、unsupported_leap、wrong_metric、period_mismatch：改成有 evidence 依據、"
    "對這類公司最直接的營運環節、指標與期間；沒有依據的推論標明待查。\n"
    "6. 不得新增 evidence 沒有的數字或事件；推算要寫出算式。\n"
    "7. 定稿各欄位要互相一致：改了 mechanism，condition、prediction、invalidation 與 financial_effect "
    "就要對應同一個機制。\n")
ISSUE = ev._object(code={"type": "string", "enum": list(CODES)}, note={"type": "string"})
# The defect list comes first, so the model reviews before it writes the card.
SCHEMA = ev._object(issues={"type": "array", "items": ISSUE}, **{field: {"type": "string"} for field in ev.FIELDS})


def prompt(row: dict, draft: dict) -> str:
    context = build_context(ev.make_event(row))
    data = {key: context[key] for key in ("event_text", "as_of", "target", "horizon", "evidence", "claims",
                                          "supply_edges")}
    data["draft"] = {field: draft.get(field) or "" for field in ev.FIELDS}
    return PROMPT + ev.SUFFIX + json.dumps(data, ensure_ascii=False)


def same(card: dict, draft: dict) -> bool:
    return all((card.get(field) or "").strip() == (draft.get(field) or "").strip() for field in ev.FIELDS)


def _number_key(number: dict) -> tuple:
    return number["kind"], float(f"{number['value']:.6g}")


def unsourced_additions(card: dict, draft: dict, row: dict, seen) -> list[str]:
    """Numbers the patch adds that the audit rule cannot trace to the evidence."""
    known = {_number_key(number) for number in au.audit_card(draft, row, seen)[0]}
    return [number["number"] for number in au.audit_card(card, row, seen)[0]
            if number["class"] == au.NO_SOURCE and _number_key(number) not in known]


def check(answer: dict, draft: dict, row: dict, seen) -> tuple[dict, list[dict]]:
    """The patched card and its listed defects; refuses a patch that blanks a field or adds an unsourced number."""
    issues = [issue for issue in answer.get("issues") or [] if issue.get("code") in CODES]
    if not issues:
        return dict(draft), []
    card = {field: (answer.get(field) or "").strip() for field in ev.FIELDS}
    blanked = [field for field in ev.FIELDS if (draft.get(field) or "").strip() and not card[field]]
    if blanked:
        raise ValueError(f"patch blanks {blanked}")
    added = unsourced_additions(card, draft, row, seen)
    if added:
        raise ValueError(f"patch adds numbers with no source: {added}")
    return card, issues


def revise_one(source: ev.Store, out: ev.Store, row: dict, backbone: str) -> None:
    key = f"{row['id']}-{backbone}"
    if out.read(f"cards/{key}-{ARM}.json") or out.stop.is_set():
        return
    base = source.read(f"cards/{key}-{DRAFT}.json")
    if base is None:
        return  # native job missing: leave pending
    draft = base.get("card")
    card, issues, errors, attempt, start = None, [], [], 0, time.monotonic()
    if draft:
        seen, text = au.visible(row), prompt(row, draft)
        for attempt in range(ev.ATTEMPTS):
            try:
                answer = out.call(f"{key}-{ARM}-{attempt}", ev.MODELS[backbone], text, SCHEMA)
                card, issues = check(answer, draft, row, seen)
                break
            except (ev.Unavailable, ev.BudgetExhausted):
                return
            except Exception as exc:
                card = None
                errors.append(f"{type(exc).__name__}: {exc}"[:1000])
    out.write(f"cards/{key}-{ARM}.json", {
        "card": card or draft, "patched": card is not None and not same(card, draft),
        "fallback": card is None and bool(draft), "issues": issues, "errors": errors,
        "attempts": attempt + 1 if draft else 0, "seconds": time.monotonic() - start})


def copy_card(source: ev.Store, out: ev.Store, row: dict, backbone: str, arm: str) -> None:
    name = f"cards/{row['id']}-{backbone}-{arm}.json"
    record = source.read(name)
    if record and not out.read(name):
        out.write(name, record)


def make_orders(study: str, events: list[dict]) -> dict:
    """One fixed presentation order per pair, the same for every prompt version of this arm."""
    rng = random.Random(f"econgen-order-{study}-revise")
    return {f"{e['id']}-{b}-{name}": rng.choice([list(pair), list(pair[::-1])])
            for e in events for b in ev.MODELS for name, pair in PAIRS.items()}


def seal(root: Path, out: Path, source: Path, study: str, events: list[dict], event_source: str) -> dict:
    orders = make_orders(study, events)
    spec = {"study": study, "event_source": event_source,
            "source_seal": cohort.sha256((source / "run-seal.json").read_bytes()),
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
        raise ValueError(f"Revise seal mismatch in {changed}; start a new --out folder instead")
    return orders


def identical(store: ev.Store, key: str, pair: tuple[str, str]) -> bool:
    cards = [(store.read(f"cards/{key}-{arm}.json") or {}).get("card") for arm in pair]
    return all(cards) and same(*cards)


def ballot_jobs(store: ev.Store, events, backbones, pair: tuple[str, str], judge: str, orders: dict) -> list:
    """Ballots still to cast: both cards delivered, not identical, not yet recorded."""
    jobs = []
    for row in events:
        for backbone in backbones:
            key = f"{row['id']}-{backbone}"
            cards = [(store.read(f"cards/{key}-{arm}.json") or {}).get("card") for arm in pair]
            if not all(cards) or same(*cards):
                continue
            jobs += [(row, backbone, pair, judge, flip, orders) for flip in (0, 1)
                     if not store.read(f"calls/{ev.ballot_key(row['id'], backbone, pair, judge, flip)}.json")]
    return jobs


def ballot_usd(record: dict, judge: str) -> float:
    cost = record["receipt"].get("cost_usd")
    return cost if cost is not None else ev.PRIOR_USD["ballot"].get(judge, float("nan"))


def _no_source(store: ev.Store, events, backbone: str, arm: str) -> float:
    """Mean count per card of numbers the audit rule cannot trace to the evidence."""
    counts = []
    for row in events:
        card = (store.read(f"cards/{row['id']}-{backbone}-{arm}.json") or {}).get("card")
        if card:
            numbers = au.audit_card(card, row, au.visible(row))[0]
            counts.append(sum(number["class"] == au.NO_SOURCE for number in numbers))
    return statistics.mean(counts) if counts else float("nan")


def report(store: ev.Store, events, orders, pair_name="NrvN", judge="sol", claude_judge="opus",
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
            unchanged = all(cards.values()) and same(cards[first], cards[second])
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
                         "identical": unchanged, "issues": ",".join(i["code"] for i in record.get("issues") or []),
                         "outcome": result, "order": "".join(order), "vote_1": mapped[0], "vote_2": mapped[1]})
        pairs.extend(rows)
        done = [row for row in rows if row["outcome"] is not None]
        win, loss = (sum(row["outcome"] == arm for row in done) for arm in pair)
        scores = [{first: 1.0, second: 0.0}.get(row["outcome"], .5) for row in done]
        low, high = ev.bootstrap(scores, f"{backbone}-{pair_name}") if scores else (float("nan"),) * 2
        groups = {}
        for row in done:
            tally = groups.setdefault(row["group"], {"win": 0, "tie": 0, "loss": 0})
            tally["win" if row["outcome"] == first else "loss" if row["outcome"] == second else "tie"] += 1
        comparisons.append({
            "backbone": backbone, "judge": voter, "comparison": f"{first} vs {second}", "events": len(rows),
            "pending": len(rows) - len(done), "win": win, "tie": len(done) - win - loss, "loss": loss,
            "score": sum(scores) / len(scores) if scores else float("nan"), "ci_low": low, "ci_high": high,
            "p": ev.sign_test(win, loss), "patched": sum(bool(row["patched"]) for row in rows),
            "identical": sum(row["identical"] for row in rows), "fallback": sum(bool(row["fallback"]) for row in rows),
            "issues": dict(Counter(code for row in rows for code in row["issues"].split(",") if code)),
            "groups": groups, "no_source_per_card": {arm: _no_source(store, events, backbone, arm) for arm in pair},
            "median_chars": {arm: statistics.median(
                [sum(len(value or "") for value in card.values()) for card in
                 ((store.read(f"cards/{e['id']}-{backbone}-{arm}.json") or {}).get("card") for e in events) if card]
                or [float("nan")]) for arm in pair}})
    generation = [json.loads(p.read_text()) for p in store.root.glob(f"calls/*-{ARM}-[0-9].json")]
    ballots = {}
    for name in ev.JUDGES:
        records = [json.loads(p.read_text()) for p in store.root.glob(f"calls/*-{pair_name}-{name}-vote[01].json")]
        if records:
            ballots[name] = {"count": len(records), "usd": round(sum(ballot_usd(r, name) for r in records), 2)}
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
    parser.add_argument("--study", choices=STUDIES, required=True)
    parser.add_argument("--output", type=Path, default=ev.OUTPUT, help="folder that holds every study's records")
    parser.add_argument("--source", type=Path, help="the study's recorded native run; default <output>/<study>")
    parser.add_argument("--control", type=Path, help="folder with the study's Nx cards, for --pair NrvNx")
    parser.add_argument("--out", type=Path, help="default <output>/<study>-revise")
    parser.add_argument("--pair", choices=tuple(PAIRS), default="NrvN")
    parser.add_argument("--backbones", help=f"comma-separated subset of {','.join(ev.MODELS)}")
    parser.add_argument("--events", help="comma-separated event ids")
    parser.add_argument("--judge", default="sol", help=f"one of {','.join(ev.JUDGES)}; report also accepts 'cross'")
    parser.add_argument("--claude-judge", default="opus")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-calls", type=int)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    root = Path.cwd()
    source = args.source or args.output / args.study
    out = args.out or args.output / f"{args.study}-revise"
    all_events, event_source = ev.load_events(root, args.study)
    events = [e for e in all_events if e["id"] in ev.subset([e["id"] for e in all_events], args.events)]
    backbones = ev.subset(ev.MODELS, args.backbones)
    if args.judge not in ev.JUDGES and not (args.phase == "report" and args.judge == "cross"):
        raise SystemExit(f"--judge must be one of {sorted(ev.JUDGES)}")
    orders = seal(root, out, source, args.study, all_events, event_source)
    native = ev.Store(source)
    if args.phase == "generate":
        jobs = [(row, b) for row in events for b in backbones
                if (native.read(f"cards/{row['id']}-{b}-{DRAFT}.json") or {}).get("card")]
        if args.dry_run:
            costs = {b: statistics.mean([ev.usd(json.loads(p.read_text())["receipt"], ev.MODELS[b])
                                         for p in source.glob(f"calls/*-{b}-{DRAFT}-[01].json")] or [float("nan")])
                     for b in backbones}
            # The review prompt carries the draft and returns the defect list with the card: about 2.5 native calls.
            print(json.dumps({"jobs": len(jobs), "usd_estimate": round(sum(2.5 * costs[b] for _, b in jobs), 2),
                              "native_usd_per_call": costs}, indent=1))
            return
        store = ev.Store(out, max_calls=args.max_calls)
        control = ev.Store(args.control or args.output / CONTROL_FOLDERS[args.study])
        for row in events:
            for backbone in backbones:
                copy_card(native, store, row, backbone, DRAFT)
                copy_card(control, store, row, backbone, CONTROL)
        ev.dispatch(store, lambda s, row, backbone: revise_one(native, s, row, backbone), jobs, args.workers,
                    f"econgen-revise-{args.study}")
        cards = [store.read(f"cards/{row['id']}-{b}-{ARM}.json") for row, b in jobs]
        print(json.dumps({"new_calls": store.calls, "stopped": store.stop.is_set(),
                          "cards": sum(bool(c) for c in cards),
                          "patched": sum(bool(c and c["patched"]) for c in cards),
                          "fallback": sum(bool(c and c["fallback"]) for c in cards)}))
    elif args.phase == "judge":
        store = ev.Store(out, max_calls=args.max_calls)
        jobs = ballot_jobs(store, events, backbones, PAIRS[args.pair], args.judge, orders)
        if args.dry_run:
            print(json.dumps({"ballots": len(jobs),
                              "usd_estimate": round(len(jobs) * ev.PRIOR_USD["ballot"].get(args.judge, .05), 2)}))
            return
        ev.dispatch(store, ev.judge_one, jobs, args.workers, f"econgen-revise-judge-{args.pair}-{args.judge}")
        print(json.dumps({"calls": store.calls, "stopped": store.stop.is_set()}))
    else:
        summary = report(ev.Store(out), events, orders, args.pair, args.judge, args.claude_judge, backbones)
        print(json.dumps([{k: row[k] for k in ("backbone", "judge", "comparison", "win", "tie", "loss", "pending",
                                               "score", "ci_low", "ci_high", "p", "patched", "identical", "fallback",
                                               "issues", "groups", "no_source_per_card", "median_chars")}
                          for row in summary["comparisons"]], ensure_ascii=False, indent=1))
        print(json.dumps({"generation": summary["generation"], "ballots": summary["ballots"]}))


if __name__ == "__main__":
    main()
