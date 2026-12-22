"""Proofreading test (PROTOCOL.md). Stages: inputs, freeze, step (twice: briefs, last looks), judge, verify, summarize."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import hashlib, importlib.util, json, random, re, sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("turning_run", HERE.parent / "turning_point" / "run.py")
tp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tp)
read, write, dumps, short, REPO, DATA = tp.read, tp.write, tp.dumps, tp.short, tp.REPO, HERE.parent
tp.HERE, tp.WORK, tp.SEED = HERE, Path("/home/claude/bench/pr"), 20270102
WORK = tp.WORK
sys.path.insert(0, str(REPO))
from research_app import deep_brief, proofread  # noqa: E402
from research_app.adapters import AdapterError, Codex  # noqa: E402
from research_app.auto_intake import AutoInput, to_event  # noqa: E402
from research_app.research import build_context  # noqa: E402
from research_app.schema import Document  # noqa: E402

CUTOFF = datetime(2026, 12, 22, 23, 59, 59, tzinfo=timezone.utc)
ARMS = ("current", "checked")
PRODUCT = ("proofread", "deep_brief", "estimates", "native_check", "brief_refine", "auto_questions", "research", "adapters", "auto_intake", "schema")
# Events whose briefs were read while the pass was built.
TRIED = {"K03", "K08", "L02", "L03", "L04", "L05", "L08", "L11", "L12", "M02", "M03", "M05", "M06", "M07", "M09", "M10", "M11"}
PAIRS = ("你是獨立盲評員，不猜系統身分。每件有一則公司公告、證據 evidence、程式算好的推估 estimates，以及同一份深度假說裡的幾個段落，每段有 A、B 兩種寫法。"
         "estimates 的 only_this_moves 是只動一個假設、其他維持中間值的結果；lowest 與 highest 要 when 列出的值同時成立。\n"
         "逐段對照證據並重算，判斷哪一種寫法比較正確：數字、期間、口徑、條件、歸因與結論都要站得住。寫得長、寫得保守或附上算式，本身不加分；"
         "刪掉有用的判斷，或加進證據沒有的內容，要扣分。兩種一樣好就 tie。另外分別回答 A、B 有沒有會讓結論或影響大小改變的錯誤。\n"
         '只輸出 JSON 陣列，每段 {"id":"...","better":"A"或"B"或"tie","a_wrong":true或false,"b_wrong":true或false,"reason":"一句話，寫出關鍵的算式或證據"}。\n')
AUDIT = tp.base.AUDIT.replace("推估沒有依據或沒有寫明假設。", "推估沒有依據或沒有寫明假設；開頭寫著「文件未標示發布日期」的證據，被說成最新或現況，或全文都沒交代它的期間。")
assert AUDIT != tp.base.AUDIT


def inputs():
    """What the second writing of each recorded event was given: the evidence in its order, how much of it was new, and the draft."""
    rows, second = [], read(DATA / "brief_refine" / "evidence.json")
    for test, arm in (("turning_point", "current"), ("two_angles", "angles"), ("undated", "undated")):
        saved = read(DATA / test / "briefs.json")
        for e in read(DATA / test / "events.json"):
            if e["id"] not in TRIED:
                r = saved[e["id"]][arm]
                rows.append((test, e, r["evidence"], sum(len(q["sources"]) for q in r["final"]["refinement"]["questions"]), (r["draft"] or saved[e["id"]]["draft"])["brief"]))
    drafts = read(DATA / "estimates" / "briefs.json")
    rows += [("estimates", e, second[e["id"]]["refine"], len(second[e["id"]]["refine"]) - len(second[e["id"]]["draft"]), drafts[e["id"]]["draft"]["brief"])
             for e in read(DATA / "deep_brief_split" / "events.json")]
    write(HERE / "inputs.json", [{"id": e["id"], "test": test, **{k: e[k] for k in ("source_title", "target", "as_of")}, "new": new, "draft": draft,
                                  "evidence": [{k: r[k] for k in ("source", "published_at", "quote")} for r in evidence]} for test, e, evidence, new, draft in rows])
    print(len(rows), "events")


def events(): return read(HERE / "inputs.json")
def head(): return {e["id"]: f"公告：{e['source_title']}（{e['target']}，{e['as_of']}）" for e in events()}


def snap():
    files = [HERE / n for n in ("run.py", "check.py", "PROTOCOL.md", "inputs.json")] + [DATA / t / "run.py" for t in ("turning_point", "deep_brief_split")]
    return {str(p.relative_to(REPO)): tp.sha(p) for p in files + [REPO / "research_app" / f"{n}.py" for n in PRODUCT]}


def frozen():
    if read(HERE / "freeze.json")["hashes"] != snap():
        raise RuntimeError("frozen inputs changed")


def freeze():
    if (HERE / "freeze.json").exists():
        raise RuntimeError("already frozen")
    for row in events():
        report(row)
    write(HERE / "freeze.json", {"frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "seed": tp.SEED, "hashes": snap()})


def report(row):
    """The event as the second writing saw it, and the ids of what the second search had added."""
    event = to_event(AutoInput(text=row["source_title"])).model_copy(update={"as_of": CUTOFF, "research_target": row["target"]})
    docs = [Document(id=f"D{n:02}", source=e["source"], kind="disclosure", text_format="summary", paragraphs={"summary": e["quote"]}, obtained_at=CUTOFF,
                     published_at=e["published_at"] or CUTOFF, availability_basis="search_observed" if e["published_at"] else "search_undated")
            for n, e in enumerate(row["evidence"], 1)]
    context = build_context(event.model_copy(update={"documents": docs}))
    assert [(r["source"], r["quote"]) for r in deep_brief.numbered(context)["evidence"]] == [(e["source"], e["quote"]) for e in row["evidence"]], row["id"]
    return context, {d.id for d in docs[len(docs) - row["new"]:]}


class Replay(Codex):
    """The product's engine with saved answers in place of the model."""

    def __init__(self, answers):
        super().__init__()
        self.answers, self.pending = answers, []

    def _generate(self, schema, instruction, data):
        text = self._prompt(instruction, data, search=False)
        key = hashlib.sha256(f"{schema.__name__}:{text}".encode()).hexdigest()[:12]
        if key not in self.answers:
            self.pending.append((key, schema, text))
            raise AdapterError("pending")
        return schema.model_validate(self.answers[key])


