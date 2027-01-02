"""Two-angle test (PROTOCOL.md). Stages: freeze, collect, step (repeat until nothing is pending), judge, verify, summarize."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import importlib.util, json, random, subprocess, sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("turning_run", HERE.parent / "turning_point" / "run.py")
tp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tp)
read, write, dumps, base, REPO = tp.read, tp.write, tp.dumps, tp.base, tp.REPO
tp.HERE, tp.WORK, tp.SEED = HERE, Path("/home/claude/bench/ta"), 20261229
WORK = tp.WORK
# "current" is main at 3ff6f8a, checked out next to the work files: git worktree add --detach WORK/main 3ff6f8a
tp.ARMS = ARMS = {"current": WORK / "main", "same": REPO, "angles": REPO}
RIVALS, AUDITED = ("current", "same"), ("current", "angles")
JUDGE = (base.JUDGE.replace("一則公司公告、共用的證據，以及兩份深度假說 A、B。", "一則公司公告，以及兩份深度假說 A、B，各自附上它拿到的證據。")
         .replace('"reason":"具體一兩句話"}。', '"reason":"具體一兩句話","decisive":["A:E7"]}。\n'
                  "decisive 最多三個：勝負主要靠勝方拿到的某筆證據時，寫出是哪一份的哪個編號；不是靠證據分出勝負，或 tie，就留空陣列。"))
assert JUDGE.count("各自附上它拿到的證據") == 1 and JUDGE.count("decisive 最多三個") == 1
tp_snap = tp.snap


def snap(): return tp_snap() | {f"turning_point/{n}": tp.sha(HERE.parent / "turning_point" / n) for n in ("run.py", "arm.py")}


def freeze():
    if (HERE / "freeze.json").exists():
        raise RuntimeError("already frozen")
    hashes = snap()
    for name in ("discovery", "estimates", "native_check", "research", "auto_questions", "adapters"):
        assert hashes[f"current:research_app/{name}.py"] == hashes[f"angles:research_app/{name}.py"], name
    write(HERE / "freeze.json", {"frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "seed": tp.SEED, "hashes": hashes})


def arms():
    """Every arm with the answers so far, each run by its own checkout. The same call in two arms has one answer."""
    collected = {i: row for name in read(HERE / "collected_files.json") for i, row in tp.response(name).items()}
    for name, value in (("collected", collected), ("answers", tp.answers())):
        write(WORK / f"{name}.json", value)
    out = {}
    for arm, root in ARMS.items():
        files = (HERE / "arm.py", root, HERE / "events.json", WORK / "collected.json", WORK / "answers.json", WORK / f"{arm}.json")
        subprocess.run([sys.executable, *map(str, files), *["same"] * (arm == "same")], check=True, cwd=root)
        out[arm] = read(WORK / f"{arm}.json")
    return out


tp.snap, tp.arms = snap, arms


def step():
    tp.frozen()
    done, seen = Counter(), set()
    for arm, rows in arms().items():
        waiting = {"DeepBrief": [], "GapPlan": [], "SearchPass": []}
        for i, row in rows.items():
            done[arm, "final" if "final" in row else "draft" if "draft" in row else "nothing"] += 1
            for call in row["pending"]:
                if call["key"] not in seen:
                    seen.add(call["key"])
                    waiting[call["schema"]].append((i, call))
        ids = list(dict.fromkeys(i for i, _ in waiting["SearchPass"]))
        groups = [[c] for c in waiting["DeepBrief"]] + tp.halves(waiting["GapPlan"], 4)
        groups += [[c for c in waiting["SearchPass"] if c[0] in pair] for pair in tp.halves(ids, 2)]
        for group in groups:
            form, labels = group[0][1]["schema"], {f"T{n}": call for n, (_, call) in enumerate(group, 1)}
            name = {"DeepBrief": "b", "GapPlan": "p", "SearchPass": "s"}[form] + tp.short(arm, *(c["key"] for c in labels.values()))
            web = form == "SearchPass"
            text = (f"This file holds {len(labels)} independent task(s): {', '.join(labels)}." + " Each has its own budget." * web + " Write one JSON object whose keys are the "
                    "task names. Every value must match the schema" + (", plus one extra key \"seen_urls\": every URL returned by a search or opened for that task" if web else "") +
                    f".\n\nSCHEMA\n{json.dumps(group[0][1]['json'], ensure_ascii=False)}" + "".join(f"\n\n===== {n} =====\n{c['text']}" for n, c in labels.items()))
            tp.emit(name, text, "calls", {"root": str(ARMS[arm]), "tasks": {n: form for n in labels}}, web=web)
            write(WORK / f"{name}.keys.json", {n: c["key"] for n, c in labels.items()})
    print(dict(done))


def judge():
    tp.frozen()
    made, title, ids = tp.finished(), tp.head(), [e["id"] for e in tp.events()]
    assert all(made[arm][i]["draft"] == made["current"][i]["draft"] for arm in ARMS for i in ids), "the draft is shared"
    def slim(out): return {k: v for k, v in out.items() if k != "markdown"}  # ``text`` is what the judges read
    write(HERE / "briefs.json", {i: {"draft": slim(made["current"][i]["draft"]), **{arm: made[arm][i] | {"final": slim(made[arm][i]["final"]), "draft": None} for arm in ARMS}} for i in ids})
    rng = random.Random(tp.SEED)
    private = {"first": {r: {i: rng.randrange(2) for i in ids} for r in RIVALS}, "judge": {r: {"0": [], "1": []} for r in RIVALS}, "audit": {"0": [], "1": []}, "brief": {}}
    for rival in RIVALS:
        # The same evidence gives the same call and so the same brief; there is nothing to judge then.
        differ = [i for i in ids if made["angles"][i]["text"] != made[rival][i]["text"]]
        for rep in range(2):
            for part in range(4):
                text, group = JUDGE, differ[part::4]
                for i in group:
                    order = ("angles", rival) if private["first"][rival][i] ^ rep else (rival, "angles")
                    text += f"\n\n######## 事件 {i}\n{title[i]}" + "".join(
                        f"\n\n=== {side} 的證據 ===\n{dumps(made[arm][i]['evidence'])}\n\n=== {side} ===\n{made[arm][i]['text']}" for side, arm in zip("AB", order))
                private["judge"][rival][str(rep)].append("j" + tp.short("judge", rival, rep, part))
                tp.emit(private["judge"][rival][str(rep)][-1], text, "votes", {"ids": group})
    rows = [(i, arm) for i in ids for arm in AUDITED]
    rng.shuffle(rows)
    for i, arm in rows:
        private["brief"]["k" + tp.short("audit", i, arm)[:6]] = {"event": i, "arm": arm}
    names = list(private["brief"])
    for who in range(2):
        for part in range(4):
            group = names[part::4][::-1 if who else 1]
            private["audit"][str(who)].append("a" + tp.short("audit", who, part))
            tp.emit(private["audit"][str(who)][-1], base.AUDIT + "".join(tp.material(n, private, made, title) for n in group), "audit", {"ids": group})
    write(HERE / "private.json", private)


def origin(row):
    """Evidence id to what brought it in: the first collection, or a question from one side."""
    found = [(q.get("side", "size"), s["url"]) for q in row["final"]["refinement"]["questions"] for s in q["sources"]]
    ids, late = [e["id"] for e in row["evidence"]], row["evidence"][len(row["evidence"]) - len(found):]
    assert [e["source"] for e in late] == [url for _, url in found]
    return dict(zip(ids, ["first"] * (len(ids) - len(found)) + [side for side, _ in found]))


def agreed(private, made, rival):
    def vote(r, rep):
        order = ("angles", rival) if private["first"][rival][r["id"]] ^ rep else (rival, "angles")
        named = [(order["AB".index(x[0])], x[2:]) for x in r["decisive"]]
        return {"arm": "tie" if r["winner"] == "tie" else order["AB".index(r["winner"])], "reason": r["reason"],
                "decisive": [{"arm": arm, "id": e, "from": origin(made[arm][r["id"]]).get(e)} for arm, e in named]}
    votes = [{r["id"]: vote(r, rep) for f in private["judge"][rival][str(rep)] for r in tp.response(f)} for rep in range(2)]
    rows = {i: {"outcome": "same brief" if i not in votes[0] else votes[0][i]["arm"] if votes[0][i]["arm"] == votes[1][i]["arm"] != "tie" else "undecided",
                "votes": [v[i] for v in votes if i in v]} for i in private["first"][rival]}
    total = Counter(r["outcome"] for r in rows.values())
    return {"total": dict(total), "sign_p": tp.sign(total["angles"], total[rival]), "events": rows}


def summarize():
    tp.frozen()
    private, made = read(HERE / "private.json"), tp.finished()
    out = {"preference": {r: agreed(private, made, r) for r in RIVALS}, "arms": {}}
    verdicts = {r["id"]: r for f in private.get("verify", []) for r in tp.response(f)}
    out["claims"] = {c: {**x, **private["brief"][x["brief"]], "verdict": verdicts[c]["verdict"], "reason": verdicts[c]["reason"]} for c, x in private.get("claims", {}).items()}
    for arm, rows in made.items():
        finals, lengths = [r["final"] for r in rows.values()], [len(r["text"]) for r in rows.values()]
        worked, asked = [s for f in finals for s in f["estimates"]], [q for f in finals for q in f["refinement"]["questions"]]
        sides = {side: [q for q in asked if q.get("side", "size") == side] for side in ("size", "again", "challenge")}
        kinds = Counter(r["kind"] for f in finals for r in f["audit"]["open"])
        out["arms"][arm] = {
            "listed_by_verdict": dict(Counter(c["verdict"] for c in out["claims"].values() if c["arm"] == arm)),
            "characters": [min(lengths), round(sum(lengths) / len(lengths)), max(lengths)], "refinement": dict(Counter(f["refinement"]["status"] for f in finals)),
            "questions": {k: {"asked": len(v), "answered": sum(q["status"] == "found" for q in v), "documents": sum(len(q["sources"]) for q in v)} for k, v in sides.items() if v},
            "evidence": sum(len(r["evidence"]) for r in rows.values()), "calls": sum(sum(r["calls"].values()) for r in rows.values()),
            "estimates": len(worked), "worked_out": sum(s["result"] is not None for s in worked), "disclosed_figures": sum(f["audit"]["disclosed"] for f in finals),
            "without_origin": sum(kinds[k] for k in ("figure", "derived", "untraced", "differs", "unmarked"))}
        print(arm, out["arms"][arm])
    for rival, row in out["preference"].items():
        print("angles vs", rival, row["total"], row["sign_p"])
    write(HERE / "summary.json", out)


if __name__ == "__main__":
    {f.__name__: f for f in (freeze, tp.collect, step, judge, tp.verify, summarize)}[sys.argv[1]]()
