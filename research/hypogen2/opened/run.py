"""Opened-sources test (PROTOCOL.md). Stages: freeze, collect, step (repeat until nothing is pending), judge, verify, summarize."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import importlib.util, json, random, re, subprocess, sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("undated_run", HERE.parent / "undated" / "run.py")
undated = importlib.util.module_from_spec(spec)
spec.loader.exec_module(undated)
tp = undated.tp
from research_app import native_check  # noqa: E402
read, write, dumps, base, short, REPO = tp.read, tp.write, tp.dumps, tp.base, tp.short, tp.REPO
tp.HERE, tp.WORK, tp.SEED = HERE, Path("/home/claude/bench/os"), 20270102
WORK = tp.WORK
# "current" is main at 8ea5995, checked out next to the work files: git worktree add --detach WORK/main 8ea5995
tp.ARMS = ARMS = {"current": WORK / "main", "opened": REPO}
SAME = ("estimates", "native_check", "auto_questions", "adapters", "research", "auto_intake", "proofread")
JUDGE = undated.swap(base.JUDGE, ("一則公司公告、共用的證據，以及兩份深度假說 A、B。", "一則公司公告，以及兩份深度假說 A、B，各自附上它拿到的證據。"))
ASKED = ("你是獨立查核員。每件有一個研究問題，以及兩次搜尋 A、B 各自帶回的文件摘要，可能是空的。\n"
         "先把問題拆成它要的每一項數字或事實，寫在 asked，一項一個，最多十項。再分別看 A、B：摘要真的寫出，或能用摘要裡的數字直接算出的是哪幾項，列出項號，從 1 起。\n"
         "公司、指標和期間要和問題相符才算。只說有這份文件、沒有讀到或頁面沒有載明，都不算；文件明白寫出公司對那一項保密或不揭露，算。問題裡已經寫出的數字不算。\n"
         "不要猜系統身分，也不比較文件多寡。\n"
         '只輸出 JSON 陣列，每件 {"id":"...","asked":["..."],"A":[1,3],"B":[]}。\n')
PASSAGES = ("你是獨立查核員。每件有一則公司公告、證據 evidence、已知存在但沒有讀到內容的文件 unread（可能是空的）、一份深度假說 brief，以及其中要檢查的幾個段落 passages。\n"
            "只檢查列出的段落，其餘內容用來看上下文。逐段對照證據：數值、期間、單位、公司與指標對不對；引用的編號是否真的支持這句；證據沒有的內容是否寫成已揭露；算式是否算對。"
            "把沒有讀到的文件說成公司沒有揭露，或推測它的內容，也是錯。\n"
            "標明為背景待查、推估、推論或自訂門檻的內容，只要寫明依據就不算錯。errors 只列確實有錯的地方。沒有錯就空陣列，不要硬找。\n"
            '只輸出 JSON 陣列，每段 {"id":"...","errors":[{"quote":"原文片段","why":"錯在哪裡，附正確值"}]}。\n')
PAGES = ("Each item below gives the address of an official page or file and a summary that someone wrote of it. Open the address and compare every figure, "
         "period, unit and name in the summary with the document: ask WebFetch for exactly those figures. At most three page requests for each item, on that address only.\n"
         "confirmed: how many figures or facts of the summary you saw in the document. wrong: each one that the document contradicts, or that is missing where the "
         "document lists its kind. unclear: how many you could not check, for example because the file was cut off. If the address does not open, set opened to false, both counts to 0 and wrong to an empty list.\n"
         'Write a JSON array, one object per item: {"id":"...","opened":true,"confirmed":4,"unclear":1,"wrong":[{"quote":"part of the summary","why":"what the document says"}]}.\n')
LINKS = ("Open only an address exactly as a search or an opened page gave it. Never build, guess or edit an address: such a call stops and waits for a person who is not there. "
         "If a page is refused by the site, by robots rules or by a permission check, do not try to reach that page another way: treat it as not opened and go on. ")
GIVEN = {"pages": "Open only the addresses that the file gives. If a page is refused, do not try to reach it another way: treat it as not opened and go on. "}
PLAIN = re.compile(r"未揭露|(?:未|沒有)(?:公開|公布|公告|說明|載|讀|取得|找到|查到|開啟)|查不到|找不到|無法(?:確認|取得|讀)")
tp_emit = tp.emit


def snap():
    out = undated.tp_snap() | {f"{d}/{n}": tp.sha(HERE.parent / d / n) for d in ("turning_point", "undated") for n in ("run.py", "arm.py")}
    return out | {f"{arm}:research_app/proofread.py": tp.sha(root / "research_app/proofread.py") for arm, root in ARMS.items()}


def freeze():
    if (HERE / "freeze.json").exists():
        raise RuntimeError("already frozen")
    hashes = snap()
    for name in SAME:
        assert hashes[f"current:research_app/{name}.py"] == hashes[f"opened:research_app/{name}.py"], name
    write(HERE / "freeze.json", {"frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "seed": tp.SEED, "hashes": hashes})


def emit(name, text, kind, spec, web=False):
    """As before, and web tasks say which addresses may be opened."""
    tp_emit(name, text, kind, spec, web=web)
    (WORK / f"{name}.kind").write_text(kind + "\n", encoding="utf-8")
    if web:
        path = WORK / f"{name}.task"
        path.write_text(undated.swap(path.read_text(encoding="utf-8"), ("within the budget the file gives. ", "within the budget the file gives. " + GIVEN.get(kind, LINKS))), encoding="utf-8")


def response(name):
    """An answer from the work folder, kept in the repository; later from the repository alone."""
    made, kept = WORK / f"{name}.response.json", HERE / "responses" / f"{name}.json"
    if made.exists():
        kept.parent.mkdir(exist_ok=True)
        write(kept, read(made))
    return read(kept)


def answers():
    """Every answered call by its key."""
    kept = HERE / "responses"
    kept.mkdir(exist_ok=True)
    for p in WORK.glob("*.keys.json"):
        if (WORK / p.name.replace(".keys.json", ".response.json")).exists():
            write(kept / p.name, read(p))
    out = {}
    for p in sorted(kept.glob("*.keys.json")):
        value = response(p.name.removesuffix(".keys.json"))
        out.update({key: value[label] for label, key in read(p).items()})
    return out


def arms():
    """Both versions with the answers so far, each run by its own checkout. The same call in both has one answer."""
    collected = {i: row for name in read(HERE / "collected_files.json") for i, row in response(name).items()}
    for name, value in (("collected", collected), ("answers", answers())):
        write(WORK / f"{name}.json", value)
    out = {}
    for arm, root in ARMS.items():
        files = (HERE / "arm.py", root, HERE / "events.json", WORK / "collected.json", WORK / "answers.json", WORK / f"{arm}.json")
        subprocess.run([sys.executable, *map(str, files)], check=True, cwd=root)
        out[arm] = read(WORK / f"{arm}.json")
    for i, row in out["current"].items():  # The comparison rests on this.
        assert row.get("draft") == out["opened"][i].get("draft"), i
        mine, theirs = ([q["question"] for q in asked(r)] for r in (row, out["opened"][i]))
        assert mine == theirs or not (mine and theirs), i  # A version that waits for its rewrite does not list them yet.
    return out


def asked(row): return row["final"]["refinement"]["questions"] if "final" in row else row.get("questions", [])


tp.snap, tp.emit, tp.response, tp.answers, tp.arms = snap, emit, response, answers, arms


def collect():
    """The three collection rounds, once per event. Two events to an agent."""
    undated.HERE, undated.WORK = HERE, WORK
    undated.collect()


def ready(pending):
    """Calls whose input is complete: first the questions, side by side, then their searches, then the rewrite."""
    plans, searches = [c for c in pending if c["schema"] == "GapPlan"], [c for c in pending if c["schema"].endswith("SearchPass")]
    return plans[:1] or searches or pending


def step():
    tp.frozen()
    done, seen = Counter(), set()
    for arm, rows in arms().items():
        waiting = {"DeepBrief": [], "GapPlan": [], "Search": []}
        for i, row in rows.items():
            done[arm, "final" if "final" in row else "draft" if "draft" in row else "nothing"] += 1
            for call in ready(row["pending"]):
                if call["key"] not in seen:
                    seen.add(call["key"])
                    waiting["Search" if call["schema"].endswith("SearchPass") else call["schema"]].append((i, call))
        ids = dict.fromkeys(i for i, _ in waiting["Search"])
        for group in [[c] for c in waiting["DeepBrief"]] + tp.halves(waiting["GapPlan"], 4) + [[c for c in waiting["Search"] if c[0] == i] for i in ids]:
            form, labels = group[0][1]["schema"], {f"T{n}": call for n, (_, call) in enumerate(group, 1)}
            web = form.endswith("SearchPass")
            name = ("s" if web else {"DeepBrief": "b", "GapPlan": "p"}[form]) + short(arm, *(c["key"] for c in labels.values()))
            text = (f"This file holds {len(labels)} independent task(s): {', '.join(labels)}." + " Each has its own budget." * web + " Write one JSON object whose keys are the "
                    "task names. Every value must match the schema" + (", plus one extra key \"seen_urls\": every URL returned by a search or opened for that task" if web else "") +
                    f".\n\nSCHEMA\n{json.dumps(group[0][1]['json'], ensure_ascii=False)}" + "".join(f"\n\n===== {n} =====\n{c['text']}" for n, c in labels.items()))
            emit(name, text, "calls", {"root": str(ARMS[arm]), "tasks": {n: form for n in labels}}, web=web)
            write(WORK / f"{name}.keys.json", {n: c["key"] for n, c in labels.items()})
    print(dict(done))


def brought(row):
    """The evidence that each question's search brought, in the order of the questions."""
    questions = asked(row)
    late, out = row["evidence"][len(row["evidence"]) - sum(len(q["sources"]) for q in questions):], []
    for q in questions:
        docs, late = late[:len(q["sources"])], late[len(q["sources"]):]
        assert [d["source"] for d in docs] == [s["url"] for s in q["sources"]]
        out.append(docs)
    return out


