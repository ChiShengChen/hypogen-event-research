"""Undated-document test (PROTOCOL.md). Stages: freeze, collect, step (repeat until nothing is pending), judge, verify, summarize."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import importlib.util, json, random, subprocess, sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("turning_run", HERE.parent / "turning_point" / "run.py")
tp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tp)
read, write, dumps, base, REPO = tp.read, tp.write, tp.dumps, tp.base, tp.REPO
tp.HERE, tp.WORK, tp.SEED = HERE, Path("/home/claude/bench/un"), 20261230
WORK = tp.WORK
# "current" is main at c37808c, checked out next to the work files: git worktree add --detach WORK/main c37808c
tp.ARMS = ARMS = {"current": WORK / "main", "undated": REPO}


def swap(text, *pairs):
    for old, new in pairs:
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    return text


COLLECT = swap(base.COLLECT, ('"published_on":"YYYY-MM-DD","summary"', '"published_on":"YYYY-MM-DD" or null,"covers":"..." or null,"summary"'))
JUDGE = swap(base.JUDGE, ("一則公司公告、共用的證據，以及兩份深度假說 A、B。", "一則公司公告，以及兩份深度假說 A、B，各自附上它拿到的證據。"),
             ('"reason":"具體一兩句話"}。', '"reason":"具體一兩句話","decisive":["A:E7"]}。\n'
              "decisive 最多三個：勝負主要靠勝方拿到的某筆證據時，寫出是哪一份的哪個編號；不是靠證據分出勝負，或 tie，就留空陣列。"))
AUDIT = swap(base.AUDIT, ("推估沒有依據或沒有寫明假設。", "推估沒有依據或沒有寫明假設；開頭寫著「文件未標示發布日期」的證據，被說成最新或現況，或全文都沒交代它的期間。"))
tp_snap = tp.snap


def snap(): return tp_snap() | {f"turning_point/{n}": tp.sha(HERE.parent / "turning_point" / n) for n in ("run.py", "arm.py")}


def freeze():
    if (HERE / "freeze.json").exists():
        raise RuntimeError("already frozen")
    hashes = snap()
    for name in ("estimates", "native_check", "auto_questions", "adapters"):
        assert hashes[f"current:research_app/{name}.py"] == hashes[f"undated:research_app/{name}.py"], name
    write(HERE / "freeze.json", {"frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "seed": tp.SEED, "hashes": hashes})


def collect():
    """The three collection rounds, once per event, with this branch's instruction. Two events to an agent."""
    tp.frozen()
    names = []
    for group in tp.halves(tp.events(), 2):
        text = swap(COLLECT, ('Output JSON: {"rounds"', f"This file holds {len(group)} independent events: {', '.join(e['id'] for e in group)}; each has its own budget. "
                              'Output one JSON object whose keys are the event ids, each value: {"rounds"'))
        for e in group:
            cap = base.Capture()
            base.discovery.collect(base.event_for(e), cap, linkages=False, live_now=True, undated=True)
            shared = {k: cap.calls[0][1].get(k) for k in ("event", "target", "horizon", "allowed_domains")} | {"announcement_url": e["url"], "today": "2026-12-22"}
            text += f"\n\n######## {e['id']}\n{dumps(shared)}" + "".join(f"\n\nROUND {n}\n{i}" for n, (i, _) in enumerate(cap.calls, 1))
        names.append("c" + tp.short("collect", *(e["id"] for e in group)))
        tp.emit(names[-1], text, "rounds", {"root": str(REPO), "ids": [e["id"] for e in group]}, web=True)
    write(HERE / "collected_files.json", names)


def arms():
    """Both arms with the answers so far, each run by its own checkout. The same call in both has one answer."""
    collected = {i: row for name in read(HERE / "collected_files.json") for i, row in tp.response(name).items()}
    for name, value in (("collected", collected), ("answers", tp.answers())):
        write(WORK / f"{name}.json", value)
    out = {}
    for arm, root in ARMS.items():
        files = (HERE / "arm.py", root, HERE / "events.json", WORK / "collected.json", WORK / "answers.json", WORK / f"{arm}.json")
        subprocess.run([sys.executable, *map(str, files)], check=True, cwd=root)
        out[arm] = read(WORK / f"{arm}.json")
    return out


