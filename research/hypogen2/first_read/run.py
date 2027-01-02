"""First-read test (PROTOCOL.md). Stages: freeze, collect, step (repeat until nothing is pending), judge, verify, summarize."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import importlib.util, random, re, subprocess, sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("opened_run", HERE.parent / "opened" / "run.py")
opened = importlib.util.module_from_spec(spec)
spec.loader.exec_module(opened)
tp, undated, native_check = opened.tp, opened.undated, opened.native_check
read, write, dumps, short, response = opened.read, opened.write, opened.dumps, opened.short, opened.response
WORK = Path("/home/claude/bench/fr")
# "current" is main at d29944b, checked out next to the work files: git worktree add --detach WORK/main d29944b
ARMS = {"current": WORK / "main", "read": opened.REPO}
for module in (opened, tp):
    module.HERE, module.WORK, module.ARMS = HERE, WORK, ARMS
tp.SEED = 20270104
COLLECT = {"current": undated.COLLECT, "read": undated.swap(undated.COLLECT, ('"covers":"..." or null,', '"covers":"..." or null,"read":true or false,"headline":"..." or null,'))}
FACTS = ("你是獨立查核員。每件有一則公司公告的標題，以及搜尋員替某份文件寫的摘要。\n"
         "判斷摘要有沒有寫出至少一件關於公司、產業或本案的具體事實，例如數字、已做的決定、完工年、產品、產能、客戶或供應商的名稱。\n"
         "只說有這份文件、文件的名稱、主題、涵蓋期間或發布日期，或說明沒有打開、沒有讀到、頁面沒有載明，都不算。不看事實重不重要，也不評論文件好壞。\n"
         '只輸出 JSON 陣列，每件 {"id":"...","fact":true}，沒有事實就寫 false。\n')
MARKS = re.compile(r"〔(?:只讀到標題|文件未標示發布日期，內容期間：[^〕]*)〕")
TITLE = "〔只讀到標題〕"
UNOPENED = re.compile(r"僅(?:依|由|見|確認)|只見|標題(?:顯示|確認|所示)|未(?:能)?(?:開啟|打開|讀取|擷取)|沒有(?:開啟|打開|讀)|內文未")
all_events, old_snap = tp.events, opened.snap


def dropped():
    """Events with a search that hung twice, written down by hand with the task that hung."""
    path = HERE / "dropped.json"
    return read(path) if path.exists() else {}


def events(): return [e for e in all_events() if e["id"] not in dropped()]
def snap(): return old_snap() | {f"opened/{n}": tp.sha(HERE.parent / "opened" / n) for n in ("run.py", "arm.py")}
def sides(at, rep): return ("read", "current") if at ^ rep else ("current", "read")
def plain(text): return MARKS.sub("", text)


def arms():
    """Both versions with the answers so far, each run by its own checkout on its own collection."""
    names, out = read(HERE / "collected_files.json") if (HERE / "collected_files.json").exists() else {arm: [] for arm in ARMS}, {}
    write(WORK / "answers.json", opened.answers())
    for arm, root in ARMS.items():
        write(WORK / f"{arm}.collected.json", {i: row for name in names[arm] for i, row in response(name).items()})
        files = (HERE / "arm.py", root, HERE / "events.json", WORK / f"{arm}.collected.json", WORK / "answers.json", WORK / f"{arm}.json")
        subprocess.run([sys.executable, *map(str, files)], check=True, cwd=root)
        out[arm] = {i: row for i, row in read(WORK / f"{arm}.json").items() if i not in dropped()}
    return out


def unread(row):
    """Files that either search met and could not read."""
    rounds, asked = (row["final"]["search"] or {}).get("rounds", []), row["final"]["refinement"]["questions"]
    return [doc for part in [*rounds, *asked] for doc in part.get("unread", [])]


tp.events, opened.unread = events, unread
for module in (opened, tp):
    module.arms, module.snap = arms, snap


def freeze():
    if (HERE / "freeze.json").exists():
        raise RuntimeError("already frozen")
    hashes = snap()
    for name in opened.SAME:
        assert hashes[f"current:research_app/{name}.py"] == hashes[f"read:research_app/{name}.py"], name
    write(HERE / "freeze.json", {"frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "seed": tp.SEED, "hashes": hashes})


def collect():
    """The three rounds with each version's own instructions. Two events of one version to an agent."""
    tp.frozen()
    names, urls = {}, {e["id"]: e["url"] for e in events()}
    for arm, rows in arms().items():
        names[arm] = []
        for group in tp.halves(list(rows), 2):
            text = undated.swap(COLLECT[arm], ('Output JSON: {"rounds"', f"This file holds {len(group)} independent events: {', '.join(group)}; each has its own budget. "
                                               'Output one JSON object whose keys are the event ids, each value: {"rounds"'))
            for i in group:
                shared = {k: rows[i]["rounds"][0]["context"].get(k) for k in ("event", "target", "horizon", "allowed_domains")} | {"announcement_url": urls[i], "today": "2026-12-22"}
                text += f"\n\n######## {i}\n{dumps(shared)}" + "".join(f"\n\nROUND {n}\n{r['instruction']}" for n, r in enumerate(rows[i]["rounds"], 1))
            names[arm].append("c" + short("collect", arm, *group))
            opened.emit(names[arm][-1], text, "rounds", {"root": str(ARMS[arm]), "ids": group}, web=True)
    write(HERE / "collected_files.json", names)


