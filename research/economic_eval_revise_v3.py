"""Nr3: the review-and-patch arm with the draft's untraceable numbers named and each new threshold examined.

Nr (research/economic_eval_revise.py) beat the native Terra card on 36 events it had not seen, and left
two faults. It kept the draft's numbers that the audit rule cannot trace to the evidence, because the
review listed `unsupported_number` on one card in 36 and the other fields are copied. And four of its
eight losses to the generic second pass Ng came from a comparison the patch added: a threshold the
hypothesis does not need, a total that other things move, or a period past the research horizon.

Nr3 is the same single extra call with three changes.

1. The audit rule runs on the draft first. The numbers it cannot trace go into the prompt as
   `flagged_numbers`, each to be replaced by the evidence's figure, derived with the arithmetic written
   out, or removed. A card that still carries one is sent back once with the reason; after that the
   patch is accepted and the leftover is recorded.
2. The schema asks for `tests` before the card: for each threshold the patch adds or rewrites, whether
   it asks for more than the mechanism claims, what else moves the measure, and when the data is
   published. The rules say what to cut, and forbid replacing a falsifier with a caveat.
3. One more defect code, `loose_definition`, for a measure whose definition is left open.

These changes were written from Nr's losses on dev72 and the cohort's development events, so both sets
are tuning data for Nr3. A run on them checks for regression; it is not a test.

    python -m research.economic_eval_revise_v3 generate --study dev72 --backbones Terra --dry-run
    python -m research.economic_eval_revise_v3 generate --study dev72 --backbones Terra
    python -m research.economic_eval_revise_v3 judge --study dev72 --backbones Terra --pair Nr3vNg
    python -m research.economic_eval_revise_v3 report --study dev72 --backbones Terra --pair Nr3vNg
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
from research_app.research import build_context

ARM, DRAFT, PRIOR, GENERIC = "Nr3", rv.DRAFT, rv.ARM, "Ng"
PAIRS = {"Nr3vN": (ARM, DRAFT), "Nr3vNg": (ARM, GENERIC), "Nr3vNr": (ARM, PRIOR)}
SEAL = "revise-v3-seal.json"
SOURCE_SEAL = "revise-control-seal.json"  # the source folder holds the N, Nr and Ng cards
SEALED_CODE = ("research/economic_eval_revise_v3.py",) + rv.SEALED_CODE
CODES = rv.CODES + ("loose_definition",)
NONE = "無"
PROMPT = (
    "你是研究審稿人。draft 是研究員就此事件寫的首選假說，evidence 是截止日可見的原始證據，"
    "研究期間從 as_of 到 horizon。依序審稿、檢驗門檻、修補，用繁體中文交回定稿。"
    "refused 若存在，是你上一份定稿被退回的原因，這次必須修正。\n"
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
    "- unsupported_number：出現 evidence 沒有、也無法由 evidence 推算的數字或事實。"
    "flagged_numbers 是程式在 draft 中對不到 evidence 來源的數字，每一項都屬於這類，必須列入。\n"
    "- loose_definition：prediction、invalidation 或 baseline 用到的指標沒有定義口徑"
    "（毛額或淨額、申請額或實付額、總額或每股、涵蓋哪段期間），兩個人照著做可能算出不同結果。\n"
    "二、檢驗門檻。在 tests 逐一列出定稿的 prediction 與 invalidation 中，你新增或改寫的每個門檻或比較；"
    "沒有就留空陣列。每項填寫：\n"
    "- threshold：這個門檻或比較，一句話。\n"
    "- extra：這個門檻要求了哪些 mechanism 本身沒有主張的事，例如幅度排序、高於其他用途、"
    "延伸到其他期間；沒有就寫「無」。\n"
    "- other_drivers：除了本事件，還有哪些因素會讓這個指標變動；沒有就寫「無」。\n"
    "- available：判定所需的資料涵蓋哪段期間，最晚何時公布。\n"
    "依檢驗結果修改定稿：\n"
    "a. extra 不是「無」：刪掉多出的要求，只留 mechanism 直接主張、而且替代解釋下不會出現的結果。\n"
    "b. other_drivers 不是「無」：改用能歸因到本事件的細項（這筆融資、這份合約、這批債券），"
    "比較的兩邊用同一口徑（同一批資產或負債、同樣長度的期間）；做不到就換一個能歸因的指標。\n"
    "c. 資料涵蓋的期間必須落在 as_of 到 horizon 之間，並在 horizon 當日或之前公布。"
    "不可用 horizon 之後的期間當門檻，例如「期末起算往後六個月」。\n"
    "d. prediction 與 invalidation 都要是明確、可以核對的結果，invalidation 是 prediction 的反面。"
    "不可用「僅為佐證」「未達到不代表假說不成立」這類保留語取代否證，也不可為了通過檢驗把 mechanism 改弱；"
    "資料不足時如何判定，在 invalidation 最後用一句話說明即可。\n"
    "三、修補。\n"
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
    "6. loose_definition：在用到指標的欄位寫明口徑與涵蓋期間。\n"
    "7. 不得新增 evidence 沒有的數字或事件；推算要寫出算式。flagged_numbers 的每個數字擇一處理："
    "換成 evidence 的數字；用 evidence 的數字寫出算式，例如「5,000 萬美元 × 8% ＝ 400 萬美元」；或刪除。"
    "假設性的例子改用 evidence 中的實際金額。這些數字所在的欄位視為有缺陷，可以改寫。\n"
    "8. 定稿各欄位要互相一致：改了 mechanism，condition、prediction、invalidation 與 financial_effect "
    "就要對應同一個機制；mechanism 主張的程度不可超過 prediction 所驗證的程度。\n")
ISSUE = ev._object(code={"type": "string", "enum": list(CODES)}, note={"type": "string"})
TEST = ev._object(threshold={"type": "string"}, extra={"type": "string"}, other_drivers={"type": "string"},
                  available={"type": "string"})
# The review and the threshold tests come first, so the model does both before it writes the card.
SCHEMA = ev._object(issues={"type": "array", "items": ISSUE}, tests={"type": "array", "items": TEST},
                    **{field: {"type": "string"} for field in ev.FIELDS})


def untraceable(card: dict, row: dict, seen) -> list[dict]:
    """The card's numbers that the audit rule cannot trace to the evidence."""
    return [{"field": number["field"], "number": number["number"], "sentence": number["sentence"]}
            for number in au.audit_card(card, row, seen)[0] if number["class"] == au.NO_SOURCE]