tp.snap, tp.arms = snap, arms


def ready(pending):
    """Calls whose input is complete. The product goes on past an unanswered call as it does past a failed one."""
    plans, searches = [c for c in pending if c["schema"] == "GapPlan"], [c for c in pending if c["schema"].endswith("SearchPass")]
    return plans[:1] + searches or pending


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
        ids = list(dict.fromkeys(i for i, _ in waiting["Search"]))
        groups = [[c] for c in waiting["DeepBrief"]] + tp.halves(waiting["GapPlan"], 4)
        groups += [[c for c in waiting["Search"] if c[0] in pair] for pair in tp.halves(ids, 2)]
        for group in groups:
            form, labels = group[0][1]["schema"], {f"T{n}": call for n, (_, call) in enumerate(group, 1)}
            web = form.endswith("SearchPass")
            name = ("s" if web else {"DeepBrief": "b", "GapPlan": "p"}[form]) + tp.short(arm, *(c["key"] for c in labels.values()))
            text = (f"This file holds {len(labels)} independent task(s): {', '.join(labels)}." + " Each has its own budget." * web + " Write one JSON object whose keys are the "
                    "task names. Every value must match the schema" + (", plus one extra key \"seen_urls\": every URL returned by a search or opened for that task" if web else "") +
                    f".\n\nSCHEMA\n{json.dumps(group[0][1]['json'], ensure_ascii=False)}" + "".join(f"\n\n===== {n} =====\n{c['text']}" for n, c in labels.items()))
            tp.emit(name, text, "calls", {"root": str(ARMS[arm]), "tasks": {n: form for n in labels}}, web=web)
            write(WORK / f"{name}.keys.json", {n: c["key"] for n, c in labels.items()})
    print(dict(done))


def order(private, i, rep): return ("undated", "current") if private["first"][i] ^ rep else ("current", "undated")


def judge():
    tp.frozen()
    made, title, ids = tp.finished(), tp.head(), [e["id"] for e in tp.events()]
    def slim(out): return {k: v for k, v in out.items() if k != "markdown"}  # ``text`` is what the judges read
    write(HERE / "briefs.json", {i: {arm: made[arm][i] | {k: slim(made[arm][i][k]) for k in ("draft", "final")} for arm in ARMS} for i in ids})
    rng = random.Random(tp.SEED)
    private = {"first": {i: rng.randrange(2) for i in ids}, "judge": {"0": [], "1": []}, "audit": {"0": [], "1": []}, "brief": {}}
    # The same evidence gives the same call and so the same brief; there is nothing to judge then.
    differ = [i for i in ids if made["undated"][i]["text"] != made["current"][i]["text"]]
    for rep in range(2):
        for part in range(4):
            text, group = JUDGE, differ[part::4]
            for i in group:
                text += f"\n\n######## 事件 {i}\n{title[i]}" + "".join(
                    f"\n\n=== {side} 的證據 ===\n{dumps(made[arm][i]['evidence'])}\n\n=== {side} ===\n{made[arm][i]['text']}" for side, arm in zip("AB", order(private, i, rep)))
            private["judge"][str(rep)].append("j" + tp.short("judge", rep, part))
            tp.emit(private["judge"][str(rep)][-1], text, "votes", {"ids": group})
    rows = [(i, arm) for i in ids for arm in ARMS]
    rng.shuffle(rows)
    for i, arm in rows:
        private["brief"]["k" + tp.short("audit", i, arm)[:6]] = {"event": i, "arm": arm}
    names = list(private["brief"])
    for who in range(2):
        for part in range(4):
            group = names[part::4][::-1 if who else 1]
            private["audit"][str(who)].append("a" + tp.short("audit", who, part))
            tp.emit(private["audit"][str(who)][-1], AUDIT + "".join(tp.material(n, private, made, title) for n in group), "audit", {"ids": group})
    write(HERE / "private.json", private)