def answers():
    out = {}
    for p in sorted(WORK.glob("*.key")):
        if (WORK / f"{p.stem}.response.json").exists():
            out[p.read_text()] = tp.response(p.stem)
    return out


def made():
    """Both versions of every brief, as far as the answers go, and the calls still open."""
    saved, out, pending = answers(), {}, []
    for row in events():
        engine, (context, fresh) = Replay(saved), report(row)
        try:
            brief = deep_brief.generate(context, engine, draft=row["draft"], new_ids=fresh)
            out[row["id"]] = {"current": brief, "checked": proofread.check(deep_brief.packet_for(context)[0], brief, engine)}
        except AdapterError:
            pass
        pending += [(row["id"], *call) for call in engine.pending]
    return out, pending


def step():
    frozen()
    WORK.mkdir(parents=True, exist_ok=True)
    _, pending = made()
    for i, key, schema, text in pending:
        name = {"DeepBrief": "b", "Proofread": "c"}[schema.__name__] + short(i, key)
        tp.emit(name, f"Write one JSON object that matches this schema.\n\nSCHEMA\n{json.dumps(schema.model_json_schema(), ensure_ascii=False)}\n\n===== TASK =====\n{text}",
                "calls", {"root": str(REPO), "schema": schema.__name__})
        (WORK / f"{name}.key").write_text(key)
    print(Counter(schema.__name__ for _, _, schema, _ in pending))


def finished():
    out, pending = made()
    assert not pending and len(out) == len(events()), "calls are still open"
    return out


