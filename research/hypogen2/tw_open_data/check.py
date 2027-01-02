"""Format check that agents run on their own answer. check.py KIND RESPONSE.json SPEC.json"""
import json, re, sys

kind, response, spec = sys.argv[1:]
spec = json.load(open(spec, encoding="utf-8"))
if spec.get("root"):
    sys.path.insert(0, spec["root"])
MONTHLY = [("營業收入-當月營收", "營業收入-上月營收", "營業收入-上月比較增減(%)"), ("營業收入-當月營收", "營業收入-去年當月營收", "營業收入-去年同月增減(%)"),
           ("累計營業收入-當月累計營收", "累計營業收入-去年累計營收", "累計營業收入-前期比較增減(%)")]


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
            schema("FirstSearchPass").model_validate(r)
    return []


def miscopied(table, row):
    """The percentages printed in the table prove the revenue, the paid-in capital proves the shares."""
    def number(name): return float(row[name] or 0)
    if "05" in table:
        for now, before, change in MONTHLY:
            if number(before) and abs(abs(number(now) - number(before)) / abs(number(before)) * 100 - abs(number(change))) > 1e-4 * max(1, abs(number(change))):
                return f"{change} does not follow from {now} and {before}"
        if not re.fullmatch(r"1\d{6}", row["出表日期"]) or not re.fullmatch(r"1\d{4}", row["資料年月"]):
            return "出表日期 has 7 digits and 資料年月 has 5, as in 1151217 and 11511"
    else:
        par = re.search(r"新台幣\s*([\d.]+)", row["普通股每股面額"])
        if par and not number("特別股") and abs(number("已發行普通股數或TDR原股發行股數") * float(par[1]) / number("實收資本額") - 1) > 0.05:
            return "shares times par value is far from 實收資本額"
    return None


def rows(v):
    if set(v) != set(spec["tables"]) or any(set(v[t]) != set(spec["codes"]) for t in spec["tables"]):
        return ["the keys must be exactly the tables and the codes asked for"]
    out = []
    for name, columns in spec["tables"].items():
        for code, row in v[name].items():
            if row is None:
                continue
            if set(row) != set(columns) or any(not isinstance(x, str) for x in row.values()) or row["公司代號"] != code:
                out.append(f"{name} {code}: needs exactly the columns asked for, every value a string, and 公司代號 must be the code")
            elif fault := miscopied(name, row):
                out.append(f"{name} {code}: {fault}; look at the table again")
    return out


def pairs(rows): return isinstance(rows, list) and all(isinstance(e, dict) and set(e) == {"quote", "why"} for e in rows)


def row_problem(r):
    if kind == "votes" and (r.get("winner") not in ("A", "B", "tie") or not r.get("reason")):
        return "each row needs winner (A, B or tie) and a reason"
    if kind == "sized" and any(not isinstance(r.get(k), bool) for k in ("revenue", "latest", "share")):
        return "each row needs revenue, latest and share (true or false)"
    if kind == "audit" and not pairs(r.get("errors")):
        return "each row needs errors[{quote,why}]"
    if kind == "verify" and (r.get("verdict") not in ("material", "minor", "rejected") or not r.get("reason")):
        return "each row needs verdict (material, minor, rejected) and a reason"
    return None


def listed(v):
    if not isinstance(v, list) or sorted(str(r.get("id")) for r in v) != sorted(spec["ids"]):
        return ["need a JSON array with exactly these ids: " + ", ".join(spec["ids"])]
    return [f"{r['id']}: {p}" for r in v if (p := row_problem(r))]


try:
    issues = {"calls": calls, "rounds": rounds, "rows": rows}.get(kind, listed)(json.load(open(response, encoding="utf-8")))
except Exception as exc:
    issues = [f"{type(exc).__name__}: {str(exc)[:900]}"]
print("OK" if not issues else "FIX: " + "; ".join(dict.fromkeys(issues)))
