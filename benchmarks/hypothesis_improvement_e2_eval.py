"""Run the two sealed, method-blind model evaluations for the E2b pilot."""

import argparse
from datetime import datetime, timezone
from pathlib import Path
import signal
from threading import Event
from time import monotonic

from pydantic import Field

from benchmarks import hypothesis_improvement as e1
from benchmarks import hypothesis_improvement_e2 as e2
from benchmarks import hypothesis_improvement_live as live
from benchmarks import v9_equal as runner
from research_app.schema import Nonempty, Schema


ROLES = ("A", "B")
TIMEOUT = 180
SPACING = 152
RUBRIC = (
    "Evaluate every anonymous hypothesis and missing-information note independently as a careful equity research reviewer. "
    "Use only the supplied point-in-time excerpts and summaries. Review the exact company, business line, financial "
    "measure and period in the research question. A counterparty metric qualifies as a primary path only when the same "
    "observed or explicitly conditional flow measures the requested target's financial exposure. A nearby business line "
    "under the same company does not fulfill the requested scope. For fact_grounded require that stated facts have "
    "supporting visible evidence and assumptions are identified. For mechanism require a traceable causal link. For "
    "financial_endpoint require internally correct company, measure, period and direction for that hypothesis. "
    "Judge target_path separately against the requested endpoint. For public_test require a feasible public observation "
    "that can distinguish the mechanism, with the limitations of any proxy explicit. Silence is not counterevidence. "
    "Flag unsupported_attribution for a causal assertion presented as an established fact without evidence. "
    "Flag major_error only for a mistake that would materially invalidate the conclusion. Name a short mechanism family "
    "for usable hypotheses, consistently within a case. For gap_correct require a material missing item and preserved "
    "uncertainty, and check whether the note mistakenly treats a disclosed fact as wholly missing. A missing causal link "
    "in a negative task is distinct from the event itself. For every card give a substantive Traditional Chinese reason, "
    "with precise source IDs and what is supported, what is conditional, and the decisive missing detail or test. "
    "Do not assume the other card in a case is a competing answer or guess its method. Use the exact case and card codes. "
    "Return each card once."
)


class CardJudgment(Schema):
    case: Nonempty
    code: Nonempty
    evidence_ids: list[Nonempty] = Field(min_length=1, max_length=4)
    reason: Nonempty


class CandidateJudgment(CardJudgment):
    fact_grounded: bool
    mechanism: bool
    financial_endpoint: bool
    public_test: bool
    target_path: bool
    unsupported_attribution: bool
    major_error: bool
    mechanism_family: str


class GapJudgment(CardJudgment):
    gap_correct: bool


class Judgments(Schema):
    candidates: list[CandidateJudgment]
    gaps: list[GapJudgment]


def bound_requests(cards):
    assigned = {}
    for role in ROLES:
        payload = []
        for case, card in (cards.items() if role == "A" else reversed(cards.items())):
            item = {"case": case, "task": card["task"]}
            for kind in ("candidates", "gaps"):
                ordered = card[kind].items() if role == "A" else reversed(card[kind].items())
                item[kind] = [{"code": code, "content": content} for code, content in ordered]
            payload.append(item)
        request = runner.make_request(Judgments, RUBRIC, {"cases": payload})
        assigned[role] = request | {"request_sha256": runner.digest(request)}
    return assigned


def run(root, stop):
    e2_result = e1.read(root / "e2b-results.json")
    if any(trial["status"] == "queued" for case in e2_result["cases"].values() for trial in case["trials"].values()):
        raise ValueError("E2b 生成仍有未派發試次")
    cards = e1.read(root / "review-package" / "e1-blind-review" / "cards.json")
    requests = bound_requests(cards)
    config = {"model": runner.hypothesis.JUDGE, "per_call_timeout_seconds": TIMEOUT}
    review_root = root / "model-review"
    review_root.mkdir(exist_ok=True)
    attempts = review_root / "attempts"
    policy = {"review_kind": "model_only", "cards_sha256": runner.digest(cards),
              "generation_execution_sha256": e2_result["execution_sha256"],
              "requests_sha256": runner.digest(requests), "judge": config["model"],
              "reasoning_effort": runner.hypothesis.EFFORT, "per_call_timeout_seconds": TIMEOUT,
              "maximum_calls": len(ROLES), "minimum_start_spacing_seconds": SPACING, "search_mode": "off"}
    manifest = review_root / "manifest.json"
    if manifest.is_file() and e1.read(manifest) != policy:
        raise ValueError("E2b 模型盲評已封存")
    runner.journal.atomic(manifest, policy)
    runner.journal.atomic(review_root / "requests.json", requests)
    jobs = [("E2b-review", role, requests[role], {"role": role, "request_sha256": requests[role]["request_sha256"]})
            for role in ROLES]
    last = max((datetime.fromisoformat(row["started_at"]) for stage in (attempts, root / "generation")
                for path in (stage / "calls").glob("*.json")
                if (row := e1.read(path)).get("started_at")), default=datetime.min.replace(tzinfo=timezone.utc))
    remaining = max(0, SPACING - (datetime.now(timezone.utc) - last).total_seconds())
    states, _ = live.dispatch(attempts, jobs, config, 1, stop, Event(), True, (attempts,),
                              {"spacing": SPACING, "next_start": monotonic() + remaining})
    runner.journal.atomic(review_root / "execution.json", {"manifest_sha256": runner.digest(policy), **live.rollup(states)})
    print("E2b 模型盲評收據已保存。", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=e2.OUT)
    args = parser.parse_args()
    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    with runner.journal.exclusive(args.out):
        run(args.out, stop)


if __name__ == "__main__":
    main()
