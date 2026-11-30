"""Capture and replay selections from a fixed business-linkage candidate pool."""

from copy import deepcopy
import json

from pydantic import BaseModel, ConfigDict, Field

from benchmarks.v9_equal import digest, make_request
from research_app.business_linkage import LinkedBusinessHypothesis
from research_app.research import company_key


MAX_TRIALS = 3
MAX_CANDIDATES_PER_TRIAL = 3
MAX_SELECTED = 3
SELECTORS = ("generic_rank", "target_bridge")

COMMON = (
    "Select up to three distinct business-linkage hypotheses from the candidate pool. "
    "Return only candidate_ids in descending priority. Use the supplied candidate IDs and "
    "leave the list empty if no candidate meets the standard. Do not add, edit, or combine hypotheses. "
)
INSTRUCTIONS = {
    "generic_rank": (
        "Prioritize the primary financially consequential transmission. Compare support at both "
        "endpoints, plausible scale, the likelihood of the required conditions, and whether a public "
        "observation can distinguish a competing explanation. Prefer a specific disclosed commitment "
        "or named operating arrangement with a direct financial consequence over a generic synergy, "
        "proxy, or indirect effect. Distinguish a commitment from realized revenue, profit or cash. "
    ),
    "target_bridge": (
        "Check the research objective, the financial endpoint for the target company, the necessary "
        "conditions, and the observable public test for each candidate. Separate disclosed facts from "
        "assumptions and unresolved conditions. A counterparty outcome is supplementary unless a "
        "supported link to the target's finances follows. Prefer a same-scope observable that could "
        "distinguish the mechanism from an alternative. Preserve genuinely testable conditional paths "
        "with a missing scale input. "
    ),
}
CONTEXT_FIELDS = ("target", "event_text", "research_question", "objective", "as_of", "horizon", "evidence")
EVIDENCE_FIELDS = (
    "id", "document_id", "paragraph", "source", "quote", "kind", "text_format", "synthetic",
    "availability_basis", "published_at", "obtained_at", "retrieved_at", "replay_available_at",
)
CANDIDATE_FIELDS = tuple(LinkedBusinessHypothesis.model_fields)


