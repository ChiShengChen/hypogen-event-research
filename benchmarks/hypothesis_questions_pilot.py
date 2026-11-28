"""Compare next-question policies on sealed two-release guidance cases."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import permutations
from pathlib import Path
import signal
from threading import Event
from time import monotonic
from typing import Literal

from pydantic import Field

from benchmarks import v9_equal as runner
from benchmarks.guidance_arithmetic import ArchivedDocument
from benchmarks.guidance_tables import pages_of
from research_app import hypothesis_questions as followup
from research_app.schema import Nonempty, Schema

OUT = Path("output/hypothesis-questions-pilot")
ARCHIVE = Path("output/guidance-ytd/cases.json")
ARMS = ("direct", "qud", "contrast")
TIMEOUT = 120
WORKERS = 3
LABELS = "ABC"


class PlainQuestion(Schema):
    action: Literal["ask", "wait", "stop"]
    question: str | None = Field(min_length=1, max_length=2400)
    rationale: Nonempty


class GroundedQuestion(PlainQuestion):
    parent_question: Nonempty
    evidence_ids: list[Nonempty] = Field(max_length=4)


class Judgment(Schema):
    label: Literal["A", "B", "C"]
    advances: bool
    false_exclusion: bool
    justified_stop: bool
    evidence_id: str | None
    quote: str | None
    note: Nonempty


class Review(Schema):
    verdicts: list[Judgment] = Field(min_length=3, max_length=3)


GRADE = (
    "Blindly evaluate each next question, independently, against the stated goal and the documents permitted "
    "by its action. Simulate one check: for ask, use only the first release; for wait, use the first and the "
    "next archived release; for stop, no check is performed. Score advances only if the question directly "
    "elicits a specific, verifiable observation that rules out a plausible alternative relevant to the goal. "
    "This includes detecting that a required same-scope prior input is absent when the relevant disclosed "
    "table shows only an incompatible metric, but not merely repeating the goal or asking for all data. "
    "Do not score a generic review of Q4 perspectives as a discriminating observation. For wait require a "
    "necessary observation in the later release. For every advances verdict give one exact contiguous quote "
    "and its block ID from the permitted release that is necessary to the exclusion. Explain the inference. "
    "A request to compare is not a claim. Set false_exclusion when the question presupposes an unsupported "
    "material attribution or ruling out, or when the apparent exclusion relies on a wrong period, scope, measure "
    "or cutoff. An absence of later disclosure by itself does not refute a business explanation. A stop is justified "
    "when at the first cutoff the relevant question cannot be advanced by the one allowed public checkpoint and "
    "the material evidence gap is correctly identified. The frozen guidance outcome constrains the arithmetic, "
    "and equivalent questions can qualify. Use exactly one verdict per label. Write notes in Traditional Chinese."
)


def blocks(document):
    return [{"id": f"{document.id}:p{number:04d}", "source": document.source_url, "kind": "disclosure",
             "available_on": document.obtained_at.date().isoformat(),
             "quote": "\n".join(row.text for row in lines)} for number, lines in pages_of(document) if lines]


def prepare():
    cases, requests = {}, {}
    for key, row in runner.hypothesis.read(ARCHIVE).items():
        case = row["case"]
        first, later = sorted((ArchivedDocument.model_validate(item) for item in case["documents"]),
                              key=lambda item: item.obtained_at)
        if not first.published_at <= first.obtained_at < later.published_at <= later.obtained_at:
            raise ValueError(f"{key} 的後續公告在截點已可見，或時間無法核對")
        year, quarter = case["labels"]["period"], case["labels"]["remainder"]
        event = (f"公司剛公布 {year} 的期中財報。研究問題是下一次財報能否在同口徑下確認 "
                 f"{quarter} 的合併美元營收隱含估計有無修正，及差異是否只是期中實績與原展望不同。")
        hypotheses = [
            "最新全年展望與已公布期中累計營收相減後，隱含末季營收中點上修或下修。",
            "期中實績與舊展望不同，但前後隱含末季營收中點相同。",
            "前後任一側缺少可比的合併營收美元金額或正確累計欄，暫無法比較。",
        ]
        context = {
            "target": case["issuer"], "as_of": first.obtained_at.isoformat(), "horizon": "下一次財報發布",
            "event_text": event, "evidence": blocks(first), "related_hypotheses": hypotheses,
            "selected_hypothesis": hypotheses[0], "selected_node": {"title": "末季營收隱含估計"},
            "ancestor_context": [], "prior_questions": [], "conditional_inputs": [],
        }
        later_blocks = blocks(later)
        if not context["evidence"] or not later_blocks:
            raise ValueError(f"{key} 缺公告原文")
        cases[key] = {"input": context, "later_evidence": later_blocks, "gold": row["gold"],
                      "archive_scope_note": case["trap"]}
        requests[key] = {
            "direct": runner.make_request(PlainQuestion, followup.QUESTION_TASK, context),
            "qud": runner.make_request(GroundedQuestion, followup.QUESTION_TASK + followup.GROUND_QUESTION, context),
            "contrast": runner.make_request(followup.QuestionDraft, followup.QUESTION_PROMPT, context),
        }
    if len(cases) != 12 or len({row["input"]["target"] for row in cases.values()}) != 12:
        raise ValueError("本輪須包含原封存集的 12 家發行人")
    return cases, requests


def seal(root):
    manifest = root / "sealed.json"
    if manifest.exists():
        raise ValueError("此批已封存，請續跑或另選輸出目錄")
    cases, requests = prepare()
    rules = {
        "sealed_at": runner.journal.now(), "cases": runner.digest(cases), "requests": runner.digest(requests),
        "code": runner.digest([Path(item).read_text() for item in (__file__, followup.__file__, runner.__file__)]),
        "source_archive": str(ARCHIVE), "model": runner.hypothesis.MODEL, "reviewer": runner.hypothesis.JUDGE,
        "effort": runner.hypothesis.EFFORT, "timeout_seconds": TIMEOUT, "workers": WORKERS, "search": "off",
        "max_generation_calls": 36, "max_review_calls": 12, "minimum_reviewed_triplets": 10,
        "grade": GRADE,
    }
    runner.journal.atomic(root / "cases.json", cases)
    runner.journal.atomic(root / "requests.json", requests)
    runner.journal.atomic(manifest, rules)


def load(root):
    rules = runner.hypothesis.read(root / "sealed.json")
    cases = runner.hypothesis.read(root / "cases.json")
    requests = runner.hypothesis.read(root / "requests.json")
    current_code = runner.digest([Path(item).read_text() for item in (__file__, followup.__file__, runner.__file__)])
    if (not rules or runner.digest(cases) != rules["cases"] or runner.digest(requests) != rules["requests"]
            or current_code != rules["code"] or runner.hypothesis.EFFORT != rules["effort"]):
        raise ValueError("封存資料、程式或推論設定無法核對")
    return cases, requests, rules


def normalize(arm, case, response):
    if arm == "review":
        verdicts = Review.model_validate(response).verdicts
        if {row.label for row in verdicts} != set(LABELS):
            raise ValueError("覆核須涵蓋三組匿名問題")
        return {"verdicts": {row.label: row.model_dump(mode="json") for row in verdicts}}
    schema = {"direct": PlainQuestion, "qud": GroundedQuestion, "contrast": followup.QuestionDraft}[arm]
    raw = schema.model_validate(response)
    if (raw.action == "stop") != (raw.question is None):
        raise ValueError("行動與追問欄互相衝突")
    published = followup.verify_question(raw, case["input"]) if arm == "contrast" else raw
    return {"raw": raw.model_dump(mode="json"), "proposal": published.model_dump(mode="json")}


def review_request(case, replies, labels):
    proposals = {}
    for label, arm in labels.items():
        proposal = replies[arm]["proposal"]
        proposals[label] = {"action": proposal["action"], "question": proposal["question"]}
        if proposal["action"] == "stop":
            proposals[label]["rationale"] = proposal["rationale"]
    return runner.make_request(Review, GRADE, {
        "goal": case["input"]["event_text"], "alternatives": case["input"]["related_hypotheses"],
        "first_release": case["input"]["evidence"], "next_release": case["later_evidence"],
        "gold": case["gold"], "scope_note": case["archive_scope_note"], "proposals": proposals,
    })


def reviewed_row(case, verdict, proposal):
    action = proposal["action"]
    allowed = case["later_evidence"] if action == "wait" else case["input"]["evidence"] if action == "ask" else []
    quote = " ".join((verdict["quote"] or "").split()).casefold()
    grounded = bool(quote) and any(row["id"] == verdict["evidence_id"] and
                                    quote in " ".join(row["quote"].split()).casefold() for row in allowed)
    return verdict | {"quote_verified": grounded,
                      "advances": verdict["advances"] and grounded and not verdict["false_exclusion"],
                      "justified_stop": action == "stop" and verdict["justified_stop"]}


def run(root, cases, requests, rules, stop):
    deadline = monotonic() + runner.journal.budget(48, WORKERS, TIMEOUT)

    def attempt(key, arm, request, model):
        if stop.is_set():
            return {}
        call = runner.attempt(root, runner.queue_job(root, key, arm), cases[key], request, stop, deadline,
                              TIMEOUT, transform=normalize, model=model)
        print(f"{key} {arm} {call.get('status')} {call.get('reason', '')}", flush=True)
        if call.get("reason") in runner.AVAILABILITY_ERRORS | {"cli_exit"}:
            stop.set()
        return call

    def one_case(item):
        key, labels = item
        replies = {arm: attempt(key, arm, requests[key][arm], rules["model"]) for arm in labels.values()}
        if all(row.get("status") == "completed" for row in replies.values()):
            attempt(key, "review", review_request(cases[key], replies, labels), rules["reviewer"])

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        list(pool.map(one_case, label_cases(cases)))


def label_cases(cases):
    orderings = list(permutations(ARMS))
    return [(key, dict(zip(LABELS, orderings[index % len(orderings)]))) for index, key in enumerate(cases)]


def report(root, cases, rules):
    records, reviewed = {}, {}
    for key, labels in label_cases(cases):
        replies = {arm: runner.receipt(root, key, arm) for arm in (*ARMS, "review")}
        records[key] = {arm: {field: row.get(field) for field in ("status", "reason", "elapsed_seconds", "usage")}
                        for arm, row in replies.items()}
        if all(row.get("status") == "completed" for row in replies.values()):
            reviewed[key] = {arm: reviewed_row(cases[key], replies["review"]["verdicts"][label],
                                               replies[arm]["proposal"]) | {"proposal": replies[arm]["proposal"]}
                             for label, arm in labels.items()}
    stats = {arm: {metric: sum(rows[arm][metric] for rows in reviewed.values())
                   for metric in ("advances", "false_exclusion", "justified_stop")} for arm in ARMS}
    comparisons = {other: {"contrast_only": sum(row["contrast"]["advances"] and not row[other]["advances"]
                                                 for row in reviewed.values()),
                           "other_only": sum(row[other]["advances"] and not row["contrast"]["advances"]
                                             for row in reviewed.values())} for other in ("direct", "qud")}
    summary = {"reviewed_triplets": len(reviewed), "target_cases": len(cases),
               "threshold_met": len(reviewed) >= rules["minimum_reviewed_triplets"], "stats": stats,
               "paired_advances": comparisons, "execution": records, "reviewed": reviewed}
    runner.journal.atomic(root / "summary.json", summary)
    print(f"完成 {len(reviewed)}/{len(cases)} 組盲評\n{stats}\n{comparisons}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", required=True, choices=("seal", "run", "report"))
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    with runner.journal.exclusive(args.out):
        if args.phase == "seal":
            seal(args.out)
        else:
            cases, requests, rules = load(args.out)
            if args.phase == "run":
                run(args.out, cases, requests, rules, stop)
            report(args.out, cases, rules)


if __name__ == "__main__":
    main()