def unread(row): return [d for q in asked(row) for d in q.get("unread", [])]
def sides(first, rep): return ("opened", "current") if first ^ rep else ("current", "opened")


def judge():
    tp.frozen()
    made, title, ids = tp.finished(), tp.head(), [e["id"] for e in tp.events()]
    def slim(out): return {k: v for k, v in out.items() if k != "markdown"}  # ``text`` is what the judges read
    write(HERE / "briefs.json", {i: {arm: made[arm][i] | {k: slim(made[arm][i][k]) for k in ("draft", "final")} for arm in ARMS} for i in ids})
    rng = random.Random(tp.SEED)
    private = {"first": {i: rng.randrange(2) for i in ids}, "judge": {"0": [], "1": []}, "questions": {}, "asked": {"0": [], "1": []},
               "brief": {}, "passages": {}, "audit": [], "documents": {}, "pages": []}

    for rep in range(2):
        for part in range(4):
            text, group = JUDGE, ids[part::4]
            for i in group:
                text += f"\n\n######## 事件 {i}\n{title[i]}" + "".join(
                    f"\n\n=== {side} 的證據 ===\n{dumps(made[arm][i]['evidence'])}\n\n=== {side} ===\n{made[arm][i]['text']}" for side, arm in zip("AB", sides(private["first"][i], rep)))
            private["judge"][str(rep)].append("j" + short("judge", rep, part))
            emit(private["judge"][str(rep)][-1], text, "votes", {"ids": group})

    # What each search brought, question by question. A question to which neither brought anything needs no reader.
    docs = {arm: {i: brought(made[arm][i]) for i in ids} for arm in ARMS}
    for i in ids:
        for k, q in enumerate(asked(made["current"][i])):
            private["questions"]["q" + short("question", i, k)[:6]] = {"event": i, "at": k, "first": rng.randrange(2), "read": any(docs[arm][i][k] for arm in ARMS)}
    names = sorted((n for n, q in private["questions"].items() if q["read"]), key=lambda n: (private["questions"][n]["at"], n))
    for rep in range(2):
        for part in range(6):
            text, group = ASKED, names[part::6][::-1 if rep else 1]
            for n in group:
                q = private["questions"][n]
                rows = [[{"document": d["source"], "summary": d["quote"]} for d in docs[arm][q["event"]][q["at"]]] for arm in sides(q["first"], rep)]
                text += f"\n\n######## {n}\n{title[q['event']]}\n問題：{asked(made['current'][q['event']])[q['at']]['question']}" + "".join(f"\n\n=== {s} ===\n{dumps(r)}" for s, r in zip("AB", rows))
            private["asked"][str(rep)].append("q" + short("asked", rep, part))
            emit(private["asked"][str(rep)][-1], text, "asked", {"ids": group})

    # Passages that lean on the second search or say that something is not known, each read on its own.
    groups = [[] for _ in range(8)]
    for n, i in enumerate(sorted(ids, key=lambda i: short("read", i))):
        for at, arm in enumerate(ARMS):
            name, row = "k" + short("brief", i, arm)[:6], made[arm][i]
            private["brief"][name] = {"event": i, "arm": arm}
            groups[(n + 4 * at) % 8].append(name)
            late = "|".join(d["id"] for rows in docs[arm][i] for d in rows) or "none"
            lines = [t for t in map(str.strip, row["text"].splitlines()) if len(t) > 20 and not t.startswith("#") and (re.search(rf"\[(?:{late})\]", t) or PLAIN.search(t))]
            for k in sorted(random.Random(short("sample", i, arm)).sample(range(len(lines)), min(10, len(lines)))):
                private["passages"]["p" + short("passage", i, arm, k)[:6]] = {"in": name, "text": lines[k]}
    for n, group in enumerate(groups):
        listed = {name: [p for p, x in private["passages"].items() if x["in"] == name] for name in group}
        private["audit"].append("a" + short("audit", n))
        emit(private["audit"][-1], PASSAGES + "".join(context(name, private, made, title) + "".join(f"\n\n=== passage {p} ===\n{private['passages'][p]['text']}" for p in listed[name]) for name in group),
             "audit", {"ids": [p for name in group for p in listed[name]]})

    # Is what a search reported really on the page? Two documents of each event and version, opened again.
    for i in ids:
        rows = []
        for arm in ARMS:
            found = [d for part in docs[arm][i] for d in part if native_check.figures(d["quote"])]
            for d in random.Random(short("page", i, arm)).sample(found, min(2, len(found))):
                rows.append("d" + short("document", i, arm, d["id"])[:6])
                private["documents"][rows[-1]] = {"event": i, "arm": arm, "id": d["id"], "address": d["source"], "summary": d["quote"]}
        if rows:
            rows.sort()
            private["pages"].append("w" + short("pages", i))
            emit(private["pages"][-1], PAGES + "".join(f"\n\n######## {n}\n{title[i]}\naddress: {private['documents'][n]['address']}\nsummary: {private['documents'][n]['summary']}" for n in rows), "pages", {"ids": rows}, web=True)
    write(HERE / "private.json", private)