def origin(row):
    """Evidence id to where it came from: ``first`` collection or a question's side, and whether it is undated."""
    found = [(q["side"], s["url"]) for q in row["final"]["refinement"]["questions"] for s in q["sources"]]
    rows, late = row["evidence"], row["evidence"][len(row["evidence"]) - len(found):]
    assert [e["source"] for e in late] == [url for _, url in found]
    sides = ["first"] * (len(rows) - len(found)) + [side for side, _ in found]
    return {e["id"]: side + (", undated" if e["published_at"] is None else "") for e, side in zip(rows, sides)}


def preference(private, made):
    def vote(r, rep):
        sides = order(private, r["id"], rep)
        named = [(sides["AB".index(x[0])], x[2:]) for x in r["decisive"]]
        return {"arm": "tie" if r["winner"] == "tie" else sides["AB".index(r["winner"])], "reason": r["reason"],
                "decisive": [{"arm": arm, "id": e, "from": origin(made[arm][r["id"]]).get(e)} for arm, e in named]}
    votes = [{r["id"]: vote(r, rep) for f in private["judge"][str(rep)] for r in tp.response(f)} for rep in range(2)]
    rows = {i: {"outcome": "same brief" if i not in votes[0] else votes[0][i]["arm"] if votes[0][i]["arm"] == votes[1][i]["arm"] != "tie" else "undecided",
                "undated_documents": sum("undated" in v for v in origin(made["undated"][i]).values()), "votes": [v[i] for v in votes if i in v]} for i in private["first"]}
    total = Counter(r["outcome"] for r in rows.values())
    return {"total": dict(total), "sign_p": tp.sign(total["undated"], total["current"]), "events": rows}


def summarize():
    tp.frozen()
    private, made = read(HERE / "private.json"), tp.finished()
    out = {"preference": preference(private, made), "arms": {}}
    verdicts = {r["id"]: r for f in private.get("verify", []) for r in tp.response(f)}
    out["claims"] = {c: {**x, **private["brief"][x["brief"]], "verdict": verdicts[c]["verdict"], "reason": verdicts[c]["reason"]} for c, x in private.get("claims", {}).items()}
    for arm, rows in made.items():
        finals, lengths = [r["final"] for r in rows.values()], [len(r["text"]) for r in rows.values()]
        worked, asked = [s for f in finals for s in f["estimates"]], [q for f in finals for q in f["refinement"]["questions"]]
        kinds = Counter(r["kind"] for f in finals for r in f["audit"]["open"])
        out["arms"][arm] = {
            "listed_by_verdict": dict(Counter(c["verdict"] for c in out["claims"].values() if c["arm"] == arm)),
            "characters": [min(lengths), round(sum(lengths) / len(lengths)), max(lengths)], "refinement": dict(Counter(f["refinement"]["status"] for f in finals)),
            "questions": {"asked": len(asked), "answered": sum(q["status"] == "found" for q in asked)},
            "evidence": dict(Counter(v for r in rows.values() for v in origin(r).values())), "calls": sum(sum(r["calls"].values()) for r in rows.values()),
            "estimates": len(worked), "worked_out": sum(s["result"] is not None for s in worked), "disclosed_figures": sum(f["audit"]["disclosed"] for f in finals),
            "without_origin": sum(kinds[k] for k in ("figure", "derived", "untraced", "differs", "unmarked"))}
        print(arm, out["arms"][arm])
    print("undated vs current", out["preference"]["total"], out["preference"]["sign_p"])
    write(HERE / "summary.json", out)


if __name__ == "__main__":
    {f.__name__: f for f in (freeze, collect, step, judge, tp.verify, summarize)}[sys.argv[1]]()
