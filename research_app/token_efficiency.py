"""Lossless JSON formatting at the model boundary."""

import json
import os


def configure(identity):
    """Keep the historical cache key when the feature is disabled."""
    value = os.getenv("RESEARCH_TOKEN_EFFICIENCY", "off").strip().lower()
    if value in ("off", "false", "0"):
        return
    if value not in ("on", "true", "1"):
        raise ValueError("RESEARCH_TOKEN_EFFICIENCY must be on or off")
    identity["token_efficiency"] = "compact-v1"


def serialize(value, identity, *, schema=False):
    if identity.get("token_efficiency") == "compact-v1":
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return json.dumps(value, ensure_ascii=schema)