def text_of(out):
    """What a reader sees, without the notes on the passes and the program's own check."""
    return deep_brief.markdown({**out, "refinement": None, "proofread": None, "sources": []}).split("## 程式核對")[0].strip()


def shown(row): return [{"id": f"E{n}", **e} for n, e in enumerate(row["evidence"], 1)]


def changes(out): return {i: out[i]["checked"].get("proofread", {}).get("corrections", []) for i in out}


def judge():
    frozen()
    out, title, rows = finished(), head(), {e["id"]: e for e in events()}
    write(HERE / "briefs.json", {i: {arm: {k: v[arm].get(k) for k in ("brief", "estimates", "audit", "proofread")} | {"text": text_of(v[arm])} for arm in ARMS} for i, v in out.items()})
    rng, edits = random.Random(tp.SEED), changes(out)
    private = {"first": {f"{i}-{n}": rng.randrange(2) for i in edits for n in range(1, len(edits[i]) + 1)}, "pairs": {"0": [], "1": []}, "audit": [], "brief": {}}
    changed = [i for i in edits if edits[i]]
    rng.shuffle(changed)
    for rep in range(2):
        for part, group in enumerate(tp.halves(changed, 6)):
            text, ids = PAIRS, []
            for i in group:
                text += f"\n\n######## 事件 {i}\n{title[i]}\n\n=== evidence ===\n{dumps(shown(rows[i]))}\n\n=== estimates ===\n{dumps([proofread._given(r) for r in out[i]['checked']['estimates']])}"
                for n, c in enumerate(edits[i], 1):
                    ids.append(f"{i}-{n}")
                    a, b = (c["before"], c["after"]) if private["first"][ids[-1]] ^ rep else (c["after"], c["before"])
                    text += f"\n\n=== 段落 {ids[-1]}（{c['where']}）===\nA：{a}\nB：{b}"
            private["pairs"][str(rep)].append("j" + short("pairs", rep, part))
            tp.emit(private["pairs"][str(rep)][-1], text, "pairs", {"ids": ids})
    # The two versions of an event go to different auditors. Where nothing changed there is one version.
    files = [[] for _ in range(11)]
    order = list(out)
    rng.shuffle(order)
    for n, i in enumerate(order):
        for arm, at in (("current", n), ("checked", n + 5)):
            if arm == "current" or edits[i] or out[i]["checked"]["proofread"]["completed"]:
                name = "k" + short("audit", i, arm)[:6]
                private["brief"][name] = {"event": i, "arm": arm}
                files[at % len(files)].append(name)
    for n, group in enumerate(files):
        rng.shuffle(group)
        private["audit"].append("a" + short("audit", n))
        tp.emit(private["audit"][-1], AUDIT + "".join(material(k, private, out, title, rows) for k in group), "audit", {"ids": group})
    write(HERE / "private.json", private)
    print(sum(map(len, edits.values())), "changed passages in", len(changed), "events")


def material(name, private, out, title, rows):
    i, arm = private["brief"][name]["event"], private["brief"][name]["arm"]
    return f"\n\n######## {name}\n{title[i]}\n\n=== evidence ===\n{dumps(shown(rows[i]))}\n\n=== brief ===\n{text_of(out[i][arm])}"


def bare(text): return re.sub(r"[\W_]+", "", text)


