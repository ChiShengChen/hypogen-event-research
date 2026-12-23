"""Test of the latest report of Taiwanese companies (PROTOCOL.md). Stages: freeze, collect, rows, reports, step (repeat until nothing is pending), judge, verify, summarize."""
from collections import Counter
from pathlib import Path
import importlib.util, re, sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("tw_run", HERE.parent / "tw_open_data" / "run.py")
tw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tw)
opened, tp, base, official = tw.opened, tw.tp, tw.base, tw.official
read, write, dumps, short, response = tw.read, tw.write, tw.dumps, tw.short, tw.response
WORK = Path("/home/claude/bench/tq")
# "current" is main at 70c3c64, checked out next to the work files: git worktree add --detach WORK/main 70c3c64
# This branch keeps the name "figures", as in the runner that this one builds on.
ARMS = {"current": WORK / "main", "figures": opened.REPO}
for module in (tw, opened, tp, tw.undated):
    module.HERE, module.WORK, module.ARMS = HERE, WORK, ARMS
tp.SEED = 20270106
tw.SAME = [*opened.SAME, "discovery", "brief_refine"]  # Everything but the tables and one line of the page.
PER_MARKET = {"L": (official.INCOME, official.SUMMARY, official.MARGINS), "O": (official.SUMMARY, official.MARGINS), "R": (official.INCOME,)}
REPORT_COLUMNS = {
    official.INCOME: ["出表日期", "年度", "季別", "公司代號", "公司名稱", "營業收入", "營業成本", "營業毛利（毛損）淨額", "營業費用", "營業利益（損失）", "營業外收入及支出", "稅前淨利（淨損）",
                      "所得稅費用（利益）", "本期淨利（淨損）", "淨利（淨損）歸屬於母公司業主", "基本每股盈餘（元）"],
    official.SUMMARY: ["出表日期", "年度", "季別", "公司代號", "公司名稱", "產業別", "基本每股盈餘(元)", "普通股每股面額", "營業收入", "營業利益", "營業外收入及支出", "稅後淨利"],
    official.MARGINS: ["出表日期", "年度", "季別", "公司代號", "公司名稱", "營業收入(百萬元)", "毛利率(%)(營業毛利)/(營業收入)", "營業利益率(%)(營業利益)/(營業收入)", "稅前純益率(%)(稅前純益)/(營業收入)",
                       "稅後純益率(%)(稅後純益)/(營業收入)"]}
assert all(set(official.COLUMNS[form]) <= {official._column(name) for name in columns} for form, columns in REPORT_COLUMNS.items())
REPORTS = ("Copy rows from public data tables of Taiwanese companies. Nothing else is asked, and nothing may be worked out or guessed.\n\n"
           "The tables are at " + official.SITE + "NAME.csv. Use only WebFetch, on exactly these addresses. A table is served in parts of 100,000 characters: call the same address "
           "with offset 100000, 200000 and so on for the later parts. Rows are sorted by 公司代號, the stock code, so ask each part first for its lowest and highest code. "
           "Tables with 06 have up to 290,000 characters, those with 14 up to 150,000, those with 17 up to 100,000.\n\n"
           "In the prompt of each call name the codes and the columns you want, and ask for every value exactly as it stands in the file, as JSON with the column names as keys. An empty value is \"\" "
           "and \"--\" stays \"--\". Later parts have no header line, so give the order of the columns with them. Tables with 14 and 17 have exactly the columns listed below, in that order. "
           "The full order of those with 06 is: 出表日期, 年度, 季別, 公司代號, 公司名稱, 營業收入, 營業成本, 原始認列生物資產及農產品之利益（損失）, 生物資產當期公允價值減出售成本之變動利益（損失）, "
           "營業毛利（毛損）, 未實現銷貨（損）益, 已實現銷貨（損）益, 營業毛利（毛損）淨額, 營業費用, 其他收益及費損淨額, 營業利益（損失）, 營業外收入及支出, 稅前淨利（淨損）, 所得稅費用（利益）, "
           "繼續營業單位本期淨利（淨損）, 停業單位損益, 合併前非屬共同控制股權損益, 本期淨利（淨損）, 其他綜合損益（淨額）, 合併前非屬共同控制股權綜合損益淨額, 本期綜合損益總額, "
           "淨利（淨損）歸屬於母公司業主, 淨利（淨損）歸屬於共同控制下前手權益, 淨利（淨損）歸屬於非控制權益, 綜合損益總額歸屬於母公司業主, 綜合損益總額歸屬於共同控制下前手權益, "
           "綜合損益總額歸屬於非控制權益, 基本每股盈餘（元）.\n\n"
           "Banks, insurers and mixed groups are missing from the tables with 06 and 17. Give null for a code that is not in a table.\n")
