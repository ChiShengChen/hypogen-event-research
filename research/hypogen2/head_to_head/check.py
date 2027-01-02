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
    elif name == "Proofread":
        from research_app.proofread import Proofread as found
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


def number(row, name):
    try:
        return float(row[name] or 0)
    except ValueError:  # "--" stands for a figure that a bank or a mixed group does not have
        return None


def differ(a, b, tolerance): return None not in (a, b) and abs(a - b) > tolerance


def miscopied(table, row):
    """Figures of one row prove each other."""
    get = lambda name: number(row, name)  # noqa: E731
    if table.startswith("t187ap05"):
        for now, before, change in MONTHLY:
            if get(before) and differ(abs(get(now) - get(before)) / abs(get(before)) * 100, abs(get(change)), 1e-4 * max(1, abs(get(change)))):
                return f"{change} does not follow from {now} and {before}"
        if not re.fullmatch(r"1\d{6}", row["出表日期"]) or not re.fullmatch(r"1\d{4}", row["資料年月"]):
            return "出表日期 has 7 digits and 資料年月 has 5, as in 1151217 and 11511"
    elif table.startswith("t187ap03"):
        par = re.search(r"新台幣\s*([\d.]+)", row["普通股每股面額"])
        if par and not get("特別股") and abs(get("已發行普通股數或TDR原股發行股數") * float(par[1]) / get("實收資本額") - 1) > 0.05:
            return "shares times par value is far from 實收資本額"
    elif table.startswith("t187ap06"):
        sales, pretax = get("營業收入"), get("稅前淨利（淨損）")
        if differ(pretax, get("營業利益（損失）") + get("營業外收入及支出"), 2):
            return "稅前淨利 is not 營業利益 plus 營業外收入及支出"
        if differ(get("營業毛利（毛損）淨額"), sales - get("營業成本"), abs(sales) * 0.05):
            return "營業毛利 is far from 營業收入 minus 營業成本"
        if differ(get("本期淨利（淨損）"), pretax - get("所得稅費用（利益）"), abs(pretax) * 0.05 + 2):
            return "本期淨利 is far from 稅前淨利 minus 所得稅"
    if "季別" in row and (row["年度"], row["季別"]) != ("115", "3"):
        return "年度 and 季別 should be 115 and 3"
    return None


def at_odds(code, tables):
    """The three tables with a company's latest report agree with each other."""
    def row(prefix): return next((t[code] for name, t in tables.items() if name.startswith(prefix) and t.get(code)), None)
    full, short, ratios = row("t187ap06"), row("t187ap14"), row("t187ap17")
    if short and ratios and number(short, "營業收入"):
        sales = number(short, "營業收入")
        for amount, ratio in (("營業利益", "營業利益率(%)(營業利益)/(營業收入)"), ("稅後淨利", "稅後純益率(%)(稅後純益)/(營業收入)")):
            if number(short, amount) is not None and differ(number(short, amount) / sales * 100, number(ratios, ratio), 0.02):
                return f"{amount} in the table with 14 does not give {ratio} in the one with 17"
    if full and ratios and number(full, "營業收入") and differ(number(full, "營業毛利（毛損）淨額") / number(full, "營業收入") * 100, number(ratios, "毛利率(%)(營業毛利)/(營業收入)"), 0.02):
        return "the gross margin of the table with 06 is not the one of the table with 17"
    if full and short and differ(number(full, "基本每股盈餘（元）"), number(short, "基本每股盈餘(元)"), 0.001):
        return "基本每股盈餘 differs between the tables with 06 and 14"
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
    return out or [f"{code}: {fault}; look at the tables again" for code in spec["codes"] if (fault := at_odds(code, v))]


def pairs(rows): return isinstance(rows, list) and all(isinstance(e, dict) and set(e) == {"quote", "why"} for e in rows)


def row_problem(r):
    if kind == "votes" and (r.get("winner") not in ("A", "B", "tie") or not r.get("reason")):
        return "each row needs winner (A, B or tie) and a reason"
    if kind == "sized" and any(not isinstance(r.get(k), bool) for k in ("size", "chain", "flip", "against")):
        return "each row needs size, chain, flip and against (true or false)"
    if kind == "pages" and (not isinstance(r.get("opened"), bool) or any(type(r.get(k)) is not int or r[k] < 0 for k in ("confirmed", "unclear")) or not pairs(r.get("wrong"))):
        return "each row needs opened (true or false), confirmed and unclear (numbers), and wrong[{quote,why}]"
    if kind == "audit" and not pairs(r.get("errors")):
        return "each row needs errors[{quote,why}]"
    if kind == "verify" and (r.get("verdict") not in ("material", "minor", "rejected") or not r.get("reason")):
        return "each row needs verdict (material, minor, rejected) and a reason"
    return None


def direct(v):
    """A brief that was asked for directly: every citation needs its source."""
    if not isinstance(v, dict) or set(v) != {"brief", "sources", "unread", "searches", "opens"}:
        return ["the keys must be exactly brief, sources, unread, searches and opens"]
    out = [] if isinstance(v["brief"], str) and len(v["brief"]) > 2000 else ["brief must be the whole text"]
    out += [f"{k} must be a whole number" for k in ("searches", "opens") if type(v[k]) is not int]
    for s in v["sources"]:
        if set(s) != {"id", "url", "published_on", "summary"} or not re.fullmatch(r"E\d+", str(s["id"])) or not str(s["url"]).startswith("http") or not str(s["summary"]).strip():
            out.append("each source needs id (E and a number), url, published_on and summary")
        elif s["published_on"] is not None and not re.fullmatch(r"\d{4}-\d\d-\d\d", str(s["published_on"])):
            out.append(f"{s['id']}: published_on must be YYYY-MM-DD or null")
    if any(set(d) != {"url", "what"} for d in v["unread"]):
        out.append("each unread file needs url and what")
    known, cited = [str(s.get("id")) for s in v["sources"]], set(re.findall(r"E\d+", " ".join(re.findall(r"\[[^\]]*\]", str(v["brief"])))))
    if len(set(known)) != len(known):
        out.append("two sources share an id")
    if not cited or cited - set(known):
        out.append("brief must cite its sources, and these have no entry in sources: " + ", ".join(sorted(cited - set(known))))
    return out


def listed(v):
    if not isinstance(v, list) or sorted(str(r.get("id")) for r in v) != sorted(spec["ids"]):
        return ["need a JSON array with exactly these ids: " + ", ".join(spec["ids"])]
    return [f"{r['id']}: {p}" for r in v if (p := row_problem(r))]


try:
    issues = {"calls": calls, "rounds": rounds, "rows": rows, "direct": direct}.get(kind, listed)(json.load(open(response, encoding="utf-8")))
except Exception as exc:
    issues = [f"{type(exc).__name__}: {str(exc)[:900]}"]
print("OK" if not issues else "FIX: " + "; ".join(dict.fromkeys(issues)))
