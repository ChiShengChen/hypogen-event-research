"""Estimate-format test (PROTOCOL.md). Stages: freeze, step (twice: drafts, rewrites), judge, verify, summarize."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import hashlib, importlib.util, json, random, shutil, sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("refine_run", HERE.parent / "brief_refine" / "run.py")
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
from research_app import brief_refine, deep_brief  # noqa: E402
from research_app.research import build_context  # noqa: E402

base, REFINE, SEED, WORK = old.base, HERE.parent / "brief_refine", 20261227, Path("/home/claude/bench/es2")
base.HERE, base.WORK = HERE, WORK
read, write, dumps, emit, response, text_of, sign = base.read, base.write, base.dumps, base.emit, base.response, base.text_of, base.sign
ARMS = ("current", "estimates")
JUDGE = base.JUDGE.replace('"reason":"具體一兩句話"}。', '"reason":"具體一兩句話","clearer":"A"或"B"或"tie"}。\n'
                           "clearer 另外單獨回答，不影響 winner：哪一份更容易分清楚「公司揭露的數字」和「帶假設的推估」。")
assert JUDGE != base.JUDGE


def short(*parts): return hashlib.sha256(":".join(map(str, (SEED, *parts))).encode()).hexdigest()[:10]


def snap():
    files = [HERE / n for n in ("run.py", "check.py", "PROTOCOL.md")] + [REFINE / n for n in ("run.py", "briefs.json", "evidence.json")]
    files += [old.SPLIT / n for n in ("run.py", "check.py", "events.json", "briefs.json")]
    files += [base.ROOT / "research_app" / n for n in ("estimates.py", "brief_refine.py", "deep_brief.py", "native_check.py", "discovery.py", "auto_questions.py", "research.py")]
    return {str(p.relative_to(base.ROOT)): base.sha(p) for p in files}


def frozen():
    if read(HERE / "freeze.json")["hashes"] != snap():
        raise RuntimeError("frozen inputs changed")


def freeze():
    if (HERE / "freeze.json").exists():
        raise RuntimeError("already frozen")
    write(HERE / "freeze.json", {"frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "seed": SEED, "hashes": snap()})


def earlier():
    """Saved plans and searches of the gap-search test, by prompt key."""
    out = {}
    for p in (REFINE / "responses").glob("*.keys.json"):
        value = read(p.with_name(p.name.replace(".keys.json", ".json")))
        out.update({key: value[label] if label != "*" else value for label, key in read(p).items()})
    return out


def inputs():
    """Per event: the first evidence, the evidence after the second search, and the ids that search added."""
    saved, drafts, expected, out = earlier(), read(old.SPLIT / "briefs.json"), read(REFINE / "evidence.json"), {}
    for e in old.events():
        event, engine = old.start(e), old.Replay(saved)
        plan = engine._generate(brief_refine.GapPlan, brief_refine.PLAN_PROMPT,
                                deep_brief.packet_for(build_context(event))[1] | {"draft": drafts[e["id"]]["old"]["brief"]})
        docs, _ = brief_refine.look_up(event, plan, engine, live_now=False)
        full = event.model_copy(update={"documents": [*event.documents, *docs]})
        seen = [{"id": r["id"], "source": r["source"], "published_at": r["published_at"], "quote": r["quote"]} for r in deep_brief.numbered(build_context(full))["evidence"]]
        assert seen == expected[e["id"]]["refine"], e["id"]
        out[e["id"]] = (build_context(event), build_context(full), {d.id for d in docs}, seen)
    return out


def written(name, report, **extra):
    """The brief from a saved answer, or ``None`` after writing the task that asks for it."""
    answer = WORK / f"{name}.response.json"
    engine = base.Engine(response(name) if answer.exists() else None)
    try:
        return deep_brief.generate(report, engine, **extra)
    except LookupError:
        emit(name, engine.prompt, "brief")


def made():
    out, keep = {}, read(REFINE / "briefs.json")
    for i, (first, full, added, _) in inputs().items():
        current = base.Engine({**keep[i]["refine"]["brief"], "estimates": []})
        draft = written("d" + short(i, "draft"), first)
        out[i] = {"current": deep_brief.generate(full, current), "draft": draft,
                  "estimates": draft and written("b" + short(i, "rewrite"), full, draft=draft["brief"], new_ids=added)}
    return out


def step():
    frozen()
    WORK.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HERE / "check.py", WORK / "check.py")
    arms = made()
    print("drafts", sum(a["draft"] is not None for a in arms.values()), "rewrites", sum(a["estimates"] is not None for a in arms.values()))


def head(): return {e["id"]: f"公告：{e['source_title']}（{e['target']}，{e['as_of']}）" for e in old.events()}


def judge():
    frozen()
    briefs, packs, title = made(), {i: row[3] for i, row in inputs().items()}, head()
    write(HERE / "briefs.json", {i: {a: {k: o[k] for k in ("brief", "estimates", "audit")} for a, o in arms.items()} for i, arms in briefs.items()})
    rng, ids = random.Random(SEED), list(briefs)
    private = {"first": {i: rng.randrange(2) for i in ids}, "judge": {"0": [], "1": []}, "audit": {"0": [], "1": []}, "brief": {}}
    for rep in range(2):
        for part in range(4):
            text, group = JUDGE, ids[part::4]
            for i in group:
                a, b = ARMS if private["first"][i] ^ rep else ARMS[::-1]
                text += f"\n\n######## 事件 {i}\n{title[i]}\n\n=== 證據 ===\n{dumps(packs[i])}\n\n=== A ===\n{text_of(briefs[i][a])}\n\n=== B ===\n{text_of(briefs[i][b])}"
            private["judge"][str(rep)].append("j" + short("judge", rep, part))
            emit(private["judge"][str(rep)][-1], text, "votes", group)
    rows = [(i, a) for i in ids for a in ARMS]
    rng.shuffle(rows)
    for i, a in rows:
        private["brief"]["k" + short("audit", i, a)[:6]] = {"event": i, "arm": a}
    names = list(private["brief"])
    for who in range(2):
        for part in range(4):
            group = names[part::4][::-1 if who else 1]
            private["audit"][str(who)].append("a" + short("audit", who, part))
            emit(private["audit"][str(who)][-1], base.AUDIT + "".join(material(n, private, briefs, packs, title) for n in group), "audit", group)
    write(HERE / "private.json", private)


def material(name, private, briefs, packs, title):
    i, a = private["brief"][name]["event"], private["brief"][name]["arm"]
    return f"\n\n######## {name}\n{title[i]}\n\n=== evidence ===\n{dumps(packs[i])}\n\n=== brief ===\n{text_of(briefs[i][a])}"


def verify():
    frozen()
    private, briefs, packs, title = read(HERE / "private.json"), made(), {i: row[3] for i, row in inputs().items()}, head()
    listed = {n: [] for n in private["brief"]}
    for who in range(2):
        for f in private["audit"][str(who)]:
            for r in response(f):
                listed[r["id"]] += [{**x, "auditor": who} for x in r["errors"]]
    names = [n for n in listed if listed[n]]
    private["claims"], private["verify"], parts = {}, [], max(1, -(-len(names) // 5))
    for part in range(parts):
        group, rows = names[part::parts], []
        for n in group:
            for k, x in enumerate(listed[n]):
                cid = "e" + short("claim", n, k)[:7]
                private["claims"][cid] = {"brief": n, **x}
                rows.append({"brief": n, "id": cid, "quote": x["quote"], "why": x["why"]})
        random.Random(part).shuffle(rows)
        private["verify"].append("v" + short("verify", part))
        emit(private["verify"][-1], base.VERIFY + "".join(material(n, private, briefs, packs, title) for n in group) + "\n\n######## claims\n" + dumps(rows), "verify", [r["id"] for r in rows])
    write(HERE / "private.json", private)
    print(len(private["claims"]), "listed errors")


def agreed(private, key):
    def arm(r, rep): return "tie" if r[key] == "tie" else ARMS[0] if (r[key] == "A") == bool(private["first"][r["id"]] ^ rep) else ARMS[1]
    votes = [{r["id"]: (arm(r, rep), r["reason"]) for f in private["judge"][str(rep)] for r in response(f)} for rep in range(2)]
    rows = {i: {"outcome": votes[0][i][0] if votes[0][i][0] == votes[1][i][0] != "tie" else "undecided", "votes": [v[i] for v in votes]} for i in private["first"]}
    total = Counter(r["outcome"] for r in rows.values())
    return {"total": dict(total), "sign_p": sign(total[ARMS[0]], total[ARMS[1]]), "events": rows}


def summarize():
    frozen()
    private, briefs = read(HERE / "private.json"), made()
    out = {"preference": agreed(private, "winner"), "clarity": agreed(private, "clearer"), "arms": {}}
    verdicts = {r["id"]: r for f in private.get("verify", []) for r in response(f)}
    out["claims"] = {c: {**x, **private["brief"][x["brief"]], "verdict": verdicts[c]["verdict"], "reason": verdicts[c]["reason"]} for c, x in private.get("claims", {}).items()}
    for arm in (*ARMS, "draft"):
        rows = [b[arm] for b in briefs.values()]
        kinds, worked = Counter(r["kind"] for b in rows for r in b["audit"]["open"]), [s for b in rows for s in b["estimates"]]
        lengths = [len(text_of(b)) for b in rows]
        out["arms"][arm] = {
            "listed_by_verdict": dict(Counter(c["verdict"] for c in out["claims"].values() if c["arm"] == arm)),
            "characters": [min(lengths), round(sum(lengths) / len(lengths)), max(lengths)],
            "figures": {k: sum(b["audit"][k] if k == "disclosed" else len(b["audit"][k]) for b in rows) for k in ("disclosed", "estimated", "labelled")},
            "open": dict(kinds), "without_origin": sum(kinds[k] for k in ("figure", "derived", "untraced", "differs", "unmarked")),
            "estimates": len(worked), "worked_out": sum(s["result"] is not None for s in worked), "with_a_reminder": sum(bool(s["problems"]) for s in worked),
            "inputs": {k: sum(len(s[k]) for s in worked) for k in ("disclosed", "unverified", "assumed")}}
        print(arm, out["arms"][arm])
    print(out["preference"]["total"], out["preference"]["sign_p"], out["clarity"]["total"])
    write(HERE / "summary.json", out)


if __name__ == "__main__":
    {"freeze": freeze, "step": step, "judge": judge, "verify": verify, "summarize": summarize}[sys.argv[1]]()