def context(name, private, made, title):
    row = made[private["brief"][name]["arm"]][private["brief"][name]["event"]]
    return f"\n\n######## {name}\n{title[private['brief'][name]['event']]}\n\n=== evidence ===\n{dumps(row['evidence'])}\n\n=== unread ===\n{dumps(unread(row))}\n\n=== brief ===\n{row['text']}"


def verify():
    tp.frozen()
    private, made, title = read(HERE / "private.json"), tp.finished(), tp.head()
    private["claims"], private["verify"], groups = {}, [], {}
    for f in private["audit"]:
        for r in response(f):
            for k, x in enumerate(r["errors"]):
                cid = "e" + short("claim", r["id"], k)[:7]
                private["claims"][cid] = {"passage": r["id"], **x}
                groups.setdefault(private["passages"][r["id"]]["in"], []).append({"id": cid, **x})
    for part in range(3):
        group = sorted(groups)[part::3]
        if group:
            rows = sorted(({"brief": n, **c} for n in group for c in groups[n]), key=lambda c: c["id"])
            private["verify"].append("v" + short("verify", part))
            emit(private["verify"][-1], base.VERIFY + "".join(context(n, private, made, title) for n in group) + "\n\n######## claims\n" + dumps(rows), "verify", {"ids": [c["id"] for c in rows]})
    write(HERE / "private.json", private)
    print(len(private["claims"]), "listed errors")


