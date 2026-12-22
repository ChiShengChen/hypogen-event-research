"""Format check that agents run on their own answer. check.py KIND RESPONSE.json SPEC.json"""
import json, sys
sys.path.insert(0, "/home/claude/hypogen-event-research")
from research_app.deep_brief import DeepBrief
from research_app.discovery import SearchPass


def problems(kind, v, spec):
    if kind == "brief":
        DeepBrief.model_validate(v)
        return []
    if kind == "rounds":
        if set(v) != {"rounds", "seen_urls"} or len(v["rounds"]) != 3 or not isinstance(v["seen_urls"], list):
            return ["need rounds (exactly 3) and seen_urls"]
        for r in v["rounds"]:
            SearchPass.model_validate(r)
        return []
    if not isinstance(v, list) or sorted(str(r.get("id")) for r in v) != sorted(spec):
        return ["need a JSON array with exactly these ids: " + ", ".join(spec)]
    out = []
    for r in v:
        if kind == "votes" and (r.get("winner") not in ("A", "B", "tie") or not r.get("reason")):
            out.append("each row needs winner A, B or tie, and a reason")
        if kind == "audit" and not (isinstance(r.get("errors"), list) and all(set(e) == {"quote", "why"} for e in r["errors"])):
            out.append("each row needs errors[{quote,why}]")
        if kind == "verify" and (r.get("verdict") not in ("material", "minor", "rejected") or not r.get("reason")):
            out.append("each row needs verdict (material, minor, rejected) and a reason")
    return out


if __name__ == "__main__":
    try:
        issues = problems(sys.argv[1], json.load(open(sys.argv[2], encoding="utf-8")), json.load(open(sys.argv[3], encoding="utf-8")))
    except Exception as exc:
        issues = [f"{type(exc).__name__}: {str(exc)[:900]}"]
    print("OK" if not issues else "FIX: " + "; ".join(dict.fromkeys(issues)))