def judge():
    tp.frozen()
    made, title, ids = tp.finished(), tp.head(), [e["id"] for e in events()]
    def slim(out): return {k: v for k, v in out.items() if k != "markdown"}  # ``text`` is what the judges read
    write(HERE / "briefs.json", {i: {arm: made[arm][i] | {k: slim(made[arm][i][k]) for k in ("draft", "final")} for arm in ARMS} for i in ids})
    rng = random.Random(tp.SEED)
    private = {"first": {i: rng.randrange(2) for i in ids}, "judge": {"0": [], "1": []}, "evidence": {}, "facts": {"0": [], "1": []}, "brief": {}, "passages": {}, "audit": []}

    for rep in range(2):
        for part in range(4):
            text, group = opened.JUDGE, ids[part::4]
            for i in group:
                text += f"\n\n######## 事件 {i}\n{title[i]}" + "".join(
                    f"\n\n=== {side} 的證據 ===\n{dumps(made[arm][i]['evidence'])}\n\n=== {side} ===\n{made[arm][i]['text']}" for side, arm in zip("AB", sides(private["first"][i], rep)))
            private["judge"][str(rep)].append("j" + short("judge", rep, part))
            opened.emit(private["judge"][str(rep)][-1], text, "votes", {"ids": group})

    # Does each piece of evidence say anything? Read one by one, without the marks and in random order.
    texts = {}
    for i in ids:
        for arm in ARMS:
            for n, d in enumerate(made[arm][i]["evidence"]):
                name = "n" + short("evidence", i, arm, d["id"])[:6]
                private["evidence"][name] = {"event": i, "arm": arm, "id": d["id"], "first": n < made[arm][i]["collected"], "title_only": TITLE in d["quote"],
                                             "figures": len(native_check.figures(plain(d["quote"])))}
                texts[name] = f"\n\n######## {name}\n{title[i]}\n{plain(d['quote'])}"
    names = sorted(texts)
    for rep in range(2):
        for part in range(2):
            group = names[part::2][::-1 if rep else 1]
            private["facts"][str(rep)].append("f" + short("facts", rep, part))
            opened.emit(private["facts"][str(rep)][-1], FACTS + "".join(texts[n] for n in group), "facts", {"ids": group})

    # Passages that lean on a document of which only the title was seen, or say that something is not known.
    groups = [[] for _ in range(8)]
    for n, i in enumerate(sorted(ids, key=lambda i: short("read", i))):
        for at, arm in enumerate(ARMS):
            name, row = "k" + short("brief", i, arm)[:6], made[arm][i]
            private["brief"][name] = {"event": i, "arm": arm}
            groups[(n + 4 * at) % 8].append(name)
            weak = "|".join(d["id"] for d in row["evidence"] if TITLE in d["quote"] or UNOPENED.search(d["quote"])) or "none"
            lines = [t for t in map(str.strip, row["text"].splitlines()) if len(t) > 20 and not t.startswith("#") and (re.search(rf"\[(?:{weak})\]", t) or opened.PLAIN.search(t))]
            for k in sorted(random.Random(short("sample", i, arm)).sample(range(len(lines)), min(10, len(lines)))):
                private["passages"]["p" + short("passage", i, arm, k)[:6]] = {"in": name, "text": lines[k], "weak": bool(re.search(rf"\[(?:{weak})\]", lines[k]))}
    for n, group in enumerate(groups):
        listed = {name: [p for p, x in private["passages"].items() if x["in"] == name] for name in group}
        private["audit"].append("a" + short("audit", n))
        opened.emit(private["audit"][-1], opened.PASSAGES + "".join(opened.context(name, private, made, title) + "".join(
            f"\n\n=== passage {p} ===\n{private['passages'][p]['text']}" for p in listed[name]) for name in group), "audit", {"ids": [p for name in group for p in listed[name]]})
    write(HERE / "private.json", private)


