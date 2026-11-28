"""Recheck the revised next-question policy on the original pilot cohort."""

import argparse
from pathlib import Path
import signal
from threading import Event

from benchmarks import hypothesis_questions_pilot as pilot
from benchmarks import v9_equal as runner
from research_app.hypothesis_questions import QuestionDraft
from research_app.hypothesis_tree import SUGGESTION_PROMPT

OUT = Path("output/hypothesis-questions-prerequisites")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=pilot.OUT)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()
    if args.out.resolve() == args.base.resolve():
        raise ValueError("修正版須用獨立的輸出目錄")
    cases, original, base = pilot.load(args.base)
    requests = {key: original[key] | {"contrast": runner.make_request(
        QuestionDraft, SUGGESTION_PROMPT, case["input"])} for key, case in cases.items()}
    baselines = {key: {arm: runner.receipt(args.base, key, arm) for arm in ("direct", "qud")} for key in cases}
    if any(row.get("status") != "completed" for arms in baselines.values() for row in arms.values()):
        raise ValueError("原始先導的兩組基準尚未完成")
    protocol = {
        "original_seal": runner.digest(base), "requests": runner.digest(requests),
        "baselines": runner.digest(baselines), "source": str(args.base), "cohort": "same-cases post-hoc regression",
        "max_new_generation_calls": len(cases), "max_new_review_calls": len(cases),
        "code": runner.digest(Path(__file__).read_text()),
    }

    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    with runner.journal.exclusive(args.out):
        manifest = args.out / "sealed.json"
        existing = runner.hypothesis.read(manifest)
        if existing and existing != protocol | {"sealed_at": existing["sealed_at"]}:
            raise ValueError("修正版封存後的設定或來源已變動")
        if not existing:
            if args.report_only:
                raise ValueError("修正版尚未封存")
            runner.journal.atomic(args.out / "requests.json", requests)
            runner.journal.atomic(manifest, protocol | {"sealed_at": runner.journal.now()})
        if not args.report_only:
            for key, arms in baselines.items():
                for arm, original_receipt in arms.items():
                    job = runner.queue_job(args.out, key, arm)
                    path = runner.journal.receipt(args.out, key, arm)
                    if not path.exists():
                        runner.journal.atomic(path, original_receipt | {"reused_from": str(args.base)})
                    runner.journal.restore(args.out, job)
            pilot.run(args.out, cases, requests, base, stop)
        pilot.report(args.out, cases, base)


if __name__ == "__main__":
    main()
