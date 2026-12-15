"""Model-boundary formatting and per-report usage receipts."""

from copy import copy
from hashlib import sha256
import json
from math import isfinite
import os


V2 = "evidence-v2"
V3 = "stance-v3"
V4 = "adaptive-v4"
V5 = "marginal-v5"
V6 = "allocation-v6"
V7 = "learned-v7"
PACKED = (V2, V3, V4, V5, V6, V7)
PROFILES = {"off": None, "false": None, "0": None,
            "on": "compact-v1", "true": "compact-v1", "1": "compact-v1",
            "v2": V2, "v3": V3, "v4": V4, "v5": V5, "v6": V6, "v7": V7}


def configure(identity):
    """Keep the historical cache key when the feature is disabled."""
    value = os.getenv("RESEARCH_TOKEN_EFFICIENCY", "off").strip().lower()
    if value not in PROFILES:
        raise ValueError("RESEARCH_TOKEN_EFFICIENCY must be off, on, v2, v3, v4, v5, v6 or v7")
    if value == "v5":
        price = int(os.getenv("RESEARCH_TOKEN_VALUE_CHARS", "160"))
        if not 0 <= price <= 1000000:
            raise ValueError("RESEARCH_TOKEN_VALUE_CHARS must be between 0 and 1000000")
        identity["token_value_chars"] = price
    if value == "v7":
        from .retrieval_weights import WEIGHTS
        cost = float(os.getenv("RESEARCH_TOKEN_COST_PER_100", "0.1"))
        if not isfinite(cost) or cost < 0:
            raise ValueError("RESEARCH_TOKEN_COST_PER_100 must be finite and nonnegative")
        identity.update(token_cost_per_100=cost, token_weights=sha256(repr(WEIGHTS).encode()).hexdigest())
    if value in ("v6", "v7"):
        budget = int(os.getenv("RESEARCH_TOKEN_EXTRA_BUDGET", "128"))
        if budget < 0:
            raise ValueError("RESEARCH_TOKEN_EXTRA_BUDGET must be nonnegative")
        identity["token_extra_budget"] = budget
    if value in ("v4", "v5", "v6", "v7"):
        discount = float(os.getenv("RESEARCH_TOKEN_CACHE_DISCOUNT", "0"))
        risk = int(os.getenv("RESEARCH_TOKEN_OMISSION_CHARS", "32"))
        if not 0 <= discount <= 1:
            raise ValueError("RESEARCH_TOKEN_CACHE_DISCOUNT must be between 0 and 1")
        if risk < 0:
            raise ValueError("RESEARCH_TOKEN_OMISSION_CHARS must be nonnegative")
        identity.update(token_cache_discount=discount, token_omission_chars=risk)
    if PROFILES[value]:
        identity["token_efficiency"] = PROFILES[value]


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def pack_evidence(rows):
    """Factor identical metadata only. Each row keeps its original id, quote and order."""
    fields = ("source", "synthetic", "kind", "text_format", "availability_basis",
              "published_at", "obtained_at")
    if not all(isinstance(row, dict) and "id" in row and "quote" in row for row in rows):
        return rows
    shared = {key: rows[0][key] for key in fields
              if key in rows[0] and all(key in row and row[key] == rows[0][key] for row in rows)}
    documents = {}
    paragraphs = []
    for row in rows:
        item = {key: value for key, value in row.items() if key not in shared}
        doc = item.get("document_id")
        if isinstance(doc, str):
            metadata = {key: item.pop(key) for key in fields if key in item}
            if documents.setdefault(doc, metadata) != metadata:
                return rows  # conflicting timestamps or sources must stay with each row
        paragraphs.append(item)
    packed = {"shared_by_all_paragraphs": shared, "paragraphs": paragraphs}
    if any(documents.values()):
        packed["by_document_id"] = documents
    return packed


def serialize(value, identity, *, schema=False):
    profile = identity.get("token_efficiency")
    if not profile:
        return json.dumps(value, ensure_ascii=schema)
    if profile not in PACKED or schema or not isinstance(value, dict):
        return compact(value)
    # Keep changing stance after all shared fields, even when the caller built it first.
    data = value.copy()
    if "stance" in data:
        data["stance"] = data.pop("stance")
    rows = data.get("evidence")
    if isinstance(rows, list) and len(rows) > 1:
        packed = pack_evidence(rows)
        if packed is not rows and len(compact(packed)) < len(compact(rows)):
            data["evidence"] = packed
    return compact(data)


def cache_options(identity, messages, data):
    """Route sibling stance calls together on the OpenAI endpoint."""
    if (identity.get("token_efficiency") not in PACKED
            or identity.get("base_url") != "https://api.openai.com/v1"
            or not isinstance(data, dict) or "stance" not in data):
        return {}
    common = {key: value for key, value in data.items() if key != "stance"}
    prefix = messages[0]["content"] + serialize(common, identity)
    return {"prompt_cache_key": "hypogen-" + sha256(prefix.encode()).hexdigest()[:40]}


def for_report(adapter):
    if adapter.identity.get("token_efficiency") not in PACKED:
        return adapter
    scoped = copy(adapter)
    scoped.token_receipts = []
    return scoped


def record(adapter, schema, usage):
    receipts = getattr(adapter, "token_receipts", None)
    if receipts is None:
        return
    usage = usage if isinstance(usage, dict) else {}
    details = usage.get("prompt_tokens_details")
    cached = details.get("cached_tokens") if isinstance(details, dict) else None
    counts = {
        "input_tokens": usage.get("input_tokens", usage.get("prompt_tokens")),
        "cached_input_tokens": usage.get("cached_input_tokens", cached),
        "output_tokens": usage.get("output_tokens", usage.get("completion_tokens")),
    }
    receipts.append({"stage": schema.__name__, **{
        key: n if type(n) is int and n >= 0 else None for key, n in counts.items()
    }})
