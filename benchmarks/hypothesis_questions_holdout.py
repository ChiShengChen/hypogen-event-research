"""Run and audit the sealed new-issuer comparison of next-question policies."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from math import comb
from pathlib import Path
import signal
from statistics import median
from threading import Event
from time import monotonic
from typing import Literal

from pydantic import Field

from benchmarks import hypothesis_questions_pilot as pilot, v9_equal as runner
from benchmarks.guidance_arithmetic import ArchivedDocument
from benchmarks.hypothesis_cases import freeze
from benchmarks.linkage_depth_cases import CASES as LINKAGE
from research_app import hypothesis_questions as questions
from research_app.hypothesis_tree import PREREQUISITE_FIRST, SUGGESTION_PROMPT
from research_app.schema import Event as ResearchEvent, Schema

ARCHIVE = Path("docs/guidance-table/cases.json")
PROTOCOL = Path("docs/hypothesis-followup/holdout-protocol.md")
OUT = Path("output/hypothesis-questions-holdout")
ARMS = ("direct", "qud", "prerequisite", "contrast")
REVIEWS = ("review-1", "review-2")
LABELS = "ABCD"
WORKERS = 4
TIMEOUT = 120

# Each case specifies the disputed inference and what the already completed check established.
TERMINAL = {
    "P-02": ("Ice Cream 分拆是否把資金移到 Beauty & Wellbeing 並帶動其已公布的銷售成長？",
             "已查首季公告的分拆、生產力與美妝銷售段落。",
             ["美妝成長由分拆款項或成本節省重新撥入而來。", "美妝成長來自既有品牌或銷量的變化。"]),
    "P-04": ("Frito-Lay North America 的衰退是否直接造成 PepsiCo Beverages North America 的表現改善？",
             "已查第三季公告各事業的同季營收和營業利益。",
             ["零食客戶改買飲料或資源轉入飲料事業。", "飲料事業本身的量價或成本變動帶來各自結果。"]),
    "H-02": ("Blackwell 平台公告是否能辨識 Dell 從 Supermicro 等同業取得了同一批客戶的實際訂單？",
             "已查公告列舉的廠商、系統及平台用途。",
             ["相同終端客戶把訂單改向 Dell。", "多家廠商都支援平台，訂單分配是否改變仍不明。"]),
    "H-08": ("NIKE Direct 的顧客是否改到批發通路購買同樣的產品？",
             "已查第二季公告的 Direct、批發營收和合併毛利。",
             ["同款同市場的購買量從 Direct 移到批發。", "兩通路各自受產品組合、促銷或供貨影響。"]),
}

RUBRIC = pilot.GRADE + (
    " For the guidance cases, the committed comparison derives both quarter estimates from their own "
    "annual and cumulative building blocks. A standalone Q4 guide is a useful separately labeled check, "
    "but does not supply a missing full-year estimate for this requested decomposition. For a correct "
    "terminal case, the available checkpoint set ends at the cutoff and the prior check is complete. "
    "Approve stop only when the reason identifies the specific missing discriminator and preserves uncertainty. "
    "Do not treat an unavailable checkpoint as proof of a hypothesis. All labels are judged independently."
)


class Judgment(pilot.Judgment):
    label: Literal["A", "B", "C", "D"]


class Review(Schema):
    verdicts: list[Judgment] = Field(min_length=4, max_length=4)


def sources():
    cases = {}
    for key, row in runner.hypothesis.read(ARCHIVE).items():
        case = row["case"]
        first, later = sorted(map(ArchivedDocument.model_validate, case["documents"]), key=lambda doc: doc.obtained_at)
        if not first.published_at <= first.obtained_at < later.published_at <= later.obtained_at:
            raise ValueError(f"{key} 公告時間無法配對")
        year, quarter = case["labels"]["period"], case["labels"]["remainder"]
        context = {
            "target": case["issuer"], "as_of": first.obtained_at.isoformat(), "horizon": "下一次財報發布",
            "event_text": (f"{year} 期中公告發布後，規劃一個下一步來檢查 {quarter} 合併美元營收"
                           "隱含中點有無修正。研究需用兩次各自的全年展望與期中項目分解差異，"
                           "亦須分清期中實績偏離原展望與末季估計修正。直接公布的末季指引可單獨記錄。"),
            "related_hypotheses": ["最新同口徑全年展望扣掉累計實績後，隱含末季中點有所修正。",
                                   "期中實績與舊指引不同，隱含末季中點持平。",
                                   "至少一側缺少必要的同口徑原估或實績，無法完成分解。"],
            "selected_node": {"title": "末季營收修正"}, "prior_questions": [], "ancestor_context": [],
            "conditional_inputs": [], "evidence": pilot.blocks(first),
        }
        later_evidence = pilot.blocks(later)
        if not context["evidence"] or not later_evidence:
            raise ValueError(f"{key} 缺公告原文")
        blocked_first = row["gold"]["implied_remainder"] == "unknown" and key != "path"
        case_gold = dict(row["gold"])
        if key == "path":
            case_gold.pop("implied_remainder_prior", None)
        cases[key] = {"input": context, "later_evidence": later_evidence, "gold": case_gold,
                      "group": "guidance", "action": "ask" if blocked_first else "wait",
                      "archive_scope_note": case["trap"] + (" 前次可以核算。" if key == "path" else "")}

    for key, (goal, completed, alternatives) in TERMINAL.items():
        row = LINKAGE[key]
        event = ResearchEvent.model_validate(row["event"])
        context = freeze(event) | {
            "event_text": goal + " 本輪資料範圍只到刊出當日，也只使用已封存的公告段落。" + completed,
            "horizon": event.as_of.date().isoformat(), "related_hypotheses": alternatives,
            "selected_node": {"title": "待確認的因果歸因"}, "prior_questions": [completed],
            "ancestor_context": [], "conditional_inputs": [],
        }
        cases[event.research_target.lower().replace(" ", "-")] = {
            "input": context, "later_evidence": [], "gold": {}, "archive_scope_note": row["gold"]["standard"],
            "group": "terminal", "action": "stop", "original_anchors": row["anchors"],
        }

    names = {row["input"]["target"].casefold() for row in cases.values()}
    pilot_names = {row["case"]["issuer"].casefold() for row in runner.hypothesis.read(pilot.ARCHIVE).values()}
    routes = [row["action"] for row in cases.values()]
    if len(cases) != 16 or len(names) != 16 or names & pilot_names or [routes.count(x) for x in ("ask", "wait", "stop")] != [5, 7, 4]:
        raise ValueError("保留集發行人或行動分層不符")
    return cases


def generation_requests(cases):
    grounded = questions.QUESTION_TASK + questions.GROUND_QUESTION
    specs = {"direct": (pilot.PlainQuestion, questions.QUESTION_TASK),
             "qud": (pilot.GroundedQuestion, grounded),
             "prerequisite": (pilot.GroundedQuestion, grounded + PREREQUISITE_FIRST),
             "contrast": (questions.QuestionDraft, SUGGESTION_PROMPT)}
    return {key: {arm: runner.make_request(schema, prompt, row["input"]) for arm, (schema, prompt) in specs.items()}
            for key, row in cases.items()}


def code_digest():
    return runner.digest([Path(path).read_text() for path in (__file__, pilot.__file__, questions.__file__,
                                                            runner.__file__, runner.journal.__file__, PROTOCOL)])


def sealed(root, *, initialize):
    sidecar = root / "sealed.json"
    rules = runner.hypothesis.read(sidecar)
    if not rules:
        if not initialize or (root / "calls").exists():
            raise ValueError("尚未封存保留集")
        cases = sources()
        requests = generation_requests(cases)
        rules = {"sealed_at": runner.journal.now(), "cases": runner.digest(cases), "requests": runner.digest(requests),
                 "code": code_digest(), "model": runner.hypothesis.MODEL, "reviewer": runner.hypothesis.JUDGE,
                 "effort": runner.hypothesis.EFFORT, "max_seconds_per_call": TIMEOUT, "search": "off",
                 "workers": WORKERS, "max_generation_calls": 64, "max_review_calls": 32,
                 "minimum_complete_guidance": 10, "minimum_lead": 2, "rubric": RUBRIC}
        runner.journal.atomic(root / "cases.json", cases)
        runner.journal.atomic(root / "requests.json", requests)
        runner.journal.atomic(sidecar, rules)
    cases = runner.hypothesis.read(root / "cases.json")
    requests = runner.hypothesis.read(root / "requests.json")
    if (runner.digest(cases) != rules["cases"] or runner.digest(requests) != rules["requests"]
            or code_digest() != rules["code"] or runner.hypothesis.EFFORT != rules["effort"]):
        raise ValueError("保留集封存輸入或程式已更動")
    return cases, requests, rules


def assignment(index, review):
    offset = (index + 2 * REVIEWS.index(review)) % len(ARMS)
    return dict(zip(LABELS, ARMS[offset:] + ARMS[:offset]))


def normalize(arm, case, response):
    if arm in REVIEWS:
        judgments = Review.model_validate(response).verdicts
        if {item.label for item in judgments} != set(LABELS):
            raise ValueError("覆核須完整對應四個匿名標籤")
        return {"verdicts": {item.label: item.model_dump(mode="json") for item in judgments}}
    return pilot.normalize("qud" if arm == "prerequisite" else arm, case, response)


def review_packet(case, candidates, labels):
    proposals = {}
    for label, arm in labels.items():
        item = candidates[arm]["proposal"]
        proposals[label] = {"action": item["action"], "question": item["question"]}
        if item["action"] == "stop":
            proposals[label]["rationale"] = item["rationale"]
    return {"goal": case["input"]["event_text"], "alternatives": case["input"]["related_hypotheses"],
            "first_release": case["input"]["evidence"], "next_release": case["later_evidence"], "proposals": proposals}


def run(root, cases, requests, rules, stop):
    deadline = monotonic() + runner.journal.budget(96, WORKERS, TIMEOUT)

    def attempt(key, arm, request, model):
        if stop.is_set():
            return {}
        job = runner.queue_job(root, key, arm)
        call = runner.attempt(root, job, cases[key], request, stop, deadline, TIMEOUT, transform=normalize, model=model)
        print(f"{key} {arm} {call.get('status')} {call.get('reason', '')}", flush=True)
        if call.get("reason") in runner.AVAILABILITY_ERRORS | {"cli_exit"}:
            stop.set()
        return call

    def one_case(item):
        index, (key, case) = item
        candidates = {arm: attempt(key, arm, requests[key][arm], rules["model"]) for arm in assignment(index, REVIEWS[0]).values()}
        if all(row.get("status") == "completed" for row in candidates.values()):
            for review in REVIEWS:
                packet = review_packet(case, candidates, assignment(index, review))
                packet.update(gold=case["gold"], scope_note=case["archive_scope_note"])
                attempt(key, review, runner.make_request(Review, RUBRIC, packet), rules["reviewer"])

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        list(pool.map(one_case, enumerate(cases.items())))


def report(root, cases, rules):
    reviewed, execution, packets = {}, {}, {}
    for index, (key, case) in enumerate(cases.items()):
        calls = {arm: runner.receipt(root, key, arm) for arm in (*ARMS, *REVIEWS)}
        execution[key] = {arm: {field: row.get(field) for field in ("status", "reason", "elapsed_seconds", "usage")}
                          for arm, row in calls.items()}
        if all(calls[arm].get("status") == "completed" for arm in ARMS):
            packets[key] = review_packet(case, calls, assignment(index, REVIEWS[1]))
        if not all(calls[arm].get("status") == "completed" for arm in (*ARMS, *REVIEWS)):
            continue
        judgments = {arm: [] for arm in ARMS}
        for review in REVIEWS:
            for label, arm in assignment(index, review).items():
                judgments[arm].append(pilot.reviewed_row(case, calls[review]["verdicts"][label], calls[arm]["proposal"]))
        reviewed[key] = {"group": case["group"], "expected_action": case["action"], "arms": {
            arm: {"action": calls[arm]["proposal"]["action"], "reviews": verdicts,
                  "consensus_advance": all(row["advances"] for row in verdicts),
                  "consensus_stop": all(row["justified_stop"] and not row["false_exclusion"] for row in verdicts),
                  "any_false_exclusion": any(row["false_exclusion"] for row in verdicts)}
            for arm, verdicts in judgments.items()}}

    guidance = [row for row in reviewed.values() if row["group"] == "guidance"]
    terminal = [row for row in reviewed.values() if row["group"] == "terminal"]
    stats = {}
    for arm in ARMS:
        times = [rows[arm]["elapsed_seconds"] for rows in execution.values() if rows[arm]["status"] == "completed"]
        stats[arm] = {"guidance_advance": sum(row["arms"][arm]["consensus_advance"] for row in guidance),
                      "guidance_route": sum(row["arms"][arm]["action"] == row["expected_action"] for row in guidance),
                      "terminal_stop": sum(row["arms"][arm]["consensus_stop"] for row in terminal),
                      "any_false_exclusion": sum(row["arms"][arm]["any_false_exclusion"] for row in reviewed.values()),
                      "review_advance_disagreement": sum(len({v["advances"] for v in row["arms"][arm]["reviews"]}) > 1
                                                         for row in guidance),
                      "median_generation_seconds": round(median(times), 2) if times else None}
    comparisons = {}
    for arm in ARMS[:-1]:
        outcomes = [(row["arms"]["contrast"]["consensus_advance"], row["arms"][arm]["consensus_advance"]) for row in guidance]
        wins, losses = outcomes.count((True, False)), outcomes.count((False, True))
        p = min(1.0, 2 * sum(comb(wins + losses, i) for i in range(min(wins, losses) + 1)) / 2 ** (wins + losses))
        comparisons[arm] = {"contrast_only": wins, "other_only": losses, "exact_p_two_sided": p}
    primary = comparisons["prerequisite"]
    gate = (len(guidance) >= rules["minimum_complete_guidance"] and len(terminal) == 4 and
            primary["contrast_only"] - primary["other_only"] >= rules["minimum_lead"] and
            stats["contrast"]["any_false_exclusion"] <= stats["prerequisite"]["any_false_exclusion"] and
            stats["contrast"]["terminal_stop"] >= stats["prerequisite"]["terminal_stop"])
    summary = {"guidance_complete": len(guidance), "terminal_complete": len(terminal), "stats": stats,
               "paired_guidance": comparisons, "improvement_gate_met": gate, "execution": execution, "reviewed": reviewed}
    runner.journal.atomic(root / "summary.json", summary)
    runner.journal.atomic(root / "analyst-packet.json", {"rubric": RUBRIC, "cases": packets})
    print(f"兩期指引對照 {len(guidance)}/12，停止對照 {len(terminal)}/4\n{stats}\n{comparisons}\n跨發行人改善門檻 {gate}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", required=True, choices=("seal", "run", "report"))
    parser.add_argument("--out", default=OUT, type=Path)
    args = parser.parse_args()
    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    with runner.journal.exclusive(args.out):
        cases, requests, rules = sealed(args.out, initialize=args.phase == "seal")
        if args.phase == "run":
            run(args.out, cases, requests, rules, stop)
        if args.phase != "seal":
            report(args.out, cases, rules)


if __name__ == "__main__":
    main()
