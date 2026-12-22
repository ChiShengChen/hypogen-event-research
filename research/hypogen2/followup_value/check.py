"""Format check that agents run on their own answer. check.py KIND RESPONSE.json SPEC.json"""
import json, sys
sys.path.insert(0, "/home/claude/hypogen-event-research")
from research_app.discovery import SearchPass
from research_app.hypothesis_questions import QuestionDraft
from research_app.hypothesis_tree import TreeDraft

SCHEMAS = {"TreeDraft": TreeDraft, "QuestionDraft": QuestionDraft, "SearchPass": SearchPass}


def problems(kind, value, spec):
    if kind == "calls":
        if not isinstance(value, dict) or set(value) != set(spec):
            return ["top-level keys must be exactly " + ", ".join(spec)]
        out = []
        for name, schema in spec.items():
            row = value[name]
            if schema == "SearchPass":
                if not isinstance(row, dict) or not isinstance(row.get("seen_urls"), list):
                    out.append(f"{name}: needs seen_urls, a list")
                    continue
                row = {k: v for k, v in row.items() if k != "seen_urls"}
            try:
                SCHEMAS[schema].model_validate(row)
            except ValueError as exc:
                out.append(f"{name}: {str(exc)[:600]}")
        return out
    if not isinstance(value, list) or sorted(str(r.get("id")) for r in value) != sorted(spec):
        return ["need a JSON array with exactly these ids: " + ", ".join(spec)]
    out = []
    for r in value:
        if kind == "votes" and (r.get("winner") not in ("A", "B", "tie") or not r.get("reason")):
            out.append("each row needs winner A, B or tie, and a reason")
        if kind == "audit" and not (isinstance(r.get("errors"), list) and all(set(e) == {"card", "field", "quote", "why"} for e in r["errors"])):
            out.append("each row needs errors[{card,field,quote,why}]")
        if kind == "change" and (r.get("change") not in ("new", "sharper", "restated", "worse") or not r.get("reason")):
            out.append("each row needs change (new, sharper, restated, worse) and a reason")
        if kind == "claims" and (r.get("status") not in ("supported", "contradicted", "not_found", "unreachable") or "note" not in r):
            out.append("each row needs status and note")
    return out


if __name__ == "__main__":
    try:
        issues = problems(sys.argv[1], json.load(open(sys.argv[2], encoding="utf-8")), json.load(open(sys.argv[3], encoding="utf-8")))
    except Exception as exc:
        issues = [f"{type(exc).__name__}: {exc}"]
    print("OK" if not issues else "FIX: " + "; ".join(dict.fromkeys(issues)))
