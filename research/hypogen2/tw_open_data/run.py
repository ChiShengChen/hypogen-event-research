"""Test of the Taiwanese open data (PROTOCOL.md). Stages: freeze, collect, rows, step (repeat until nothing is pending), judge, verify, summarize."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import importlib.util, random, re, subprocess, sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("opened_run", HERE.parent / "opened" / "run.py")
opened = importlib.util.module_from_spec(spec)
spec.loader.exec_module(opened)
tp, undated, base, native_check = opened.tp, opened.undated, opened.base, opened.native_check
read, write, dumps, short, response = opened.read, opened.write, opened.dumps, opened.short, opened.response
from research_app import tw_open_data as official  # noqa: E402
WORK = Path("/home/claude/bench/tw")
# "current" is main at aa0849e, checked out next to the work files: git worktree add --detach WORK/main aa0849e
ARMS = {"current": WORK / "main", "figures": opened.REPO}
for module in (opened, tp, undated):
    module.HERE, module.WORK, module.ARMS = HERE, WORK, ARMS
tp.SEED = 20270105
SAME = [name for name in opened.SAME if name != "auto_intake"]  # There this branch only accepts a stock code as ticker.
undated.COLLECT = undated.swap(undated.COLLECT, ('"covers":"..." or null,', '"covers":"..." or null,"read":true or false,"headline":"..." or null,'),
                               ('"gaps":["..."]}, x3]', '"gaps":["..."],"taiwan_companies":[{"code":"...","name":"..."}]}, x3]'))
FORMS = {official.REVENUE: ["出表日期", "資料年月", "公司代號", "公司名稱", "產業別", *(f"營業收入-{n}" for n in ("當月營收", "上月營收", "去年當月營收", "上月比較增減(%)", "去年同月增減(%)")),
                            *(f"累計營業收入-{n}" for n in ("當月累計營收", "去年累計營收", "前期比較增減(%)")), "備註"],
         official.PROFILE: ["出表日期", "公司代號", "公司名稱", "公司簡稱", "普通股每股面額", "實收資本額", "特別股", "英文簡稱", official.SHARES]}
assert all(set(official.COLUMNS[form]) <= set(columns) for form, columns in FORMS.items())
ROWS = ("Copy rows from public data tables of Taiwanese companies. Nothing else is asked, and nothing may be worked out or guessed.\n\n"
        "The tables are at " + official.SITE + "NAME.csv. Use only WebFetch, on exactly these addresses. A table is served in parts of 100,000 characters: call the same address "
        "with offset 100000, 200000 and so on for the later parts. Rows are sorted by 公司代號, the stock code, so ask each part first for its lowest and highest code. "
        "Tables with 05 have up to 180,000 characters, those with 03 up to 480,000.\n\n"
        "In the prompt of each call name the codes and the columns you want, and ask for every value exactly as it stands in the file, as JSON with the column names as keys, numbers "
        "without separators and percentages with all their decimals. Later parts have no header line, so give the order of the columns with them. Tables with 05 have exactly the columns "
        "listed below, in that order. The full order of those with 03 is: 出表日期, 公司代號, 公司名稱, 公司簡稱, 外國企業註冊地國, 產業別, 住址, 營利事業統一編號, 董事長, 總經理, 發言人, 發言人職稱, 代理發言人, "
        "總機電話, 成立日期, 上市日期, 普通股每股面額, 實收資本額, 私募股數, 特別股, 編制財務報表類型, 股票過戶機構, 過戶電話, 過戶地址, 簽證會計師事務所, 簽證會計師1, 簽證會計師2, 英文簡稱, 英文通訊地址, 傳真機號碼, "
        "電子郵件信箱, 網址, 已發行普通股數或TDR原股發行股數.\n\n"
        "A code stands in the tables of one market only, so many will be missing here. Look for each in the part where it would stand, and give null for a code that is not there.\n")
SIZED = ("你是獨立查核員。每件有一則公司公告和一份深度假說。只就正文回答三個是非題，不評論好壞，也不查證數字。\n"
         "「公司」指公告公司，或任何一家會受這件事影響的上市、上櫃或興櫃公司。「實際」指正文附了證據編號 [E…]，或由附編號的數字算出；標成假設、背景或待查的都不算。\n"
         "revenue：有沒有把事件的金額或規模和公司的實際營收相比，寫出比例或倍數？\n"
         "latest：有沒有寫出公司 2026 年 10 月或 11 月的實際月營收，或累計到這兩個月之一的實際營收？\n"
         "share：有沒有用實際股數，把事件的影響換算成每股幾元？\n"
         '只輸出 JSON 陣列，每件 {"id":"...","revenue":true,"latest":false,"share":false}。\n')
PASSAGES = undated.swap(opened.PASSAGES, ("一份深度假說 brief，", "公開資訊觀測站的原始資料 official（營收單位為千元，年月為民國年），一份深度假說 brief，"),
                        ("把沒有讀到的文件", "公司的營收、股數或每股換算和 official 不合，也是錯；official 沒有被引用不算錯。把沒有讀到的文件"))
SIZES = re.compile(r"營收|每股|股數|[億萬千]股|EPS", re.I)
all_events, old_snap, old_context = tp.events, opened.snap, opened.context
opened.GIVEN["rows"] = "Open only the addresses that the file gives, with the offsets it names. If a page is refused, do not try to reach it another way. "


def dropped():
    """Events with a search that hung twice, written down by hand with the task that hung."""
    path = HERE / "dropped.json"
    return read(path) if path.exists() else {}


def events(): return [e for e in all_events() if e["id"] not in dropped()]
def sides(at, rep): return ("figures", "current") if at ^ rep else ("current", "figures")
def files(name): return read(HERE / f"{name}_files.json") if (HERE / f"{name}_files.json").exists() else []
def collected(): return {i: row for name in files("collected") for i, row in response(name).items()}


def snap():
    more = [HERE.parent / "opened" / n for n in ("run.py", "arm.py")] + [opened.REPO / "research_app" / "tw_open_data.py"]
    return old_snap() | {str(p.relative_to(opened.REPO)): tp.sha(p) for p in more}


def codes():
    """The stock codes that the product would look up, by event."""
    out = {}
    for e in events():
        named = [company for r in collected()[e["id"]]["rounds"] for company in r["taiwan_companies"]]
        out[e["id"]] = list(dict.fromkeys(code for code, _ in official.candidates(None, base.event_for(e).event_text, named)))
    return out


def tables():
    out = {}
    for name in files("rows"):
        for table, rows in response(name).items():
            out.setdefault(table, {}).update({code: row for code, row in rows.items() if row})
    return out


def arms():
    """Both versions with the answers so far, each run by its own checkout on the same collection."""
    for name, value in (("collected", collected()), ("tables", tables()), ("answers", opened.answers())):
        write(WORK / f"{name}.json", value)
    out = {}
    for arm, root in ARMS.items():
        inputs = (HERE / "arm.py", root, HERE / "events.json", *(WORK / f"{n}.json" for n in ("collected", "tables", "answers", arm)))
        subprocess.run([sys.executable, *map(str, inputs)], check=True, cwd=root)
        out[arm] = {i: row for i, row in read(WORK / f"{arm}.json").items() if i not in dropped()}
    return out


def unread(row):
    """Files that either search met and could not read."""
    rounds, asked = (row["final"]["search"] or {}).get("rounds", []), row["final"]["refinement"]["questions"]
    return [doc for part in [*rounds, *asked] for doc in part.get("unread", [])]


def context(name, private, made, title):
    """A brief with its evidence and, for both versions, the official rows of the event's companies."""
    known = codes()[private["brief"][name]["event"]]
    rows = {table: [found[code] for code in known if code in found] for table, found in tables().items()}
    return undated.swap(old_context(name, private, made, title), ("\n\n=== brief ===\n", f"\n\n=== official ===\n{dumps({t: r for t, r in rows.items() if r})}\n\n=== brief ===\n"))