tw.SIZED = ("你是獨立查核員。每件有一則公司公告和一份深度假說。只就正文回答三個是非題，不評論好壞，也不查證數字。\n"
            "「公司」指公告公司，或任何一家會受這件事影響的上市、上櫃或興櫃公司。「實際」指正文附了證據編號 [E…]，或由附編號的數字算出；標成假設、背景或待查的都不算。\n"
            "margin：有沒有寫出公司 2026 年第三季、前三季或更近期間的實際毛利率、營業利益率或淨利率？\n"
            "profit：有沒有用公司實際的毛利率、營業利益率、淨利率或費用，把這件事的金額、營收或成本換算成毛利或獲利的金額？\n"
            "base：有沒有把這件事對獲利或每股盈餘的影響，和公司實際的獲利或每股盈餘相比，寫出比例或倍數？\n"
            '只輸出 JSON 陣列，每件 {"id":"...","margin":true,"profit":false,"base":false}。\n')
tw.PASSAGES = tw.undated.swap(tw.PASSAGES, ("公司的營收、股數或每股換算和 official 不合，也是錯；", "公司的營收、毛利率、獲利、每股盈餘、股數或每股換算和 official 不合，也是錯；季別 3 的損益表是年初到 9 月底的累計數，寫成單季也是錯；"))
tw.SIZES = re.compile(r"毛利|營業利益|營益率|營業淨利|淨利|獲利|盈餘|稅前|稅後|虧損|EPS", re.I)
old_snap = tw.snap


def snap():
    more = [HERE.parent / "tw_open_data" / name for name in ("run.py", "arm.py")]
    main = ARMS["current"] / "research_app" / "tw_open_data.py"
    return old_snap() | {str(p.relative_to(opened.REPO)): tp.sha(p) for p in more} | {"current:research_app/tw_open_data.py": tp.sha(main)}


def tables():
    out = {}
    for name in tw.files("rows") + tw.files("reports"):
        for table, rows in response(name).items():
            out.setdefault(table, {}).update({code: row for code, row in rows.items() if row})
    return out


tw.tables = tables
for module in (tw, opened, tp):
    module.snap = snap


def reports():
    """The latest report of every company, from the tables of the market where ``rows`` found it."""
    tp.frozen()
    names, found = tw.files("reports"), tables()
    for market, forms in PER_MARKET.items():
        listed = sorted(found.get(official.PROFILE.format(market).removesuffix(".csv"), {}))
        for group in tp.halves(listed, 12) if listed else []:
            wanted = {official._address(form, market).removeprefix(official.SITE).removesuffix(".csv"): REPORT_COLUMNS[form] for form in forms}
            names.append("q" + short("reports", len(names), market, *group))
            opened.emit(names[-1], REPORTS + f"\nCodes wanted: {', '.join(group)}\n\nWrite one JSON object with a key for each table. Its value has a key for each code, and that value is the row, every value a string:\n"
                        + "\n".join(f"- {table} with exactly the columns {', '.join(columns)}" for table, columns in wanted.items()), "rows", {"tables": wanted, "codes": group}, web=True)
    write(HERE / "reports_files.json", names)