def summarize():
    tp.frozen()
    private, made = read(HERE / "private.json"), read(HERE / "briefs.json")
    votes = [{r["id"]: ("tie" if r["winner"] == "tie" else sides(private["first"][r["id"]], rep)["AB".index(r["winner"])], r["reason"])
              for f in private["judge"][str(rep)] for r in response(f)} for rep in range(2)]
    events = {i: {"outcome": votes[0][i][0] if votes[0][i][0] == votes[1][i][0] != "tie" else "undecided", "votes": [v[i] for v in votes]} for i in private["first"]}

    # Share of what a question asks for that each search brought, as the mean of two readers.
    said = [{r["id"]: r for f in private["asked"][str(rep)] for r in response(f)} for rep in range(2)]
    questions = {}
    for n, q in private["questions"].items():
        row = {"event": q["event"], "question": asked(made[q["event"]]["current"])[q["at"]]["question"]}
        for arm in ARMS:
            got = [(len(said[rep][n]["AB"[sides(q["first"], rep).index(arm)]]), len(said[rep][n]["asked"])) for rep in range(2)] if q["read"] else [(0, 1)] * 2
            row[arm] = {"shown": asked(made[q["event"]][arm])[q["at"]]["status"], "share": sum(g / a for g, a in got) / 2, "readers": [g for g, _ in got]}
        questions[n] = row
    out = {"preference": {"total": dict(Counter(e["outcome"] for e in events.values())), "events": events}, "arms": {}}

    verdicts = {r["id"]: r for f in private["verify"] for r in response(f)}
    out["claims"] = {c: {**x, **private["brief"][private["passages"][x["passage"]]["in"]], "verdict": verdicts[c]["verdict"], "reason": verdicts[c]["reason"]} for c, x in private["claims"].items()}
    checked = {r["id"]: r for f in private["pages"] for r in response(f)}
    out["documents"] = {n: {k: d[k] for k in ("event", "arm", "id", "address")} | {k: checked[n][k] for k in ("opened", "confirmed", "unclear", "wrong")} for n, d in private["documents"].items()}
    for arm in ARMS:
        rows, mine = [q[arm] for q in questions.values()], {p for p, x in private["passages"].items() if private["brief"][x["in"]]["arm"] == arm}
        shown = [r for r in rows if r["shown"] in ("found", "partly")]
        errors = {v: {c["passage"] for c in out["claims"].values() if c["arm"] == arm and c["verdict"] == v} for v in ("material", "minor")}
        docs = [d for i in made for part in brought(made[i][arm]) for d in part]
        seen = [d for d in out["documents"].values() if d["arm"] == arm and d["opened"]]
        out["arms"][arm] = {
            "questions": len(rows), "shown_as_answered": len(shown), "of_those_empty": sum(not any(r["readers"]) for r in shown),
            "not_shown_but_answered": sum(all(r["readers"]) for r in rows if r not in shown), "delivered": round(sum(r["share"] for r in rows) / len(rows), 4),
            "something_delivered": sum(all(r["readers"]) for r in rows), "status": dict(Counter(r["shown"] for r in rows)),
            "documents": len(docs), "unread_places": sum(len(unread(made[i][arm])) for i in made), "passages": len(mine), "passages_with_material_error": len(errors["material"]),
            "passages_with_minor_error_only": len(errors["minor"] - errors["material"]), "pages_opened": len(seen), "pages_with_a_wrong_figure": sum(bool(d["wrong"]) for d in seen),
            "characters": round(sum(len(made[i][arm]["text"]) for i in made) / len(made)), "calls": sum(sum(made[i][arm]["calls"].values()) for i in made)}
        print(arm, out["arms"][arm])
    gaps, rng = [[q["opened"]["share"] - q["current"]["share"] for q in questions.values() if q["event"] == i] for i in private["first"]], random.Random(1)
    draws = sorted(sum(map(sum, pick)) / sum(map(len, pick)) for pick in ([rng.choice(gaps) for _ in gaps] for _ in range(10000)))
    old, new, wins = out["arms"]["current"], out["arms"]["opened"], Counter(e["outcome"] for e in events.values())
    out["delivered_difference"] = {"mean": round(new["delivered"] - old["delivered"], 4), "interval_95": [round(draws[249], 4), round(draws[9749], 4)],
                                   "better": sum(q["opened"]["share"] > q["current"]["share"] for q in questions.values()), "worse": sum(q["opened"]["share"] < q["current"]["share"] for q in questions.values())}
    out["rule"] = {"1 empty answers at most half": 2 * new["of_those_empty"] <= old["of_those_empty"], "2 delivered at most 5 points lower": new["delivered"] >= old["delivered"] - 0.05,
                   "3 at most three more events lost than won": wins["current"] - wins["opened"] <= 3, "4 at most five more passages with a material error": new["passages_with_material_error"] <= old["passages_with_material_error"] + 5,
                   "5 at most two more pages with a wrong figure": new["pages_with_a_wrong_figure"] <= old["pages_with_a_wrong_figure"] + 2}
    out["questions"] = questions
    print(out["preference"]["total"], out["delivered_difference"], out["rule"], sep="\n")
    write(HERE / "summary.json", out)


if __name__ == "__main__":
    {f.__name__: f for f in (freeze, collect, step, judge, verify, summarize)}[sys.argv[1]]()