def summarize():
    tp.frozen()
    private, made = read(HERE / "private.json"), read(HERE / "briefs.json")
    votes = [{r["id"]: ("tie" if r["winner"] == "tie" else sides(private["first"][r["id"]], rep)["AB".index(r["winner"])], r["reason"])
              for f in private["judge"][str(rep)] for r in response(f)} for rep in range(2)]
    pairs = {i: {"outcome": votes[0][i][0] if votes[0][i][0] == votes[1][i][0] != "tie" else "undecided", "votes": [v[i] for v in votes]} for i in private["first"]}
    out = {"preference": {"total": dict(Counter(e["outcome"] for e in pairs.values())), "events": pairs}, "arms": {}}
    said = [{r["id"]: r["fact"] for f in private["facts"][str(rep)] for r in response(f)} for rep in range(2)]
    evidence = {n: d | {"facts": [s[n] for s in said]} for n, d in private["evidence"].items()}
    verdicts = {r["id"]: r for f in private["verify"] for r in response(f)}
    out["claims"] = {c: {**x, **private["brief"][private["passages"][x["passage"]]["in"]], "weak": private["passages"][x["passage"]]["weak"],
                         "verdict": verdicts[c]["verdict"], "reason": verdicts[c]["reason"]} for c, x in private["claims"].items()}
    for arm in ARMS:
        docs = [d for d in evidence.values() if d["arm"] == arm]
        begun, titles, rows = [d for d in docs if d["first"]], [d for d in docs if d["title_only"]], [made[i][arm] for i in made]
        mine = {p: x for p, x in private["passages"].items() if private["brief"][x["in"]]["arm"] == arm}
        errors = {v: {c["passage"] for c in out["claims"].values() if c["arm"] == arm and c["verdict"] == v} for v in ("material", "minor")}
        cited = {(i, e) for i in made for e in re.findall(r"\[(E\d{1,2})\]", made[i][arm]["text"])}
        out["arms"][arm] = {
            "evidence": len(docs), "without_a_fact": sum(not any(d["facts"]) for d in docs), "readers_disagree": sum(d["facts"][0] != d["facts"][1] for d in docs),
            "first_collection": len(begun), "first_without_a_fact": sum(not any(d["facts"]) for d in begun), "first_with_a_figure": sum(bool(d["figures"]) for d in begun),
            "first_figures": sum(d["figures"] for d in begun), "title_only": len(titles), "title_only_cited": sum((d["event"], d["id"]) in cited for d in titles),
            "unread_files": sum(len({x["url"] for x in unread(row)}) for row in rows), "questions": dict(Counter(q["status"] for row in rows for q in row["final"]["refinement"]["questions"])),
            "passages": len(mine), "of_those_on_titles": sum(x["weak"] for x in mine.values()), "passages_with_material_error": len(errors["material"]),
            "passages_with_minor_error_only": len(errors["minor"] - errors["material"]), "characters": round(sum(len(row["text"]) for row in rows) / len(rows)),
            "calls": 3 * len(rows) + sum(sum(row["calls"].values()) for row in rows)}
        print(arm, out["arms"][arm])
    old, new, wins = out["arms"]["current"], out["arms"]["read"], out["preference"]["total"]
    out["rule"] = {"1 evidence without a fact at most half": 2 * new["without_a_fact"] <= old["without_a_fact"],
                   "2 at most six fewer first documents with a figure": new["first_with_a_figure"] >= old["first_with_a_figure"] - 6,
                   "3 at most two more events lost than won": wins.get("current", 0) - wins.get("read", 0) <= 2,
                   "4 at most five more passages with a material error": new["passages_with_material_error"] <= old["passages_with_material_error"] + 5}
    out["evidence"] = evidence
    print(out["preference"]["total"], out["rule"], sep="\n")
    write(HERE / "summary.json", out)


if __name__ == "__main__":
    {f.__name__: f for f in (freeze, collect, opened.step, judge, opened.verify, summarize)}[sys.argv[1]]()
