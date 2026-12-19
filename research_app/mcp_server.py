"""Conversation tools backed by the same application and SQLite as the workbench."""

import os
from datetime import date
from pathlib import Path
from typing import Annotated, Any, Literal

import httpx
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import AwareDatetime, Field, StrictBool, ValidationError

from . import (
    adaptive_selection,
    analyst_coverage,
    analyst_export,
    causal_graph,
    causal_model,
    causal_session,
    contrast,
    coverage_export,
    historical_session,
    mechanism_compiler,
    settlement_math,
    unified_pool,
    unified_session,
)
from . import mcp_benchmarks as benchmarks
from . import mcp_guidance as guidance
from .active_forecast import Lookup, Snapshot
from .active_forecast import Request as ActiveRequest
from .api import (
    ArchivedMemoGuidance,
    FullRevenueRevisionCheck,
    RevenueRevisionCheck,
    create_app,
    default_store,
)
from .auto_intake import AutoInput
from .earnings_baseline import ImportBook
from .forecast_translation import Freeze, Translation
from .hypothesis_inputs import NewsInput, OpinionInput
from .hypothesis_route import Allocation as RiskBatch
from .hypothesis_route import Route
from .mcp_state import ConversationState
from .memo_export import printable, workbook
from .observations import Observation
from .schema import (
    ConsensusImport,
    EarningsBranch,
    Event,
    ForecastRegistration,
    ForecastResolution,
    Question,
    ResearchReview,
    Schema,
)

ROOT = Path(__file__).resolve().parents[1]
READ_ONLY = ToolAnnotations(readOnlyHint=True)
ReportID = Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")]
ForecastID = Annotated[str, Field(pattern=r"^[a-f0-9]{24}$")]
MemoID = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
Revision = Annotated[int, Field(ge=1, strict=True)]
GuidanceArchive = Literal["guidance-table", "guidance-ytd"]
ArchivePreset = Literal["v9_equal_recovery", "guidance_tables", "guidance_ytd"]


class AttachmentInput(Schema):
    kind: Literal["file"]
    attachment_id: str
    available_on: date | None = None


class FilingInput(Schema):
    period_end: date
    event_at: AwareDatetime | None = None
    fiscal_label: str | None = None
    source_url: str
    published_at: AwareDatetime
    obtained_at: AwareDatetime
    attachment_id: str


BranchSource = Annotated[NewsInput | OpinionInput | AttachmentInput, Field(discriminator="kind")]


def serial(data):
    return data.model_dump(mode="json", exclude_unset=True)


def revision_path(report_id, revision):
    return f"/reports/{report_id}/revisions/{revision}"