def prompt(row: dict, draft: dict, flagged: list[dict], refused: str | None = None) -> str:
    context = build_context(ev.make_event(row))
    data = {key: context[key] for key in ("event_text", "as_of", "target", "horizon", "evidence", "claims",
                                          "supply_edges")}
    data["draft"] = {field: draft.get(field) or "" for field in ev.FIELDS}
    data["flagged_numbers"] = flagged
    if refused:
        data["refused"] = refused
    return PROMPT + ev.SUFFIX + json.dumps(data, ensure_ascii=False)


def check(answer: dict, draft: dict, row: dict, seen) -> tuple[dict, list[dict], list[dict], list[str]]:
    """The card, its listed defects, its threshold tests and the untraceable numbers it still carries.

    A patch that blanks a field or adds an untraceable number is refused. With no defect listed the draft
    is kept. Numbers left over from the draft are reported, not refused: the caller decides."""
    issues = [issue for issue in answer.get("issues") or [] if issue.get("code") in CODES]
    if not issues:
        return dict(draft), [], [], [number["number"] for number in untraceable(draft, row, seen)]
    card = {field: (answer.get(field) or "").strip() for field in ev.FIELDS}
    blanked = [field for field in ev.FIELDS if (draft.get(field) or "").strip() and not card[field]]
    if blanked:
        raise ValueError(f"patch blanks {blanked}")
    added = rv.unsourced_additions(card, draft, row, seen)
    if added:
        raise ValueError(f"patch adds numbers with no source: {added}")
    return card, issues, list(answer.get("tests") or []), [number["number"] for number in untraceable(card, row, seen)]


def revise_one(out: ev.Store, row: dict, backbone: str) -> None:
    key = f"{row['id']}-{backbone}"
    if out.read(f"cards/{key}-{ARM}.json") or out.stop.is_set():
        return
    draft = (out.read(f"cards/{key}-{DRAFT}.json") or {}).get("card")
    if not draft:
        return  # native card missing: leave pending
    seen = au.visible(row)
    flagged = untraceable(draft, row, seen)
    accepted, errors, refused, attempt, start = None, [], None, 0, time.monotonic()
    for attempt in range(ev.ATTEMPTS):
        try:
            answer = out.call(f"{key}-{ARM}-{attempt}", ev.MODELS[backbone], prompt(row, draft, flagged, refused),
                              SCHEMA)
            accepted = check(answer, draft, row, seen)
            if not accepted[3]:
                break
            refused = f"定稿仍有對不到 evidence 來源的數字：{accepted[3]}。請換成 evidence 的數字、寫出算式或刪除。"
            errors.append(f"Leftover: {accepted[3]}")
        except (ev.Unavailable, ev.BudgetExhausted):
            return
        except Exception as exc:
            refused = f"{exc}"[:500]
            errors.append(f"{type(exc).__name__}: {exc}"[:1000])
    card, issues, tests, left = accepted or (None, [], [], [number["number"] for number in flagged])
    out.write(f"cards/{key}-{ARM}.json", {
        "card": card or draft, "patched": card is not None and not rv.same(card, draft), "fallback": card is None,
        "issues": issues, "tests": tests, "flagged": [number["number"] for number in flagged],
        "unsourced_left": left, "errors": errors, "attempts": attempt + 1, "seconds": time.monotonic() - start})


