"""Format check that agents run on their own answer. check.py KIND RESPONSE.json SPEC.json"""
import json, re, sys

kind, response, spec = sys.argv[1:]
spec = json.load(open(spec, encoding="utf-8"))
if spec.get("root"):
    sys.path.insert(0, spec["root"])


def schema(name):
    if name == "DeepBrief":
        from research_app.deep_brief import DeepBrief as found
    elif name == "GapPlan":
        from research_app.brief_refine import GapPlan as found
    elif name == "OpenSearchPass":
        from research_app.discovery import OpenSearchPass as found
    else:
        from research_app.discovery import SearchPass as found
    return found


def problems(v):
    if kind == "calls":
        if not isinstance(v, dict) or set(v) != set(spec["tasks"]):
            return ["top-level keys must be exactly " + ", ".join(spec["tasks"])]
        for name, form in spec["tasks"].items():
            row = v[name]
            if form.endswith("SearchPass"):
                if not isinstance(row.get("seen_urls"), list):
                    return [f"{name}: needs seen_urls, a list"]
                row = {k: x for k, x in row.items() if k != "seen_urls"}
            try:
                schema(form).model_validate(row)
            except Exception as exc:
                return [f"{name}: {str(exc)[:900]}"]
        return []
    if kind == "rounds":
        if set(v) != set(spec["ids"]):
            return ["top-level keys must be exactly " + ", ".join(spec["ids"])]
        for i, row in v.items():
            if set(row) != {"rounds", "seen_urls"} or len(row["rounds"]) != 3 or not isinstance(row["seen_urls"], list):
                return [f"{i}: need rounds (exactly 3) and seen_urls"]
            for r in row["rounds"]:
                schema("OpenSearchPass").model_validate(r)
        return []
    if not isinstance(v, list) or sorted(str(r.get("id")) for r in v) != sorted(spec["ids"]):
        return ["need a JSON array with exactly these ids: " + ", ".join(spec["ids"])]
    out = []
    for r in v:
        if kind == "votes" and (r.get("winner") not in ("A", "B", "tie") or not r.get("reason")):
            out.append("each row needs winner (A, B or tie) and a reason")
        if kind == "votes" and not (isinstance(r.get("decisive"), list) and len(r["decisive"]) <= 3 and all(re.fullmatch(r"[AB]:E\d+", str(x)) for x in r["decisive"])):
            out.append('each row needs decisive, a list of at most three entries such as "A:E7", or an empty list')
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