def summarize():
    tp.frozen()
    private, made, keys = read(HERE / "private.json"), read(HERE / "briefs.json"), ("margin", "profit", "base")
    votes = [{r["id"]: ("tie" if r["winner"] == "tie" else tw.sides(private["first"][r["id"]], rep)["AB".index(r["winner"])], r["reason"])
              for f in private["judge"][str(rep)] for r in response(f)} for rep in range(2)]
    pairs = {i: {"outcome": "same brief"} if i not in votes[0] else
             {"outcome": votes[0][i][0] if votes[0][i][0] == votes[1][i][0] != "tie" else "undecided", "votes": [v[i] for v in votes]} for i in private["first"]}
    said = [{r["id"]: r for f in private["sized"][str(rep)] for r in response(f)} for rep in range(2)]
    verdicts = {r["id"]: r for f in private["verify"] for r in response(f)}
    out = {"preference": {"total": dict(Counter(e["outcome"] for e in pairs.values())), "events": pairs}, "arms": {},
           "sized": {n: b | {k: [s[n][k] for s in said] for k in keys} for n, b in private["brief"].items()},
           "claims": {c: {**x, **private["brief"][private["passages"][x["passage"]]["in"]], "verdict": verdicts[c]["verdict"], "reason": verdicts[c]["reason"]} for c, x in private["claims"].items()}}
    for arm in ARMS:
        rows, sized = [made[i][arm] for i in made], [s for s in out["sized"].values() if s["arm"] == arm]
        mine = {p for p, x in private["passages"].items() if private["brief"][x["in"]]["arm"] == arm}
        errors = {v: {c["passage"] for c in out["claims"].values() if c["arm"] == arm and c["verdict"] == v} for v in ("material", "minor")}
        given = [{d["id"] for d in row["evidence"] if re.search(r"t187ap(06|14)_", d["source"])} for row in rows]
        out["arms"][arm] = {
            "briefs": len(rows), "report_paragraphs": sum(map(len, given)), "briefs_that_cite_one": sum(any(f"[{d}]" in row["text"] for d in ids) for row, ids in zip(rows, given)),
            "estimates": sum(len(row["final"]["brief"]["estimates"]) for row in rows),
            "estimates_on_a_report": sum(any(d["evidence_id"] in ids for d in e["disclosed"]) for row, ids in zip(rows, given) for e in row["final"]["brief"]["estimates"]),
            **{f"both_say_{k}": sum(all(s[k]) for s in sized) for k in keys}, "both_say_margin_and_base": sum(all(s["margin"] + s["base"]) for s in sized),
            "readers_disagree": sum(s[k][0] != s[k][1] for s in sized for k in keys),
            "passages": len(mine), "passages_with_material_error": len(errors["material"]), "passages_with_minor_error_only": len(errors["minor"] - errors["material"]),
            "questions": dict(Counter(q["status"] for row in rows for q in row["final"]["refinement"]["questions"])),
            "characters": round(sum(len(row["text"]) for row in rows) / len(rows)), "calls": 3 * len(rows) + sum(sum(row["calls"].values()) for row in rows)}
        print(arm, out["arms"][arm])
    old, new, wins = out["arms"]["current"], out["arms"]["figures"], out["preference"]["total"]
    out["rule"] = {"1 actual margin and effect against actual profit in at least four more briefs": new["both_say_margin_and_base"] >= old["both_say_margin_and_base"] + 4,
                   "2 at most one more event lost than won": wins.get("current", 0) - wins.get("figures", 0) <= 1,
                   "3 at most two more passages with a material error": new["passages_with_material_error"] <= old["passages_with_material_error"] + 2}
    print(out["preference"]["total"], out["rule"], sep="\n")
    write(HERE / "summary.json", out)


if __name__ == "__main__":
    {f.__name__: f for f in (tw.freeze, tw.collect, tw.rows, reports, opened.step, tw.judge, opened.verify, summarize)}[sys.argv[1]]()