def verify():
    """One claim per listed error. A sentence that both versions share is shown in the first version only."""
    frozen()
    private, out, title, rows = read(HERE / "private.json"), finished(), head(), {e["id"]: e for e in events()}
    private["claims"], private["verify"], groups = {}, [], {}
    names = {(b["event"], b["arm"]): name for name, b in private["brief"].items()}
    for f in private["audit"]:
        for r in tp.response(f):
            i, arm = private["brief"][r["id"]]["event"], private["brief"][r["id"]]["arm"]
            for k, x in enumerate(r["errors"]):
                holds = [a for a in ARMS if bare(x["quote"]) in bare(text_of(out[i][a]))] or [arm]
                cid = "e" + short("claim", r["id"], k)[:7]
                private["claims"][cid] = {"event": i, "found_in": arm, "holds": holds, **x}
                groups.setdefault(names[i, holds[0]], []).append({"id": cid, "quote": x["quote"], "why": x["why"]})
    parts = max(1, -(-len(groups) // 7))
    for part in range(parts):
        group = list(groups)[part::parts]
        listed = [{"brief": n, **c} for n in group for c in groups[n]]
        random.Random(part).shuffle(listed)
        private["verify"].append("v" + short("verify", part))
        tp.emit(private["verify"][-1], tp.base.VERIFY + "".join(material(n, private, out, title, rows) for n in group) + "\n\n######## claims\n" + dumps(listed), "verify", {"ids": [c["id"] for c in listed]})
    write(HERE / "private.json", private)
    print(len(private["claims"]), "listed errors")


def summarize():
    frozen()
    private, out = read(HERE / "private.json"), finished()
    edits, votes = changes(out), {}
    for rep in range(2):
        for r in (r for f in private["pairs"][str(rep)] for r in tp.response(f)):
            before = "A" if private["first"][r["id"]] ^ rep else "B"
            votes.setdefault(r["id"], []).append({"better": "tie" if r["better"] == "tie" else "before" if r["better"] == before else "after",
                                                  "before_wrong": r["a_wrong" if before == "A" else "b_wrong"], "after_wrong": r["b_wrong" if before == "A" else "a_wrong"], "reason": r["reason"]})
    passages = {}
    for k, v in votes.items():
        i, n = k.rsplit("-", 1)
        both = {side: all(x[side] for x in v) for side in ("before_wrong", "after_wrong")}
        passages[k] = {**edits[i][int(n) - 1], "outcome": v[0]["better"] if v[0]["better"] == v[1]["better"] else "undecided", **both,
                       "neither_wrong_after": not any(x["after_wrong"] for x in v), "votes": v}
    total = Counter(p["outcome"] for p in passages.values())
    verdicts = {r["id"]: r for f in private.get("verify", []) for r in tp.response(f)}
    result = {"passages": {"total": dict(total), "sign_p": tp.sign(total["after"], total["before"]),
                           "error_removed": sum(p["before_wrong"] and p["neither_wrong_after"] for p in passages.values()),
                           "error_added": sum(p["after_wrong"] and not p["before_wrong"] for p in passages.values()), "each": passages},
              "claims": {c: {**x, "verdict": verdicts[c]["verdict"], "reason": verdicts[c]["reason"]} for c, x in private.get("claims", {}).items()}, "arms": {}}
    for arm in ARMS:
        texts, open_ = [len(text_of(v[arm])) for v in out.values()], Counter(r["kind"] for v in out.values() for r in v[arm]["audit"]["open"])
        result["arms"][arm] = {"listed_by_verdict": dict(Counter(c["verdict"] for c in result["claims"].values() if arm in c["holds"])),
                               "characters": [min(texts), round(sum(texts) / len(texts)), max(texts)], "without_origin": sum(open_[k] for k in ("figure", "derived", "untraced", "differs", "unmarked")),
                               "worked_out": sum(s["result"] is not None for v in out.values() for s in v[arm]["estimates"]), "estimates": sum(len(v[arm]["estimates"]) for v in out.values())}
        print(arm, result["arms"][arm])
    logs = [v["checked"]["proofread"] for v in out.values() if "proofread" in v["checked"]]
    result["pass"] = {"status": dict(Counter(r["status"] for r in logs)), "passages": sum(r["passages"] for r in logs), "corrections": sum(len(r["corrections"]) for r in logs),
                      "refused": sum(len(r["refused"]) for r in logs), "completed": sum(len(r["completed"]) for r in logs)}
    print(result["pass"], {k: v for k, v in result["passages"].items() if k != "each"})
    write(HERE / "summary.json", result)


if __name__ == "__main__":
    {f.__name__: f for f in (inputs, freeze, step, judge, verify, summarize)}[sys.argv[1]]()
