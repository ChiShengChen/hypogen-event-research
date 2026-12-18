"""Read-only audit of the original thesis EPS and direct evidence in a causal_session record."""

from collections import Counter

from . import causal_model as model

_MECHANISM = {
    "supported": ("主因獲支持", "每個必要環節都有直接支持。"),
    "competing": ("主因獲支持，另有競爭解釋", "每個必要環節都有直接支持。"),
    "unverified": ("主因待查", "仍有必要環節缺乏明確證據。"),
    "refuted": ("主因遭反證", "至少一個必要環節有明確反證。"),
    "conflicting": ("主因證據衝突", "同一必要環節同時有支持與反證，須先釐清來源差異。"),
}
_RIVAL = {
    "support": "其他解釋獲得直接支持，須與主因分開判讀。",
    "contradict": "已登記的其他解釋有直接反證。",
    "conflicting": "其他解釋的證據互相衝突。",
    "unknown": "其他解釋仍待查證。",
    "mixed": "其他解釋的查證結果不一，請分項檢視。",
}


def _snapshot(entry, events, state, score):
    # Only full-credibility findings can decide a node. Use the model's stored status,
    # keeping even unknown or discounted observations traceable to their event versions.
    roles = {n["id"]: n["role"] for n in entry["plan"]["graph"]["nodes"]}
    evidence = {key: [] for key in roles}
    versions = (event["version"] + 1 for event in events if event.get("finding"))
    for version, step in zip(versions, state["steps"], strict=True):
        evidence[step["node_id"]].append(
            {"version": version, "judgment": step["judgment"], "credibility": step.get("credibility", 1.0)}
        )
    nodes = [
        {"id": n["id"], "role": roles[n["id"]], "status": n["status"], "evidence": evidence[n["id"]]}
        for n in state["nodes"]
    ]
    counts = Counter(n["status"] for n in nodes)
    coverage = {
        "total": len(nodes),
        "decided": counts["support"] + counts["contradict"],
        **{k: counts[k] for k in ("support", "contradict", "conflicting", "unknown")},
    }
    alternatives = {n["status"] for n in nodes if n["role"] == "alternative"}
    rival = next(iter(alternatives)) if len(alternatives) == 1 else "mixed"
    mechanism = score["mechanism"] if score else state["mechanism"]
    label, explanation = _MECHANISM[mechanism]
    if mechanism == "competing" and rival == "support":
        explanation += "其他解釋也有直接支持，可能與主因並存。"
    else:
        explanation += _RIVAL[rival]
    eps = {
        "predicted": entry["frozen"]["scenarios"]["thesis"]["eps"]["revised"],
        "tolerance": entry["plan"]["tolerance"],
        "actual": None,
        "error": None,
        "hit": None,
    }
    if score is None:
        status = "pending_eps"
        label = "等待 EPS 實績 · " + label
        explanation += "實績尚未登記，無法計算預測誤差。"
    else:
        eps.update(actual=score["actual"], **score["thesis"])
        if eps["hit"]:
            status = "eps_hit_" + mechanism
            label = "EPS 命中 · " + label
            explanation += "主情境的 EPS 落在容差內，命中本身不能證實主因。"
        else:
            status = "eps_miss_" + mechanism
            label = "EPS 未命中 · " + label
            explanation += "主情境的 EPS 超出容差，僅憑差額無法判定誤差來源。"
    return {
        "version": len(events),
        "status": status,
        "label": label,
        "explanation": explanation,
        "mechanism": mechanism,
        "rival": rival,
        "coverage": coverage,
        "eps": eps,
        "nodes": nodes,
    }


def audit(entry):
    """Compare the latest evidence with what was on file when EPS was recorded.

    Resolution is the actual event in append order, even for historical replays.
    A later addition with an earlier publication date cannot enter that snapshot.
    """
    events = entry["events"]
    current = _snapshot(entry, events, entry["current"], entry["score"])
    resolution = None
    if entry["score_at_resolution"] is not None:
        end = next(i + 1 for i, e in enumerate(events) if e.get("actual"))
        prefix = events[:end]
        state = entry["current"]
        if end < len(events):
            # The ledger stores the old score but not the full per-node state.
            plan = model.Plan.model_validate(entry["plan"])
            findings = [model.Finding.model_validate(e["finding"]) for e in prefix[:-1]]
            state = model.evaluate(plan, findings) if findings else entry["frozen"]
        resolution = _snapshot(entry, prefix, state, entry["score_at_resolution"])
    return dict(current, at_resolution=resolution)