def create_server(store=None, adapter=None, *, inbox=None, jobs=None):
    store = store if store is not None else default_store()
    inbox = Path(inbox or os.getenv("HYPOGEN_INBOX", ROOT / "output/mcp-inbox")).resolve()
    jobs = Path(jobs or os.getenv("HYPOGEN_JOBS", ROOT / "output/mcp-jobs")).resolve()
    state = ConversationState(store, inbox)
    app = create_app(store, adapter)
    mcp = FastMCP("hypogen", instructions=(
        "Hypogen uses saved evidence snapshots. Resolve natural-language references with report_find and tree_get. "
        "Keep report_id, revision and the selected node for followups. Cite saved sources and respect the cutoff. "
        "Do not invent evidence or dates. Inspect capabilities before switching modes or requesting a fresh benchmark."
    ))

    async def request(method, path, *, body=None, params=None, headers=None):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://hypogen.local") as client:
            response = await client.request(method, path, json=body, params=params, headers=headers)
        result = response.json()
        if response.is_error:
            detail = result.get("detail", "研究後端未完成請求。")
            if isinstance(detail, list):
                detail = "；".join(".".join(str(piece) for piece in item["loc"][1:]) + " " + item["msg"]
                                  for item in detail)
            raise ToolError(f"HTTP {response.status_code} {detail}")
        return result

    async def post(tool, request_id, path, body, *, headers=None):
        async def action():
            return await request("POST", path, body=body, headers=headers)

        return await state.once(tool, request_id, {"path": path, "body": body}, action)

    @mcp.tool(annotations=READ_ONLY)
    async def capabilities() -> dict[str, Any]:
        """Read the effective model, supported workflows, source inbox, and benchmark presets."""
        engine = await request("GET", "/workbench/config")
        return {"engine": engine, "database": str(store.path.resolve()), "inbox": str(inbox),
                "attachments_max_bytes": 2_097_152,
                "analyst_note_focus": ["event", "earnings", "supply"],
                "analyst_coverage_modes": ["live", "historical_replay", "example"],
                "search_modes": ["off", "historical_replay", "live"] if engine["mode"] == "codex" else ["off"],
                "branch_modes": ["followup", "fanout", "custom"] if engine["mode"] != "fixture" else [],
                "question_suggestions": engine["mode"] != "fixture",
                "guidance_modes": {"report": ["quotes"] + (["filing"] if engine["mode"] != "fixture" else []),
                                   "archived": ["extract", "astra"] + (["veto"] if (ROOT / "output/guidance-veto-comparison/dev-replay.json").is_file() else [])},
                "benchmark_archives": list(benchmarks.ARCHIVES), "benchmark_fresh": ["v9_equal_recovery"]}

    @mcp.tool()
    def attachment_add(filename: str) -> dict[str, Any]:
        """Register one user-supplied file staged in the local inbox, without putting its bytes in the conversation."""
        return state.attach(filename)

    @mcp.tool(annotations=READ_ONLY)
    async def report_find(query: str = "", limit: int = 10) -> dict[str, Any]:
        """Find the latest revision of each saved report by issuer, ticker, or event keywords."""
        return await request("GET", "/reports", params={"query": query, "limit": limit})

    @mcp.tool(annotations=READ_ONLY)
    async def report_get(report_id: ReportID, revision: Revision,
                         view: Literal["research", "full"] = "research") -> dict[str, Any]:
        """Open a specific report. Research view includes its hypotheses, linkages, and original evidence."""
        result = await request("GET", revision_path(report_id, revision))
        if view == "full":
            return result
        fields = ("report_id", "revision", "parent_revision", "adapter", "target", "event_text", "as_of", "horizon", "claims",
                  "hypotheses", "hypothesis_shortlist", "forecast_translation", "stance_cases", "competition", "auto_questions", "supply_research", "assessment", "business_linkages",
                  "business_linkage_gap", "evidence", "world_memory")
        return {name: result[name] for name in fields if name in result}

    @mcp.tool()
    async def report_create(event: Event, request_id: str,
                            generation: Literal["v12", "v16", "v17", "v18", "v19", "v20"] | None = None) -> dict[str, Any]:
        """Generate research. Opt in with world_memory=local or replay for prior leads. Keep request_id stable across retries."""
        path = "/events" if generation is None else f"/events?generation={generation}"
        result = await post("report_create", request_id, path, serial(event))
        return result | {"report": await report_get(result["report_id"], result["revision"])}

    @mcp.tool()
    async def report_auto(payload: AutoInput, request_id: str,
                          generation: Literal["v18", "v19", "v20"] | None = None) -> dict[str, Any]:
        """V18 to V20. Analyze pasted text, an allowed HTTPS URL or text PDF. world_memory defaults to off. local uses prior recorded research, replay also permits historical reconstruction. Only fixed memory hints enter internal question generation. The report returned to this client includes local leads."""
        path = "/events/auto" if generation is None else f"/events/auto?generation={generation}"
        result = await post("report_auto", request_id, path, serial(payload))
        return result | {"report": await report_get(result["report_id"], result["revision"])}

    @mcp.tool(annotations=READ_ONLY)
    async def report_observations(report_id: ReportID, revision: Revision) -> dict[str, Any]:
        """List V17 tests, deadlines and separately recorded metric observations."""
        return await request("GET", revision_path(report_id, revision) + "/observations")

    @mcp.tool()
    async def report_observe(report_id: ReportID, revision: Revision, observation: Observation,
                             request_id: str) -> dict[str, Any]:
        """Lock an analyst-supplied reading against a V17 metric. Cannot overwrite a previous value."""
        return await post("report_observe", request_id, revision_path(report_id, revision) + "/observations",
                          serial(observation))

    @mcp.tool()
    async def report_ask(report_id: ReportID, question: Question, request_id: str) -> dict[str, Any]:
        """Ask an existing report or recalculate its lots; use evidence_search=off to freeze its evidence."""
        result = await post("report_ask", request_id, f"/reports/{report_id}/questions", serial(question))
        revision = result.get("child_revision") or question.parent_revision
        report = await request("GET", revision_path(report_id, revision))
        references = set(result.get("evidence_ids", []))
        return {"report_id": report_id, "revision": revision, **result,
                "citations": [row for row in report["evidence"] if row["id"] in references]}

    @mcp.tool(annotations=READ_ONLY)
    async def tree_get(report_id: ReportID, revision: Revision) -> dict[str, Any]:
        """List saved hypotheses and branch nodes for this exact report revision."""
        result = await request("GET", revision_path(report_id, revision) + "/hypothesis-tree")
        return {"report_id": report_id, "revision": revision, **result}

    @mcp.tool(annotations=READ_ONLY)
    async def tree_suggest(report_id: ReportID, revision: Revision, parent_id: str) -> dict[str, Any]:
        """Suggest a next research question and what observations would change each competing explanation."""
        path = revision_path(report_id, revision) + "/hypothesis-tree/suggestion"
        return await request("POST", path, body={"parent_id": parent_id})

    @mcp.tool()
    async def tree_branch(report_id: ReportID, revision: Revision, parent_id: str,
                          mode: Literal["followup", "fanout", "custom"], request_id: str,
                          question: str = "", stance: str | None = None,
                          inputs: Annotated[list[BranchSource], Field(max_length=6)] | None = None) -> dict[str, Any]:
        """Expand one node; optionally use news, attachment IDs, or analyst opinions as branch inputs."""
        body = {"parent_id": parent_id, "mode": mode, "question": question, "stance": stance,
                "inputs": [state.branch_file(item.attachment_id, item.available_on)
                           if isinstance(item, AttachmentInput) else serial(item) for item in (inputs or [])]}
        path = revision_path(report_id, revision)

        result = await post("tree_branch", request_id, path + "/hypothesis-tree", body)
        report = await request("GET", path)
        references = {ref for node in result["nodes"] for ref in (node.get("case") or {}).get("evidence_ids", [])}
        citations = [row for row in report["evidence"] if row["id"] in references]
        if any(ref.startswith("input:") for ref in references):
            tree = await tree_get(report_id, revision)
            citations.extend(row for node in tree["nodes"] for row in node.get("inputs", [])
                             if row["id"] in references and row["status"] == "usable")
        children = [node["id"] for node in result["nodes"] if node.get("kind") == "hypothesis"]
        return {"report_id": report_id, "revision": revision, "parent_id": parent_id, "as_of": report["as_of"],
                **result, "hypothesis_node_ids": children, "citations": citations}

    @mcp.tool()
    async def guidance_check(report_id: ReportID, revision: Revision, request_id: str,
                             quotes: RevenueRevisionCheck | None = None, filing: FilingInput | None = None) -> dict[str, Any]:
        """Check remaining revenue versus the saved estimate, using source quotations or a complete archived HTML file."""
        if (quotes is None) == (filing is None):
            raise ToolError("請提供 quotes 或 filing 其中一種。")
        path = revision_path(report_id, revision) + "/earnings/"
        try:
            if filing:
                path += "full-revision-check"
                data = serial(filing)
                attachment_id = data.pop("attachment_id")
                model = FullRevenueRevisionCheck.model_validate(data | {"html": state.attachment_text(attachment_id)})
            else:
                path += "revision-check"
                model = quotes
        except ValidationError as exc:
            raise ToolError("公告日期、網址或 HTML 不符合完整公告的輸入格式。") from exc
        return await post("guidance_check", request_id, path, serial(model))

    @mcp.tool(annotations=READ_ONLY)
    def guidance_cases(query: str = "") -> dict[str, Any]:
        """List the sealed cross-announcement guidance cases by ticker, company, or case ID."""
        needle = query.strip().casefold()
        return {"cases": [row for row in guidance.case_index()
                          if any(needle in row[key].casefold() for key in ("issuer", "ticker", "case_id"))]}

    @mcp.tool(annotations=READ_ONLY)
    def guidance_replay(archive: GuidanceArchive, case_id: str,
                        strategy: Literal["extract", "astra", "veto"] = "extract") -> dict[str, Any]:
        """Recheck a sealed cross-announcement case using archived replies, with no fresh model calls."""
        return guidance.check_archive(archive, case_id, strategy)

    @mcp.tool(annotations=READ_ONLY)
    async def earnings_get(report_id: ReportID, revision: Revision) -> dict[str, Any]:
        """Read the saved forecasts, financial branches, resolutions and reviews for this report revision."""
        return await request("GET", revision_path(report_id, revision) + "/earnings")

    @mcp.tool()
    async def analyst_note_create(report_id: ReportID, revision: Revision, request_id: str,
                                  focus: Literal["event", "earnings", "supply"] = "event") -> dict[str, Any]:
        """Build a local analyst draft from a fixed revision. No additional model request or publication."""
        path = revision_path(report_id, revision) + "/analyst-notes"
        token = os.getenv("RESEARCH_MEMO_AUTHOR_TOKEN")
        entry = await post("analyst_note_create", request_id, path, {"focus": focus, "use_model": False},
                           headers={"Authorization": "Bearer " + token} if token else None)
        return {"memo_id": entry["memo_id"], "headline": entry["memo"]["headline"],
                "focus": entry["memo"]["focus"], "gaps": entry["memo"]["gaps"]}

    @mcp.tool(annotations=READ_ONLY)
    async def analyst_note_get(report_id: ReportID, revision: Revision, memo_id: MemoID) -> dict[str, Any]:
        """Read a saved analyst note with citations, assumptions, evidence gaps and current signoffs."""
        return await request("GET", revision_path(report_id, revision) + f"/analyst-notes/{memo_id}")

    @mcp.tool()
    async def analyst_note_export(report_id: ReportID, revision: Revision, memo_id: MemoID) -> dict[str, Any]:
        """Write the current review snapshot to a local printable HTML file. Does not publish it."""
        entry = await analyst_note_get(report_id, revision, memo_id)
        directory = ROOT / "output/analyst-notes" / memo_id
        directory.mkdir(parents=True, exist_ok=True)
        html = directory / f"analyst-note-{len(entry['reviews'])}.html"
        html.write_text(analyst_export.document(entry), encoding="utf-8")
        return {"memo_id": memo_id, "status": entry["status"], "html": str(html)}

    def coverage_url(report_id, revision, memo_id):
        return revision_path(report_id, revision) + f"/analyst-notes/{memo_id}/coverage"

    @mcp.tool(annotations=READ_ONLY)
    async def analyst_coverage_get(report_id: ReportID, revision: Revision, memo_id: MemoID,
                                   mode: analyst_coverage.View = "live",
                                   as_of: AwareDatetime | None = None) -> dict[str, Any]:
        """Compare frozen forecasts with subsequent filings visible by cutoff. Example mode only replays ASML."""
        params = {"mode": mode, **({"as_of": as_of.isoformat()} if as_of else {})}
        return await request("GET", coverage_url(report_id, revision, memo_id), params=params)

    @mcp.tool()
    async def analyst_coverage_register(report_id: ReportID, revision: Revision, memo_id: MemoID,
                                         checks: analyst_coverage.Register, request_id: str) -> dict[str, Any]:
        """Register one immutable set of dated hypothesis checks before importing results. Use raw currency units."""
        return await post("analyst_coverage_register", request_id, coverage_url(report_id, revision, memo_id)
                          + "/checks", serial(checks))

    @mcp.tool()
    async def analyst_coverage_import(report_id: ReportID, revision: Revision, memo_id: MemoID,
                                      filing: analyst_coverage.Import, request_id: str) -> dict[str, Any]:
        """Record a sourced quarterly transcription shared across the same issuer and mode. Never invent inputs."""
        result = await post("analyst_coverage_import", request_id, coverage_url(report_id, revision, memo_id)
                            + "/releases", serial(filing))
        return result["receipt"]

    @mcp.tool()
    async def analyst_coverage_receive(filing: analyst_coverage.Import, request_id: str) -> dict[str, Any]:
        """Given a sourced quarterly release, update matching notes and return the latest eligible prior review."""
        return await post("analyst_coverage_receive", request_id, "/analyst-coverage/releases", serial(filing))

    @mcp.tool()
    async def analyst_coverage_export(report_id: ReportID, revision: Revision, memo_id: MemoID,
                                      mode: analyst_coverage.View = "live",
                                      as_of: AwareDatetime | None = None) -> dict[str, Any]:
        """Save a local printable follow-up under its snapshot ID, without changing the analyst note."""
        view = await analyst_coverage_get(report_id, revision, memo_id, mode, as_of)
        directory = ROOT / "output/analyst-coverage" / memo_id
        directory.mkdir(parents=True, exist_ok=True)
        html = directory / (view["snapshot_id"] + ".html")
        html.write_text(coverage_export.document(view), encoding="utf-8")
        return {"memo_id": memo_id, "snapshot_id": view["snapshot_id"], "html": str(html)}

    @mcp.tool()
    async def revision_memo_create(report_id: ReportID, revision: Revision, request_id: str,
                                   period_end: date | None = None, baseline_revision: Revision | None = None,
                                   quotes: RevenueRevisionCheck | None = None, filing: FilingInput | None = None,
                                   cross_page: ArchivedMemoGuidance | None = None) -> dict[str, Any]:
        """Freeze an analyst earnings revision memo with optional validated guidance from a quote or attached HTML."""
        payload = {"period_end": period_end.isoformat() if period_end else None, "baseline_revision": baseline_revision,
                   "quotes": serial(quotes) if quotes else None, "filing": None,
                   "cross_page": serial(cross_page) if cross_page else None}
        if filing:
            data = serial(filing)
            attachment_id = data.pop("attachment_id")
            payload["filing"] = data | {"html": state.attachment_text(attachment_id)}
        path = revision_path(report_id, revision) + "/revision-memos"
        token = os.getenv("RESEARCH_MEMO_AUTHOR_TOKEN")
        return await post("revision_memo_create", request_id, path, payload,
                          headers={"Authorization": "Bearer " + token} if token else None)

    @mcp.tool(annotations=READ_ONLY)
    async def revision_memo_get(report_id: ReportID, revision: Revision, memo_id: MemoID) -> dict[str, Any]:
        """Read a frozen memo, its verified review status, and real versus replay forecast outcomes."""
        path = revision_path(report_id, revision) + f"/revision-memos/{memo_id}"
        return await request("GET", path)

    @mcp.tool()
    async def revision_memo_export(report_id: ReportID, revision: Revision, memo_id: MemoID) -> dict[str, Any]:
        """Save the frozen memo's one-page HTML and editable Excel workbook to the local export folder."""
        memo = (await revision_memo_get(report_id, revision, memo_id))["memo"]
        directory = ROOT / "output/revision-memos" / memo_id
        directory.mkdir(parents=True, exist_ok=True)
        html = directory / "revision-memo.html"
        xlsx = directory / "revision-memo.xlsx"
        html.write_text(printable(memo), encoding="utf-8")
        xlsx.write_bytes(workbook(memo))
        return {"memo_id": memo_id, "html": str(html), "xlsx": str(xlsx)}

    @mcp.tool()
    async def earnings_branch(report_id: ReportID, scenario: EarningsBranch, request_id: str) -> dict[str, Any]:
        """Recalculate defined financial assumptions and save a forecast scenario."""
        return await post("earnings_branch", request_id, f"/reports/{report_id}/earnings/branches", serial(scenario))

    @mcp.tool()
    async def consensus_import(report_id: ReportID, parent_revision: Revision, target: str, provider: str,
                               source_url: str, captured_at: AwareDatetime, purpose: Literal["live", "historical_replay"],
                               attachment_id: str, request_id: str) -> dict[str, Any]:
        """Import a user-provided point-in-time consensus CSV and keep its attribution."""
        try:
            data = ConsensusImport(parent_revision=parent_revision, target=target, provider=provider, source_url=source_url,
                                   captured_at=captured_at, purpose=purpose, csv_text=state.attachment_text(attachment_id))
        except ValidationError as exc:
            raise ToolError("共識的來源、截點或 CSV 不符合匯入格式。") from exc
        return await post("consensus_import", request_id, f"/reports/{report_id}/earnings/consensus", serial(data))

    @mcp.tool(annotations=READ_ONLY)
    async def forecast_history(report_id: ReportID, revision: Revision,
                               inputs: historical_session.Inputs | None = None) -> dict[str, Any]:
        """V26. List SEC estimates or preview direct mechanism observations or a quarterly snapshot."""
        path = revision_path(report_id, revision) + "/forecast-translation/causal/history"
        if inputs is None:
            return await request("GET", path)
        return await request("POST", path + "/preview", body=serial(inputs))

    @mcp.tool()
    async def forecast_history_register(report_id: ReportID, revision: Revision, inputs: historical_session.Freeze,
                                        request_id: str) -> dict[str, Any]:
        """Recompute and freeze a matching V26 preview. Direct estimates enter the V25 causal ledger."""
        path = revision_path(report_id, revision) + "/forecast-translation/causal/history/register"
        return await post("forecast_history_register", request_id, path, serial(inputs))

    @mcp.tool(annotations=READ_ONLY)
    async def forecast_history_verify(report_id: ReportID, revision: Revision, key: MemoID) -> dict[str, Any]:
        """Rebuild a saved direct or SEC estimate from its original inputs and compare the sealed output."""
        path = revision_path(report_id, revision) + f"/forecast-translation/causal/history/{key}/verify"
        return await request("GET", path)

    @mcp.tool()
    async def forecast_history_resolve(report_id: ReportID, revision: Revision, key: MemoID,
                                       snapshot: Snapshot, request_id: str) -> dict[str, Any]:
        """Score one frozen V26 SEC estimate from a later snapshot. Never resolves a product claim."""
        path = revision_path(report_id, revision) + f"/forecast-translation/causal/history/{key}/resolve"
        return await post("forecast_history_resolve", request_id, path, serial(snapshot))

    def unified_path(report_id: str, revision: int) -> str:
        return revision_path(report_id, revision) + "/forecast-translation/unified"

    @mcp.tool(annotations=READ_ONLY)
    async def unified_view(report_id: ReportID, revision: Revision) -> dict[str, Any]:
        """Read the event, bounded proposal pools, decisions and immutable observations."""
        return await request("GET", unified_path(report_id, revision))

    @mcp.tool(annotations=READ_ONLY)
    async def unified_preview(report_id: ReportID, revision: Revision, inputs: unified_session.Start) -> dict[str, Any]:
        """Preview a joint decision under explicit assumptions. No model calls or writes."""
        return await request("POST", unified_path(report_id, revision) + "/preview", body=serial(inputs))

    @mcp.tool(annotations=READ_ONLY)
    async def unified_calibration(report_id: ReportID, revision: Revision) -> dict[str, Any]:
        """Check earlier live, other-issuer observations. No model calls, updates or inferred causal labels."""
        return await request("GET", unified_path(report_id, revision) + "/calibration")

    @mcp.tool()
    async def unified_compile(report_id: ReportID, revision: Revision, request_id: str) -> dict[str, Any]:
        """Ask the configured model once for an event-only formula and save its local checks."""
        return await post("unified_compile", request_id, unified_path(report_id, revision) + "/compiler", {})

    @mcp.tool()
    async def unified_compile_manual(report_id: ReportID, revision: Revision, request_id: str,
                                     program: mechanism_compiler.Program) -> dict[str, Any]:
        """Save an analyst formula without invoking a model. Use exact event quotes. No numeric literals.
        Use SUM, MEAN, PEAK on rows. POS, MIN, MAX, GT and GE operate before or after aggregation.
        Divide only period totals. Use separate symbols for shared rates or amounts bound to source quotes.
        """
        return await post("unified_compile_manual", request_id,
                          unified_path(report_id, revision) + "/compiler/manual", serial(program))

    @mcp.tool(annotations=READ_ONLY)
    async def unified_compile_compute(report_id: ReportID, revision: Revision,
                                      inputs: mechanism_compiler.Calculate) -> dict[str, Any]:
        """Calculate two periods without storing rows. Supply pool_key and formula_id of a saved compiler pool.
        Rows contain unique id and every compiler.fields symbol as strings. Keep shared values the same.
        """
        return await request("POST", unified_path(report_id, revision) + "/compiler/compute", body=serial(inputs))

    @mcp.tool()
    async def unified_settlement(report_id: ReportID, revision: Revision, request_id: str) -> dict[str, Any]:
        """Save a local contract contrast from this event. No model calls. Inspect settlement.fields and terms."""
        return await post("unified_settlement", request_id, unified_path(report_id, revision) + "/settlement", {})

    @mcp.tool(annotations=READ_ONLY)
    async def unified_settlement_compute(report_id: ReportID, revision: Revision,
                                         inputs: settlement_math.Worksheet) -> dict[str, Any]:
        """Recompute without saving. Use formula_id and rows with id plus all settlement.fields as strings.
        Use YYYY-MM for electricity, spaces for series, trial/control for group, yes/no for flags.
        Include zero rows. Only confirm complete after checking scope, periods and comparability.
        """
        return await request("POST", unified_path(report_id, revision) + "/settlement/compute", body=serial(inputs))

    @mcp.tool()
    async def unified_focus(report_id: ReportID, revision: Revision, request_id: str,
                            direct_first: StrictBool = False, verify_quantities: StrictBool = False,
                            retry_invalid: StrictBool = True) -> dict[str, Any]:
        """Save one measurement. Verify quantities locally if requested. For direct only, set direct_first=True and retry_invalid=False."""
        body = {"direct_first": direct_first}
        if not retry_invalid:
            body["retry_invalid"] = False
        if verify_quantities:
            body["verify_quantities"] = True
        return await post("unified_focus", request_id, unified_path(report_id, revision) + "/focus", body)

    @mcp.tool()
    async def unified_adaptive(report_id: ReportID, revision: Revision, inputs: adaptive_selection.Generate,
                               request_id: str) -> dict[str, Any]:
        """Generate a primary and conditionally one challenger. No automatic searches or external questions."""
        return await post("unified_adaptive", request_id, unified_path(report_id, revision) + "/adaptive", serial(inputs))

    @mcp.tool()
    async def unified_generate(report_id: ReportID, revision: Revision, inputs: unified_pool.Generate,
                               request_id: str) -> dict[str, Any]:
        """Generate and save an event-only pool with up to 3–5 model calls, including any comparison."""
        return await post("unified_generate", request_id, unified_path(report_id, revision) + "/generate", serial(inputs))

    @mcp.tool()
    async def unified_start(report_id: ReportID, revision: Revision, inputs: unified_session.Start,
                            request_id: str) -> dict[str, Any]:
        """Freeze reviewed signs, conditional priors, graph, costs, period and deadline."""
        return await post("unified_start", request_id, unified_path(report_id, revision) + "/start", serial(inputs))

    @mcp.tool()
    async def unified_observe(report_id: ReportID, revision: Revision, key: MemoID,
                              inputs: unified_session.Check, request_id: str) -> dict[str, Any]:
        """Record only the requested observation at this version. Outcome and next decision are computed locally."""
        path = unified_path(report_id, revision) + f"/{key}/observe"
        return await post("unified_observe", request_id, path, serial(inputs))

    @mcp.tool(annotations=READ_ONLY)
    async def forecast_contrast(report_id: ReportID, revision: Revision,
                                inputs: contrast.Plan | None = None) -> dict[str, Any]:
        """Read P3 local rival pairs and records, or preview one Plan. No model call or write."""
        path = revision_path(report_id, revision) + "/forecast-translation/contrast"
        if inputs is None:
            return await request("GET", path)
        return await request("POST", path + "/preview", body=serial(inputs))

    @mcp.tool()
    async def forecast_discover(report_id: ReportID, revision: Revision, request_id: str) -> dict[str, Any]:
        """Ask the configured model once using only event text, issuer and horizon. Review before registration."""
        path = revision_path(report_id, revision) + "/forecast-translation/contrast/discover"
        return await post("forecast_discover", request_id, path, {})

    @mcp.tool()
    async def forecast_contrast_generate(report_id: ReportID, revision: Revision, inputs: causal_graph.Generate,
                                         request_id: str) -> dict[str, Any]:
        """Try one optional model call for a signed contrast. Memory and scenario cards stay local. Review before freezing."""
        path = revision_path(report_id, revision) + "/forecast-translation/contrast/generate"
        return await post("forecast_contrast_generate", request_id, path, serial(inputs))

    @mcp.tool()
    async def forecast_contrast_register(report_id: ReportID, revision: Revision, inputs: contrast.Plan,
                                         request_id: str) -> dict[str, Any]:
        """Freeze a reviewed P3 pair, its disclosure history and its deadline for one observation."""
        path = revision_path(report_id, revision) + "/forecast-translation/contrast/register"
        return await post("forecast_contrast_register", request_id, path, serial(inputs))

    @mcp.tool()
    async def forecast_contrast_resolve(report_id: ReportID, revision: Revision, key: MemoID,
                                        inputs: contrast.Observation, request_id: str) -> dict[str, Any]:
        """Settle a P3 contrast once. Missing data also close the record and never support a side."""
        path = revision_path(report_id, revision) + f"/forecast-translation/contrast/{key}/resolve"
        return await post("forecast_contrast_resolve", request_id, path, serial(inputs))

    @mcp.tool(annotations=READ_ONLY)
    async def forecast_causal(report_id: ReportID, revision: Revision,
                              inputs: causal_model.Plan | None = None) -> dict[str, Any]:
        """List V25 cause graphs, baseline choices and frozen records, or preview a plan offline."""
        path = revision_path(report_id, revision) + "/forecast-translation/causal"
        if inputs is None:
            return await request("GET", path)
        return await request("POST", path + "/preview", body=serial(inputs))

    @mcp.tool(annotations=READ_ONLY)
    async def forecast_causal_route(report_id: ReportID, revision: Revision, inputs: Route) -> dict[str, Any]:
        """Select one direct check from card_id, or key + version for a saved plan and evidence audit.
        Budget counts all prior findings including unknowns. No lookup or write."""
        path = revision_path(report_id, revision) + "/forecast-translation/causal/route"
        return await request("POST", path, body=serial(inputs))

    @mcp.tool()
    async def forecast_causal_generate(report_id: ReportID, revision: Revision, inputs: causal_graph.Generate,
                                       request_id: str) -> dict[str, Any]:
        """Try one model decomposition of a single original question. Returns local checks on failure."""
        path = revision_path(report_id, revision) + "/forecast-translation/causal/generate"
        return await post("forecast_causal_generate", request_id, path, serial(inputs))

    @mcp.tool()
    async def forecast_causal_register(report_id: ReportID, revision: Revision, inputs: causal_model.Plan,
                                       request_id: str) -> dict[str, Any]:
        """Freeze a graph and analyst assumptions. Replay unless explicitly live."""
        path = revision_path(report_id, revision) + "/forecast-translation/causal/register"
        return await post("forecast_causal_register", request_id, path, serial(inputs))

    @mcp.tool()
    async def forecast_causal_update(report_id: ReportID, revision: Revision, key: MemoID,
                                     inputs: causal_session.Update, request_id: str) -> dict[str, Any]:
        """Append one sourced finding or distinct EPS outcome using the last record version."""
        path = revision_path(report_id, revision) + f"/forecast-translation/causal/{key}/update"
        return await post("forecast_causal_update", request_id, path, serial(inputs))

    @mcp.tool()
    async def forecast_causal_lookup(report_id: ReportID, revision: Revision, key: MemoID,
                                     inputs: causal_session.Lookup, request_id: str) -> dict[str, Any]:
        """Search public sources once for a node on permitted domains. Never applies evidence automatically."""
        path = revision_path(report_id, revision) + f"/forecast-translation/causal/{key}/lookup"
        return await post("forecast_causal_lookup", request_id, path, serial(inputs))

    @mcp.tool(annotations=READ_ONLY)
    async def forecast_active(report_id: ReportID, revision: Revision,
                              inputs: ActiveRequest | None = None) -> dict[str, Any]:
        """List gaps and checks or simulate a quarterly forecast offline. Choose v22 (one signal), v23, v24 or v27. V24 and V27 start with revenue and accept peers and valuation assumptions. V27 weights three estimates and flags shifts using paid fields. Set adoption to adaptive or half for incremental EPS updates and conditional continuation probabilities. Full adoption is the default."""
        path = revision_path(report_id, revision) + "/forecast-translation/active"
        if inputs is None:
            return await request("GET", path)
        return await request("POST", path + "/preview", body=serial(inputs))

    @mcp.tool(annotations=READ_ONLY)
    async def forecast_active_allocate(report_id: ReportID, revision: Revision,
                                       inputs: RiskBatch) -> dict[str, Any]:
        """Offline batch replay. Read revenue per issuer and share additional_budget follow-ups.
        Optional hypothesis_card_id reserves the first available slot for an original question at the
        report cutoff. hypothesis.route.next is pending manual verification, excluded from SEC reads.
        V27.7 uses reserve (default), gain, risk or seeded random. V27.8 stop allows one extra
        per issuer and adaptive re-ranks after a successful extra for up to two. Both stop when
        gain <= cost_eps (default 0.01 EPS units). V27.9 think_or_ask compares each extra with
        stopping or reweighting the last paid evidence. Set rethink_cost_eps (default 0) for
        the latter. Reweighting uses no extra read and ends that issuer. No report change or network access.
        With think_or_ask, baseline_mode defaults to unchanged. V28 statistical bounds the
        prior-year net margin after the decision. Tagged mode (tagged) also requires a
        matching item in base_filings keyed by issuer. Missing records leave that estimate
        unchanged. Original and scenario EPS are retained in each case's baseline.
        V29 baseline_mode="adaptive" keeps the fraction of the unusual margin supported by
        subsequent pre-event net and operating margins. Read baseline.persistence for the
        source filings, retained share, rationale, and next question when outside the band.
        V30 baseline_mode="seasonal" checks up to five prior years of the same fiscal
        quarter. Optional base_filings can raise the magnitude of the correction once.
        See baseline.seasonality for the dated comparisons, operating bridge, component
        and next question. season_only_eps and tag_floor_eps isolate the two steps.
        Set compare_reuse=true in V28, V29 or V30 for a no_extra estimate from the initial
        fallback with the same correction. Its effect_eps is final minus no_extra EPS.
        V31 acquisition_guard="downside" prices the worst fifth of incremental historical
        harm before a read and re-ranks fields. Use "veto" to test only the original winner,
        or "off" (default) for prior behavior. Requires think_or_ask and works independently
        of baseline_mode. See guard_checks, candidates[].downside and steps[].next_candidates.
        V32 acquisition_guard="calibrated" estimates one more read against the current
        stop/rethink alternative using completed, strictly earlier filings of other issuers.
        No V31 penalty is stacked. candidates[].calibration shows value_eps before read
        cost, raw_eps, evidence count, band and latest_filed. Below 12 issuers use zero.
        V33 acquisition_guard="multistep" adds credit_eps for the option to buy a
        second field to the immediate calibration.value_eps. It holds one slot
        for that issuer and releases it if the updated V32 bid fails. The future
        read price is already in the credit. With under two slots use V32 alone.
        See continuation, total_value_eps, v32_rank and steps[].next_candidates.
        With think_or_ask set audit_order=true for a post-decision sensitivity
        check on two successfully paid fields. cases[].order_audit shows
        forward, reverse and symmetric EPS without extra reads or policy changes.
        An optional historical cutoff must be at or before the report timestamp.
        """
        path = revision_path(report_id, revision) + "/forecast-translation/active/allocate"
        return await request("POST", path, body=serial(inputs))

    @mcp.tool()
    async def forecast_active_lookup(report_id: ReportID, revision: Revision, inputs: Lookup,
                                     request_id: str) -> dict[str, Any]:
        """Explicitly search one public gap on the live event's allowed domains. No report changes."""
        path = revision_path(report_id, revision) + "/forecast-translation/active/lookup"
        return await post("forecast_active_lookup", request_id, path, serial(inputs))

    @mcp.tool()
    async def forecast_active_register(report_id: ReportID, revision: Revision, inputs: ActiveRequest,
                                       request_id: str) -> dict[str, Any]:
        """Recompute and freeze a V22, V23, V24 or V27 forecast. Defaults to historical replay."""
        path = revision_path(report_id, revision) + "/forecast-translation/active/register"
        return await post("forecast_active_register", request_id, path, serial(inputs))

    @mcp.tool()
    async def forecast_active_resolve(report_id: ReportID, revision: Revision, key: MemoID, snapshot: Snapshot,
                                      request_id: str) -> dict[str, Any]:
        """Resolve a V22, V23, V24 or V27 forecast with a new, matching SEC quarter snapshot."""
        path = revision_path(report_id, revision) + f"/forecast-translation/active/{key}/resolve"
        return await post("forecast_active_resolve", request_id, path, serial(snapshot))

    @mcp.tool()
    async def forecast_baselines_import(report_id: ReportID, revision: Revision, book: ImportBook,
                                        request_id: str) -> dict[str, Any]:
        """Build a new revision from a replacement set of dated issuer history, guidance and consensus."""
        path = revision_path(report_id, revision) + "/forecast-translation/baselines"
        return await post("forecast_baselines_import", request_id, path, serial(book))

    @mcp.tool(annotations=READ_ONLY)
    async def forecast_translate(report_id: ReportID, revision: Revision,
                                 inputs: Translation | None = None) -> dict[str, Any]:
        """List hypothesis cards or preview a financial bridge with symmetric absolute tolerances."""
        path = revision_path(report_id, revision) + "/forecast-translation"
        if inputs is None:
            return await request("GET", path)
        return await request("POST", path + "/preview", body=serial(inputs))

    @mcp.tool()
    async def forecast_translate_register(report_id: ReportID, revision: Revision, inputs: Freeze) -> dict[str, Any]:
        """Freeze an explicit paired forecast for future comparison via forecast_resolve."""
        path = revision_path(report_id, revision) + "/forecast-translation/register"
        return await request("POST", path, body=serial(inputs))

    @mcp.tool()
    async def forecast_register(report_id: ReportID, revision: Revision, forecast: ForecastRegistration) -> dict[str, Any]:
        """Register a forecast against the saved evidence for a future resolution."""
        return await request("POST", revision_path(report_id, revision) + "/forecasts", body=serial(forecast))

    @mcp.tool()
    async def forecast_resolve(report_id: ReportID, revision: Revision, forecast_id: ForecastID,
                               outcome: ForecastResolution) -> dict[str, Any]:
        """Record the disclosed outcome or the reason a saved forecast cannot be evaluated."""
        path = revision_path(report_id, revision) + f"/forecasts/{forecast_id}/resolve"
        return await request("POST", path, body=serial(outcome))

    @mcp.tool()
    async def review_record(report_id: ReportID, revision: Revision, review: ResearchReview, request_id: str) -> dict[str, Any]:
        """Record an actual analyst's review decision and notes for a specific revision."""
        return await post("review_record", request_id, revision_path(report_id, revision) + "/reviews", serial(review))

    @mcp.tool(annotations=READ_ONLY)
    def benchmark_status(preset: ArchivePreset = "v9_equal_recovery", job_id: str | None = None) -> dict[str, Any]:
        """Read a published comparison, or inspect a live job's ledger progress and result by job ID."""
        return benchmarks.job_status(jobs, job_id) if job_id else benchmarks.archive_status(preset)

    @mcp.tool(annotations=READ_ONLY)
    def benchmark_replay(archive: GuidanceArchive, case_id: str) -> dict[str, Any]:
        """Compare archived Astra answers against a local verifier replay of the exact same sealed case."""
        extract = guidance.check_archive(archive, case_id, "extract")
        astra = guidance.check_archive(archive, case_id, "astra")
        return {"case_id": case_id, "model_calls": 0, "extract": extract, "astra": astra}

    @mcp.tool()
    def benchmark_start(request_id: str, preset: Literal["v9_equal_recovery"] = "v9_equal_recovery",
                        resume: bool = False) -> dict[str, Any]:
        """Start or explicitly resume the sealed four-case V9 recovery preset; request_id is the job ID."""
        return benchmarks.start(jobs, request_id, resume)

    return mcp


def main():
    os.chdir(ROOT)
    create_server().run(transport="stdio")


if __name__ == "__main__":
    main()
