"""Format check that agents run on their own answer. check.py KIND RESPONSE.json SPEC.json"""
import json, sys

kind, response, spec = sys.argv[1:]
spec = json.load(open(spec, encoding="utf-8"))
if spec.get("root"):
    sys.path.insert(0, spec["root"])


def schema(name):
    if name == "DeepBrief":
        from research_app.deep_brief import DeepBrief as found
    elif name == "GapPlan":
        from research_app.brief_refine import GapPlan as found
    else:
        from research_app import discovery
        found = getattr(discovery, name)
    return found


def calls(v):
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


def rounds(v):
    if set(v) != set(spec["ids"]):
        return ["top-level keys must be exactly " + ", ".join(spec["ids"])]
    for i, row in v.items():
        if set(row) != {"rounds", "seen_urls"} or len(row["rounds"]) != 3 or not isinstance(row["seen_urls"], list):
            return [f"{i}: need rounds (exactly 3) and seen_urls"]
        for r in row["rounds"]:
            schema("OpenSearchPass").model_validate(r)
    return []


def pairs(rows): return isinstance(rows, list) and all(isinstance(e, dict) and set(e) == {"quote", "why"} for e in rows)


def row_problem(r):
    if kind == "votes" and (r.get("winner") not in ("A", "B", "tie") or not r.get("reason")):
        return "each row needs winner (A, B or tie) and a reason"
    if kind == "asked":
        n = len(r.get("asked") or [])
        if not 1 <= n <= 10 or any(not isinstance(r.get(s), list) or len(set(r[s])) != len(r[s]) or any(x not in range(1, n + 1) for x in r[s]) for s in "AB"):
            return "each row needs asked (1 to 10 items) and lists A and B of item numbers counted from 1, without repeats"
    if kind == "audit" and not pairs(r.get("errors")):
        return "each row needs errors[{quote,why}]"
    if kind == "pages" and (not isinstance(r.get("opened"), bool) or not pairs(r.get("wrong")) or not isinstance(r.get("confirmed"), int) or not isinstance(r.get("unclear"), int)):
        return "each row needs opened (true or false), confirmed and unclear (counts) and wrong[{quote,why}]"
    if kind == "verify" and (r.get("verdict") not in ("material", "minor", "rejected") or not r.get("reason")):
        return "each row needs verdict (material, minor, rejected) and a reason"
    return None


def listed(v):
    if not isinstance(v, list) or sorted(str(r.get("id")) for r in v) != sorted(spec["ids"]):
        return ["need a JSON array with exactly these ids: " + ", ".join(spec["ids"])]
    return [f"{r['id']}: {p}" for r in v if (p := row_problem(r))]


try:
    issues = {"calls": calls, "rounds": rounds}.get(kind, listed)(json.load(open(response, encoding="utf-8")))
except Exception as exc:
    issues = [f"{type(exc).__name__}: {str(exc)[:900]}"]
print("OK" if not issues else "FIX: " + "; ".join(dict.fromkeys(issues)))