class SelectorReply(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    candidate_ids: list[str] = Field(max_length=MAX_SELECTED)


def build_pool(case_id, trials):
    """Freeze candidate content and source order, preserving unknown trial results."""
    if len(trials) > MAX_TRIALS:
        raise ValueError(f"固定候選池每案最多使用 {MAX_TRIALS} 份原稿。")
    pool = {"case_id": case_id, "trials": [], "candidates": []}
    trial_ids, candidate_ids = set(), set()
    for trial_position, trial in enumerate(trials, 1):
        trial_id = trial["trial_id"]
        if not trial_id or trial_id in trial_ids:
            raise ValueError(f"候選池 trial_id 缺漏或重複：{trial_id!r}")
        trial_ids.add(trial_id)
        admitted = trial["admitted_candidates"]
        pool["trials"].append({
            "trial_id": trial_id,
            "trial_position": trial_position,
            "admitted_count": len(admitted) if admitted is not None else None,
        })
        if admitted is None:
            continue
        if len(admitted) > MAX_CANDIDATES_PER_TRIAL:
            raise ValueError(f"{trial_id} 超過每份原稿的候選上限。")
        for admitted_position, entry in enumerate(admitted, 1):
            candidate_id = entry["candidate_id"]
            if not candidate_id or candidate_id in candidate_ids:
                raise ValueError(f"candidate_id 缺漏或重複：{candidate_id!r}")
            candidate_ids.add(candidate_id)
            if digest(entry["content"]) != entry["content_sha256"]:
                raise ValueError(f"{candidate_id} 的候選內容與內容雜湊不符。")
            if entry["rejection_reasons"]:
                raise ValueError(f"{candidate_id} 已被規則拒絕，不能加入待選池。")
            ordinal = entry["ordinal"]
            if ordinal is not None and (type(ordinal) is not int or not 1 <= ordinal <= MAX_CANDIDATES_PER_TRIAL):
                raise ValueError(f"{candidate_id} 的原稿順位超出範圍。")
            pool["candidates"].append({
                **deepcopy(entry),
                "trial_id": trial_id,
                "trial_position": trial_position,
                "admitted_position": admitted_position,
            })
    return {**pool, "pool_sha256": digest(pool)}


def _check_pool(pool):
    content = {key: value for key, value in pool.items() if key != "pool_sha256"}
    if digest(content) != pool.get("pool_sha256"):
        raise ValueError("候選池內容與封存雜湊不符。")
    if any(digest(row["content"]) != row["content_sha256"] for row in pool["candidates"]):
        raise ValueError("候選內容與封存雜湊不符。")


def select_round_robin(pool):
    """Merge original ranks across trials and keep up to three distinct endpoints."""
    _check_pool(pool)
    ordered = sorted(pool["candidates"], key=lambda entry: (
        entry["ordinal"] or entry["admitted_position"], entry["trial_position"],
    ))
    chosen = {}
    for row in ordered:
        path = row["content"]
        identity = tuple(company_key(path[field]) for field in (
            "origin_business", "affected_company", "affected_business", "metric",
        ))
        chosen.setdefault(identity, row["candidate_id"])
        if len(chosen) == MAX_SELECTED:
            break
    return list(chosen.values())


def _capture_input(pool, context, balance_index):
    candidates = pool["candidates"]
    if candidates:
        offset = balance_index % len(candidates)
        candidates = candidates[offset:] + candidates[:offset]
    aliases = {}
    cards = []
    for row in candidates:
        alias = "H-" + digest([pool["case_id"], row["candidate_id"], row["content_sha256"]])[:24]
        if alias in aliases:
            raise ValueError("候選呈現 ID 發生碰撞。")
        aliases[alias] = row["candidate_id"]
        info = {key: row["content"][key] for key in CANDIDATE_FIELDS if key in row["content"]}
        cards.append({"candidate_id": alias, "hypothesis": info})
    visible_context = {key: context[key] for key in CONTEXT_FIELDS if key in context}
    if "evidence" in visible_context:
        visible_context["evidence"] = [
            {key: span[key] for key in EVIDENCE_FIELDS if key in span}
            for span in visible_context["evidence"]
        ]
    canonical = json.loads(json.dumps({"context": visible_context, "candidates": cards}, sort_keys=True))
    return canonical, aliases


def requests_for(pool, context, *, balance_index=0, model=None, reasoning_effort=None, timeout_seconds=None):
    """Capture requests with identical evidence, candidates and presentation order."""
    _check_pool(pool)
    if type(balance_index) is not int or balance_index < 0:
        raise ValueError("balance_index 須為非負整數。")
    payload, aliases = _capture_input(pool, context, balance_index)
    requests = {}
    for selector in SELECTORS:
        request = make_request(SelectorReply, COMMON + INSTRUCTIONS[selector], payload) | {
            "selector": selector,
            "pool_sha256": pool["pool_sha256"],
            "balance_index": balance_index,
            "input": deepcopy(payload),
            "candidate_id_map": dict(aliases),
            "execution": {
                "model": model, "reasoning_effort": reasoning_effort, "timeout_seconds": timeout_seconds,
            },
        }
        requests[selector] = {**request, "request_sha256": digest(request)}
    return requests


def replay_selection(pool, request, receipt):
    """Validate a receipt with pool_sha256, request_sha256 and response.candidate_ids."""
    _check_pool(pool)
    if not isinstance(receipt, dict) or set(receipt) != {"pool_sha256", "request_sha256", "response"}:
        raise ValueError("選擇回執須包含 pool_sha256、request_sha256 與 response。")
    if request.get("pool_sha256") != pool["pool_sha256"] or receipt["pool_sha256"] != pool["pool_sha256"]:
        raise ValueError("選擇請求、回執與封存候選池不一致。")
    if request.get("selector") not in SELECTORS:
        raise ValueError("找不到封存的選擇方法。")
    try:
        captured = requests_for(
            pool, request["input"]["context"], balance_index=request["balance_index"], **request["execution"]
        )[request["selector"]]
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("無法由封存候選池重建選擇請求。") from exc
    if request != captured or receipt["request_sha256"] != captured["request_sha256"]:
        raise ValueError("選擇請求或回執與封存請求不一致。")
    ids = SelectorReply.model_validate(receipt["response"]).candidate_ids
    if len(set(ids)) != len(ids):
        raise ValueError("選擇回覆含重複候選 ID。")
    aliases = captured["candidate_id_map"]
    if not set(ids) <= aliases.keys():
        raise ValueError("選擇回覆含候選池外的 ID。")
    return [aliases[alias] for alias in ids]
