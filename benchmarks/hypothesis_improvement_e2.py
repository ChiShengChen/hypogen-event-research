"""Seal an offline E2b comparison of two single-call v12 generation contracts."""

import argparse
from pathlib import Path
from typing import Literal

from pydantic import Field

from benchmarks import hypothesis_improvement as e1
from benchmarks import v9_equal as runner
from research_app import research
from research_app.business_linkage import RankedBusinessHypothesis
from research_app.scenario_research import ScenarioHypotheses, ScenarioResearchGeneration
from research_app.schema import Event, Nonempty, Schema


DEFAULT_CASES = ("E1-07", "E1-08", "E1-03", "E1-10")
DEFAULT_SOURCE = Path("output/hypothesis-improvement-e1-live")
OUT = Path("output/hypothesis-improvement-e2b")


class DisclosedPremise(Schema):
    claim: Nonempty
    evidence_ids: list[Nonempty] = Field(min_length=1, max_length=4)


class FinancialEndpoint(Schema):
    entity: Nonempty
    metric: Nonempty
    period: Nonempty
    direction: Literal["up", "down", "flat", "unknown"]


class FinancialBridge(Schema):
    research_target: Nonempty
    actor: Nonempty
    operating_variable: Nonempty
    relation_to_goal: Literal["primary_target", "supplementary_counterparty"]
    financial_endpoint: FinancialEndpoint
    disclosed_premises: list[DisclosedPremise] = Field(min_length=1, max_length=4)
    required_conditions: list[Nonempty] = Field(max_length=4)
    missing_inputs: list[Nonempty] = Field(max_length=4)


class StructuredLinkage(RankedBusinessHypothesis):
    financial_bridge: FinancialBridge


class StructuredHypotheses(ScenarioHypotheses):
    business_linkages: list[StructuredLinkage] = Field(max_length=3)


class CaptureStructured(ScenarioResearchGeneration, runner.Capture):
    hypothesis_schema = StructuredHypotheses
    hypothesis_extension = ScenarioResearchGeneration.hypothesis_extension + (
        "\nOnly for business_linkages, explicitly record the additional financial_bridge. "
        "Use the research target named in the task. State who makes the operating decision and what changes. "
        "Use primary_target only if you can trace that change to a specified financial measure and period "
        "for the research target, including a demonstrable reciprocal cash flow or allocation if applicable. "
        "If the measurable endpoint belongs only to the counterparty, mark supplementary_counterparty. "
        "State what converts contractual capacity or announced commitments into delivered output, recognized "
        "financial effects or cash when relevant. Put only point-in-time cited facts in disclosed_premises. "
        "Put decisions, assumptions and unresolved prerequisites in required_conditions, and name what must "
        "be observed to close the gap in missing_inputs. Keep supported conditional mechanisms with unknown "
        "scale. Distinguish an unavailable observation from a contrary outcome for the same target, measure "
        "and window. Keep the original distinct-business requirement, zero-to-three limit and evidence rules. "
        "Leave the other report sections unchanged."
    )


def capture(event, adapter):
    try:
        research.build_report(event, adapter)
    except runner.Captured as exc:
        response_schema, instruction, context = exc.request
        return runner.make_request(response_schema, instruction, context) | {"input_sha256": runner.digest(context)}
    raise ValueError("未擷取到研究報告生成請求")


def dry_run(source, out, case_ids):
    if out.resolve() == source.resolve():
        raise ValueError("E2b 請使用新的輸出目錄")
    source_manifest, data = e1.load(source)
    cases = data["cases"]
    if (source_manifest["dataset"] != "external_dev" or not case_ids or len(case_ids) != len(set(case_ids))
            or not set(case_ids) <= cases.keys()):
        raise ValueError("E2b 請使用 E1 的獨立開發事件")
    config = data["config"]
    execution = {name: config[name] for name in ("model", "reasoning_effort", "search_mode", "per_call_timeout_seconds")}
    requests = {}
    for case_id in case_ids:
        event = Event.model_validate(cases[case_id]["event"])
        g0 = capture(event, e1.CaptureV12())
        g1 = capture(event, CaptureStructured())
        sealed = data["generation-requests"][case_id]
        if any(sealed[key] != value for key, value in g0.items()) or g0["input_sha256"] != g1["input_sha256"]:
            raise ValueError(f"{case_id} 的輸入或現行 v12 請求與封存不符")
        requests[case_id] = {}
        for method, request in (("G0", g0), ("G1", g1)):
            bound = request | execution | {"case_id": case_id, "arm": method}
            requests[case_id][method] = bound | {"request_sha256": runner.digest(bound)}
    manifest = {
        "execution": "offline_only", "dataset": "development", "model_calls_started": 0,
        "source_manifest_sha256": runner.digest(source_manifest), "case_ids": list(case_ids),
        "maximum_planned_model_calls": len(case_ids) * 2, "calls_per_arm_per_case": 1,
        "hard_provider_token_cap": config["hard_provider_token_cap"], **execution,
        "requests_sha256": runner.digest(requests), "runner_sha256": e1.file_hash(Path(__file__)),
        "primary_metric": "supported_principal_hit_at_3",
    }
    with runner.journal.exclusive(out):
        manifest_path = out / "manifest.json"
        if manifest_path.is_file() and e1.read(manifest_path) != manifest:
            raise ValueError("E2b 請求已封存，若要換案或改版本請使用新目錄")
        runner.journal.atomic(out / "requests.json", requests)
        runner.journal.atomic(manifest_path, manifest)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--e1-root", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--case", action="append", help="E1 開發案例 ID，可重複指定")
    args = parser.parse_args()
    result = dry_run(args.e1_root, args.out, args.case or DEFAULT_CASES)
    print(f"已封存 {len(result['case_ids'])} 案與 {result['maximum_planned_model_calls']} 份請求。模型呼叫 0 次。")


if __name__ == "__main__":
    main()
