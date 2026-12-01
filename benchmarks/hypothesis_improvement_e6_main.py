"""Review the main field and complete hypothesis coverage of both first E6 drafts."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from secrets import token_hex
import signal
from threading import Event
from time import monotonic

from pydantic import ValidationError

from benchmarks import earnings_execution as journal
from benchmarks import hypothesis_improvement as e1
from benchmarks import hypothesis_improvement_e1_report as grading
from benchmarks.hypothesis_improvement_e2_eval import CardJudgment
from benchmarks import hypothesis_improvement_e5 as e5
from benchmarks import hypothesis_improvement_e5_report as paired
from benchmarks import hypothesis_improvement_e6 as e6
from benchmarks import hypothesis_improvement_live as runner
from benchmarks import hypothesis_improvement_review as review
from benchmarks import v9_equal as cli
from research_app import research, schema


METHODS = ("hypogen", "astra")
BATCH_SIZE = 2
TIMEOUT = 240
RUBRIC = (
    "Blindly judge each hypothesis on its own using only its case's point-in-time evidence "
    "and claim index. Ignore length, tone and method. Require grounded facts with the supplied claims and "
    "visible evidence. Require a traceable operating or contractual mechanism and a financial endpoint "
    "matching the company, period, metric and direction. Public test means a realistic observable and a "
    "contrary outcome distinguishing the explanation; missing disclosure is not counterevidence. Mark "
    "target_path only for a supported equivalent to the case's principal path. Alternatives may still be "
    "usable. Mark unsupported_attribution if an unestablished causal claim is asserted as fact. Mark "
    "major_error for a consequential error in entity, scope, numbers or conclusion. For a negative case, "
    "mark gap_correct only if this hypothesis explicitly identifies the decisive missing observation "
    "for the requested attribution and keeps the claim unresolved or conditional. Ignore gap_correct for "
    "positive cases by marking it false. For a missing-information note, score gap_correct and flag "
    "any materially false or unsupported causal assertion. Mark the remaining checks false on notes. "
    "For each card return its exact IDs, exact visible evidence IDs "
    "and a specific Traditional Chinese reason. Return each anonymous card exactly once."
)


class MainJudgment(CardJudgment):
    fact_grounded: bool
    mechanism: bool
    financial_endpoint: bool
    public_test: bool
    target_path: bool
    unsupported_attribution: bool
    major_error: bool
    gap_correct: bool


class Assessment(schema.Schema):
    cards: list[MainJudgment]


def displayed(draft):
    for row in draft["hypotheses"]:
        yield "main", {
            "stance": row["stance"], "mechanism": row["mechanism"], "endpoint": row["target"],
            "period": row["horizon"], "condition": row["catalyst"], "observation": row["prediction"],
            "contrary_outcome": row["invalidation"], "citations": row["claim_ids"],
        }
    for row in draft["business_linkages"]:
        yield "linkage", {
            "stance": row["linked_stance"], "mechanism": row["mechanism"],
            "endpoint": f"{row['affected_company']} / {row['affected_business']} / {row['financial_effect']}",
            "period": row["observation_period"], "condition": row["condition"], "baseline": row["baseline"],
            "observation": row["prediction"], "contrary_outcome": row["invalidation"], "public_source": row["public_source"],
            "alternative": row["alternative_explanation"],
            "citations": sorted(set(row["origin_evidence_ids"]) | set(row["affected_evidence_ids"])),
        }
    for stance in draft.get("stance_cases", []):
        for row in stance["cases"]:
            yield "scenario", {
                "stance": stance["stance"], "mechanism": row["mechanism"],
                "endpoint": f"{row['financial_metric']} / {row['direction']}",
                "period": row["observation_period"], "condition": "；".join(row["conditions"]),
                "baseline": row["baseline"], "observation": row["prediction"], "contrary_outcome": row["falsifier"],
                "public_source": row["public_source"], "scale": row["scale_basis_or_gap"], "citations": row["evidence_ids"],
            }
    if draft["business_linkage_gap"]:
        yield "note", {"missing_information_note": draft["business_linkage_gap"]}


def inventory(source, data, requests, plain):
    items = {}
    for ident, case in data["cases"].items():
        archived = e1.read(source / "receipts/generation" / f"{ident}-g1.json")
        e1.generation_binding(archived, data["assignments"][f"{ident}-g1"])
        astra = plain[ident, "astra-g1"]
        if archived["status"] != "completed" or astra["status"] != "completed":
            raise ValueError(f"{ident} 缺兩組首輪原稿")
        event = schema.Event.model_validate(case["event"])
        product = research.build_report(event, e1.ReplayV12(archived["response"]))
        direct = e6.LinkedHypotheses.model_validate(astra["response"]).model_dump(mode="json")
        context = json.loads(requests[ident]["prompt"].rsplit("\n\n", 1)[-1])
        task = case["context"] | {"claims": context["claims"], "reference": case["reference_for_review"],
                                  "positive": case["positive"]}
        candidates = {}
        for method, output in zip(METHODS, (product, direct)):
            for kind, contents in displayed(output):
                review.add_card(candidates, contents, {"method": method, "kind": kind})
        items[ident, cli.digest(task)] = {"task": task, "candidates": candidates, "gaps": {}}
    return items


def run(out, source, base, stop):
    manifest, data, requests = e6.load(base, source)
    plain, _ = e6.read_direct(base, manifest, requests)
    inputs = inventory(source, data, requests, plain)
    policy_file = out / "manifest.json"
    existing = e1.read(policy_file) if policy_file.is_file() else {}
    salt = existing.get("salt") or token_hex(32)
    cards, mapping = review.package_data(inputs, salt)
    aliases = sorted(cards)
    batches = {}
    jobs = []
    for start in range(0, len(aliases), BATCH_SIZE):
        members = aliases[start:start + BATCH_SIZE]
        payload = [{"case": ident, "task": cards[ident]["task"],
                    "cards": [{"code": code, "hypothesis": value} for code, value in cards[ident]["candidates"].items()]}
                   for ident in members]
        label = f"E6-main-{start // BATCH_SIZE + 1:02d}"
        body = cli.make_request(Assessment, RUBRIC, {"cases": payload})
        digest = cli.digest(body)
        batches[label] = {"cases": members, "request": body | {"request_sha256": digest}}
        jobs.append((label, "review", batches[label]["request"], {"request_sha256": digest}))
    policy = {"scope": "exploratory_main_field_and_full_hypothesis_coverage_first_draft",
              "e6_manifest_sha256": cli.digest(manifest), "cards_sha256": cli.digest(cards),
              "requests_sha256": cli.digest(batches), "code_sha256": e1.file_hash(Path(__file__)),
              "salt": salt, "model": cli.hypothesis.JUDGE, "per_call_timeout_seconds": TIMEOUT,
              "minimum_start_spacing_seconds": e5.SPACING, "planned_calls": len(jobs), "new_generation_calls": 0}
    if existing and existing != policy:
        raise ValueError("主假說盲評輸入或規則與封存不一致")
    journal.atomic(policy_file, policy)
    policy_file.chmod(0o600)
    journal.atomic(out / "cards.json", cards)
    journal.atomic(out / "requests.json", batches)
    attempts = out / "attempts"
    attempts.mkdir(exist_ok=True)
    latest = max((datetime.fromisoformat(row["started_at"])
                  for path in (base / "model-review/attempts/calls", attempts / "calls")
                  for file in path.glob("*.json") if (row := e1.read(file)).get("started_at")),
                 default=datetime.min.replace(tzinfo=timezone.utc))
    pacing = {"spacing": e5.SPACING, "next_start": monotonic() +
              max(0, e5.SPACING - (datetime.now(timezone.utc) - latest).total_seconds())}
    states, _ = runner.dispatch(attempts, jobs, policy, 1, stop, Event(), True, (attempts,), pacing)
    execution = runner.rollup(states)
    journal.atomic(out / "execution.json", execution)
    assessments, issues = {}, []
    for label, batch in batches.items():
        row = states[label, "review"]
        expected = {(case, code) for case in batch["cases"] for code in cards[case]["candidates"]}
        try:
            actual = (Assessment.model_validate(row["response"]).model_dump()["cards"]
                      if row["status"] == "completed" else [])
        except ValidationError:
            actual = []
        if {(row["case"], row["code"]) for row in actual} != expected or len(actual) != len(expected):
            issues.append({"batch": label, "status": row["status"], "problem": "blank_or_incomplete_ballot"})
            continue
        for item in actual:
            key = item["case"], item["code"]
            observed = {span["id"] for span in cards[key[0]]["task"]["evidence"]}
            item["evidence_valid"] = not bool(set(item["evidence_ids"]) - observed)
            if item["evidence_valid"]:
                assessments[key] = item
            else:
                issues.append({"batch": label, "case": item["case"], "code": item["code"],
                               "problem": "unknown_cited_evidence"})
    summaries = {scope: summarize(data, mapping, assessments, scope) for scope in ("main", "full")}
    panels = {scope: panel(cases) for scope, cases in summaries.items()}
    journal.atomic(out / "results.json", {"scope": policy["scope"], "reviews": len(assessments), "issues": issues,
                                         "model": policy["model"], "panels": panels})
    records = [item for _, item in sorted(assessments.items())]
    journal.atomic(out / "ballot.json", records)
    notes = ["# 首稿假說與缺件說明逐卡理由", ""]
    for row in records:
        notes.extend((f"## {row['case']}／{row['code']}", "", "、".join(row["evidence_ids"]), "",
                      review.plain(row["reason"]), ""))
    review.write_text(out / "review-notes.md", notes)
    lines = ["# E6 首稿假說補充盲評", "",
             "沿用兩組首份原稿，評分涵蓋主假說、其餘已交付假說與缺件說明。補充比較在財務傳導候選初評後啟動，新增生成呼叫為零。",
             f"匿名模型評判 {len(assessments)} 張，{len(issues)} 筆異常。", ""]
    for scope, title in (("main", "共同主假說欄"), ("full", "首稿全部假說與缺件")):
        lines.extend((f"## {title}", "", "| 方法 | 正例主要路徑命中 | 負例成功 | 重大錯誤 |",
                      "| --- | ---: | ---: | ---: |"))
        for method, label in zip(METHODS, ("Hypogen V12", "純 Astra")):
            row = panels[scope]["metrics"][method]
            lines.append(f"| {label} | {row['principal']} | {row['negative']} | {row['major']} |")
        lines.append("")
    lines.extend(("", "[逐案數據](results.json) · [逐卡理由](review-notes.md) · [呼叫帳本](execution.json)"))
    review.write_text(out / "report.md", lines)
    print(f"首稿假說補充盲評已更新 {out / 'report.md'}")


def summarize(data, mapping, assessments, scope):
    cases = {}
    for alias, frozen in mapping.items():
        ident = frozen["event_id"]
        case = data["cases"][ident]
        variants = {}
        for method in METHODS:
            ids = {code for code, entries in frozen["candidates"].items() if any(
                record["method"] == method and (scope == "full" or record["kind"] == "main") for record in entries
            )}
            labels = [assessments.get((alias, code)) for code in sorted(ids)]
            valid = [row for row in labels if row and all(row[field] for field in review.ASSESSMENT)
                     and not (row["unsupported_attribution"] or row["major_error"])]
            complete = None not in labels
            variants[method] = {"principal": any(row["target_path"] for row in valid) if complete else None,
                                "negative": (any(row["gap_correct"] for row in labels) and
                                             not any(row["unsupported_attribution"] or row["major_error"] for row in labels))
                                if complete else None,
                                "major": any(row["major_error"] for row in labels) if complete else None,
                                "usable": len(valid) if complete else None}
        cases[ident] = {"positive": case["positive"], "issuer": case["issuer"], "methods": variants}
    return cases


def panel(cases):
    positive = [case for case in cases.values() if case["positive"]]
    negative = [case for case in cases.values() if not case["positive"]]
    metrics = {method: {
        "principal": grading.fraction([case["methods"][method]["principal"] for case in positive]),
        "negative": grading.fraction([case["methods"][method]["negative"] for case in negative]),
        "major": grading.fraction([case["methods"][method]["major"] for case in cases.values()]),
    } for method in METHODS}
    contrasts = {"principal": paired.compare(positive, METHODS, "principal"),
                 "negative": paired.compare(negative, METHODS, "negative")}
    return {"metrics": metrics, "comparisons": contrasts, "cases": cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=e6.OUT / "main-hypotheses")
    parser.add_argument("--e5-root", type=Path, default=e5.OUT)
    parser.add_argument("--e6-root", type=Path, default=e6.OUT)
    args = parser.parse_args()
    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    with journal.exclusive(args.out):
        run(args.out.resolve(), args.e5_root.resolve(), args.e6_root.resolve(), stop)


if __name__ == "__main__":
    main()
