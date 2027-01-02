"""Format check that agents run on their own answer. check.py KIND RESPONSE.json SPEC.json"""
import json, sys

kind, response, spec = sys.argv[1:]
spec = json.load(open(spec, encoding="utf-8"))
sys.dont_write_bytecode = True


def problems(v):
    if kind == "calls":
        sys.path.insert(0, spec["root"])
        from research_app.deep_brief import DeepBrief
        from research_app.proofread import Proofread
        {"DeepBrief": DeepBrief, "Proofread": Proofread}[spec["schema"]].model_validate(v)
        return []
    if not isinstance(v, list) or sorted(str(r.get("id")) for r in v) != sorted(spec["ids"]):
        return ["need a JSON array with exactly these ids: " + ", ".join(spec["ids"])]
    out = []
    for r in v:
        if kind == "pairs" and not (r.get("better") in ("A", "B", "tie") and all(type(r.get(k)) is bool for k in ("a_wrong", "b_wrong")) and r.get("reason")):
            out.append("each row needs better (A, B or tie), a_wrong and b_wrong (true or false) and a reason")
        if kind == "audit" and not (isinstance(r.get("errors"), list) and all(set(e) == {"quote", "why"} for e in r["errors"])):
            out.append("each row needs errors[{quote,why}]")
        if kind == "verify" and (r.get("verdict") not in ("material", "minor", "rejected") or not r.get("reason")):
            out.append("each row needs verdict (material, minor, rejected) and a reason")
    return out


try:
    issues = problems(json.load(open(response, encoding="utf-8")))
except Exception as exc:
    issues = [f"{type(exc).__name__}: {str(exc)[:900]}"]
print("OK" if not issues else "FIX: " + "; ".join(dict.fromkeys(issues)))