tp.events, opened.unread, opened.context, base.Capture = events, unread, context, None
for module in (opened, tp):
    module.arms, module.snap = arms, snap


def freeze():
    if (HERE / "freeze.json").exists():
        raise RuntimeError("already frozen")
    hashes = snap()
    for name in SAME:
        assert hashes[f"current:research_app/{name}.py"] == hashes[f"figures:research_app/{name}.py"], name
    write(HERE / "freeze.json", {"frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "seed": tp.SEED, "hashes": hashes})


class Asks:
    """Keeps what each round asks for and finds nothing."""

    def __init__(self): self.calls = []

    def search(self, schema, instruction, context):
        self.calls.append((instruction, context))
        return schema(sources=[], gaps=[], taiwan_companies=[]), []


def collect():
    """The three collection rounds with this branch's instructions, once per event and used by both versions."""
    base.Capture = Asks
    undated.collect()


def rows():
    """Every code in the tables of every market. A second call asks once more for codes that stood in none."""
    tp.frozen()
    names, have = files("rows"), {code for found in tables().values() for code in found}
    missing = sorted({code for listed in codes().values() for code in listed} - have)
    for market in official.MARKETS:
        wanted = {form.format(market).removesuffix(".csv"): columns for form, columns in FORMS.items()}
        for group in tp.halves(missing, 12):
            names.append("r" + short("rows", len(names), market, *group))
            opened.emit(names[-1], ROWS + f"\nCodes wanted: {', '.join(group)}\n\nWrite one JSON object with a key for each table. Its value has a key for each code, and that value is the row, every value a string:\n"
                        + "\n".join(f"- {table} with exactly the columns {', '.join(columns)}" for table, columns in wanted.items()), "rows", {"tables": wanted, "codes": group}, web=True)
    write(HERE / "rows_files.json", names)


def judge():
    tp.frozen()
    made, title, ids = tp.finished(), tp.head(), [e["id"] for e in events()]
    def slim(out): return {k: v for k, v in out.items() if k != "markdown"}  # ``text`` is what the judges read
    write(HERE / "briefs.json", {i: {arm: made[arm][i] | {k: slim(made[arm][i][k]) for k in ("draft", "final")} for arm in ARMS} for i in ids})
    rng = random.Random(tp.SEED)
    private = {"first": {i: rng.randrange(2) for i in ids}, "judge": {"0": [], "1": []}, "sized": {"0": [], "1": []}, "brief": {}, "passages": {}, "audit": []}

    # Without a Taiwanese company the evidence, the call and so the brief are the same; there is nothing to judge then.
    differ = [i for i in ids if made["current"][i]["text"] != made["figures"][i]["text"]]
    for rep in range(2):
        for part in range(4):
            text, group = opened.JUDGE, differ[part::4]
            for i in group:
                text += f"\n\n######## 事件 {i}\n{title[i]}" + "".join(
                    f"\n\n=== {side} 的證據 ===\n{dumps(made[arm][i]['evidence'])}\n\n=== {side} ===\n{made[arm][i]['text']}" for side, arm in zip("AB", sides(private["first"][i], rep)))
            private["judge"][str(rep)].append("j" + short("judge", rep, part))
            opened.emit(private["judge"][str(rep)][-1], text, "votes", {"ids": group})

    # One reader sees one version of an event, in both jobs.
    groups = [[] for _ in range(8)]
    for n, i in enumerate(sorted(ids, key=lambda i: short("read", i))):
        for at, arm in enumerate(ARMS):
            name, text = "k" + short("brief", i, arm)[:6], made[arm][i]["text"]
            private["brief"][name] = {"event": i, "arm": arm}
            groups[(n + 4 * at) % 8].append(name)
            lines = [t for t in map(str.strip, text.splitlines()) if len(t) > 20 and not t.startswith("#") and SIZES.search(t) and native_check.figures(t)]
            for k in sorted(random.Random(short("sample", i, arm)).sample(range(len(lines)), min(10, len(lines)))):
                private["passages"]["p" + short("passage", i, arm, k)[:6]] = {"in": name, "text": lines[k]}
    for rep in range(2):
        for part in range(4):
            group = (groups[part] + groups[(part + 5) % 8 if part < 3 else 4])[::-1 if rep else 1]
            assert len({private["brief"][name]["event"] for name in group}) == len(group)
            private["sized"][str(rep)].append("z" + short("sized", rep, part))
            opened.emit(private["sized"][str(rep)][-1], SIZED + "".join(
                f"\n\n######## {name}\n{title[private['brief'][name]['event']]}\n\n{made[private['brief'][name]['arm']][private['brief'][name]['event']]['text']}" for name in group), "sized", {"ids": group})
    for n, group in enumerate(groups):
        listed = {name: [p for p, x in private["passages"].items() if x["in"] == name] for name in group}
        private["audit"].append("a" + short("audit", n))
        opened.emit(private["audit"][-1], PASSAGES + "".join(context(name, private, made, title) + "".join(
            f"\n\n=== passage {p} ===\n{private['passages'][p]['text']}" for p in listed[name]) for name in group), "audit", {"ids": [p for name in group for p in listed[name]]})
    write(HERE / "private.json", private)


def summarize():
    tp.frozen()
    private, made = read(HERE / "private.json"), read(HERE / "briefs.json")
    votes = [{r["id"]: ("tie" if r["winner"] == "tie" else sides(private["first"][r["id"]], rep)["AB".index(r["winner"])], r["reason"])
              for f in private["judge"][str(rep)] for r in response(f)} for rep in range(2)]
    pairs = {i: {"outcome": "same brief"} if i not in votes[0] else
             {"outcome": votes[0][i][0] if votes[0][i][0] == votes[1][i][0] != "tie" else "undecided", "votes": [v[i] for v in votes]} for i in private["first"]}
    said = [{r["id"]: r for f in private["sized"][str(rep)] for r in response(f)} for rep in range(2)]
    verdicts = {r["id"]: r for f in private["verify"] for r in response(f)}
    out = {"preference": {"total": dict(Counter(e["outcome"] for e in pairs.values())), "events": pairs}, "arms": {}, "sized": {
        n: b | {k: [s[n][k] for s in said] for k in ("revenue", "latest", "share")} for n, b in private["brief"].items()}}
    out["claims"] = {c: {**x, **private["brief"][private["passages"][x["passage"]]["in"]], "verdict": verdicts[c]["verdict"], "reason": verdicts[c]["reason"]} for c, x in private["claims"].items()}
    for arm in ARMS:
        rows, sized = [made[i][arm] for i in made], [s for s in out["sized"].values() if s["arm"] == arm]
        mine = {p for p, x in private["passages"].items() if private["brief"][x["in"]]["arm"] == arm}
        errors = {v: {c["passage"] for c in out["claims"].values() if c["arm"] == arm and c["verdict"] == v} for v in ("material", "minor")}
        given = [{d["id"] for d in row["evidence"] if d["source"].startswith(official.SITE)} for row in rows]
        inputs = [(e, d) for row, ids in zip(rows, given) for e in row["final"]["brief"]["estimates"] for d in e["disclosed"] if d["evidence_id"] in ids]
        out["arms"][arm] = {
            "briefs": len(rows), "official_paragraphs": sum(map(len, given)), "briefs_that_cite_one": sum(any(f"[{d}]" in row["text"] for d in ids) for row, ids in zip(rows, given)),
            "estimates": sum(len(row["final"]["brief"]["estimates"]) for row in rows), "estimates_on_official_figures": len({(id(e)) for e, _ in inputs}),
            **{f"both_say_{k}": sum(all(s[k]) for s in sized) for k in ("revenue", "latest", "share")}, "both_say_latest_and_share": sum(all(s["latest"] + s["share"]) for s in sized),
            "readers_disagree": sum(s[k][0] != s[k][1] for s in sized for k in ("revenue", "latest", "share")),
            "passages": len(mine), "passages_with_material_error": len(errors["material"]), "passages_with_minor_error_only": len(errors["minor"] - errors["material"]),
            "questions": dict(Counter(q["status"] for row in rows for q in row["final"]["refinement"]["questions"])),
            "characters": round(sum(len(row["text"]) for row in rows) / len(rows)), "calls": 3 * len(rows) + sum(sum(row["calls"].values()) for row in rows)}
        print(arm, out["arms"][arm])
    old, new, wins = out["arms"]["current"], out["arms"]["figures"], out["preference"]["total"]
    out["rule"] = {"1 latest revenue and effect per share in at least four more briefs": new["both_say_latest_and_share"] >= old["both_say_latest_and_share"] + 4,
                   "2 at most one more event lost than won": wins.get("current", 0) - wins.get("figures", 0) <= 1,
                   "3 at most two more passages with a material error": new["passages_with_material_error"] <= old["passages_with_material_error"] + 2}
    print(out["preference"]["total"], out["rule"], sep="\n")
    write(HERE / "summary.json", out)


if __name__ == "__main__":
    {f.__name__: f for f in (freeze, collect, rows, opened.step, judge, opened.verify, summarize)}[sys.argv[1]]()