def make_orders(study: str, events: list[dict]) -> dict:
    rng = random.Random(f"econgen-order-{study}-revise-v3")
    return {f"{e['id']}-{b}-{name}": rng.choice([list(pair), list(pair[::-1])])
            for e in events for b in ev.MODELS for name, pair in PAIRS.items()}


def seal(root: Path, out: Path, source: Path, study: str, events: list[dict]) -> dict:
    orders = make_orders(study, events)
    spec = {"study": study, "source_seal": cohort.sha256((source / SOURCE_SEAL).read_bytes()),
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
        raise ValueError(f"Revise-v3 seal mismatch in {changed}; start a new --out folder instead")
    return orders


def _chars(card: dict | None) -> int | None:
    return sum(len(value or "") for value in card.values()) if card else None


def report(store: ev.Store, events, orders, pair_name="Nr3vN", judge="sol", claude_judge="opus",
           backbones=None) -> dict:
    backbones, pair = list(backbones or ev.MODELS), PAIRS[pair_name]
    first, second = pair
    pairs, comparisons = [], []
    for backbone in backbones:
        voter = ev.judge_for(backbone, judge, claude_judge)
        rows, records = [], []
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
            records.append(record)
            rows.append({"id": event["id"], "issuer": event["target"], "group": event.get("group"),
                         "backbone": backbone, "judge": voter, "comparison": f"{first} vs {second}",
                         "patched": record.get("patched"), "fallback": record.get("fallback"),
                         "attempts": record.get("attempts"), "identical": unchanged,
                         "issues": ",".join(issue["code"] for issue in record.get("issues") or []),
                         "tests": len(record.get("tests") or []),
                         "flagged": len(record.get("flagged") or []),
                         "unsourced_left": len(record.get("unsourced_left") or []),
                         "outcome": result, "order": "".join(order), "vote_1": mapped[0], "vote_2": mapped[1],
                         f"chars_{first}": _chars(cards[first]), f"chars_{second}": _chars(cards[second])})
        pairs.extend(rows)
        done = [row for row in rows if row["outcome"] is not None]
        win, loss = (sum(row["outcome"] == arm for row in done) for arm in pair)
        scores = [{first: 1.0, second: 0.0}.get(row["outcome"], .5) for row in done]
        low, high = ev.bootstrap(scores, f"{backbone}-{pair_name}") if scores else (float("nan"),) * 2
        tests = [test for record in records for test in record.get("tests") or []]
        comparisons.append({
            "backbone": backbone, "judge": voter, "comparison": f"{first} vs {second}", "events": len(rows),
            "pending": len(rows) - len(done), "win": win, "tie": len(done) - win - loss, "loss": loss,
            "score": sum(scores) / len(scores) if scores else float("nan"), "ci_low": low, "ci_high": high,
            "p": ev.sign_test(win, loss), "patched": sum(bool(row["patched"]) for row in rows),
            "identical": sum(row["identical"] for row in rows), "fallback": sum(bool(row["fallback"]) for row in rows),
            "retried": sum((row["attempts"] or 0) > 1 for row in rows),
            "issues": dict(Counter(code for row in rows for code in row["issues"].split(",") if code)),
            "tests": {"listed": len(tests), **{name: sum(not (test.get(name) or NONE).strip().startswith(NONE)
                                                             for test in tests) for name in ("extra", "other_drivers")}},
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
    parser.add_argument("--out", type=Path, help="default <output>/<study>-revise-v3")
    parser.add_argument("--pair", choices=tuple(PAIRS), default="Nr3vN")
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
    out = args.out or args.output / f"{args.study}-revise-v3"
    all_events, _ = ev.load_events(root, args.study)
    events = [e for e in all_events if e["id"] in ev.subset([e["id"] for e in all_events], args.events)]
    backbones = ev.subset(ev.MODELS, args.backbones)
    if args.judge not in ev.JUDGES and not (args.phase == "report" and args.judge == "cross"):
        raise SystemExit(f"--judge must be one of {sorted(ev.JUDGES)}")
    jobs = [(row, b) for row in events for b in backbones]
    if args.phase == "generate" and args.dry_run:
        held = ev.Store(source)
        drafts = [((held.read(f"cards/{row['id']}-{b}-{DRAFT}.json") or {}).get("card"), row) for row, b in jobs]
        flagged = [len(untraceable(card, row, au.visible(row))) for card, row in drafts if card]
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
        ev.dispatch(store, revise_one, jobs, args.workers, f"econgen-revise-v3-{args.study}")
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
        ev.dispatch(store, ev.judge_one, ballots, args.workers, f"econgen-revise-v3-judge-{args.pair}-{args.judge}")
        print(json.dumps({"calls": store.calls, "stopped": store.stop.is_set()}))
    else:
        summary = report(store, events, orders, args.pair, args.judge, args.claude_judge, backbones)
        print(json.dumps([{k: v for k, v in row.items() if k != "groups"} for row in summary["comparisons"]],
                         ensure_ascii=False, indent=1))
        print(json.dumps({"generation": summary["generation"], "ballots": summary["ballots"]}))


if __name__ == "__main__":
    main()
