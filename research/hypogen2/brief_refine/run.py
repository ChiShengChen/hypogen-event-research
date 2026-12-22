"""Gap-search test (PROTOCOL.md). Stages: freeze, step (repeat until nothing is pending), judge [extra], verify, summarize."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import hashlib, importlib.util, json, random, re, shutil, sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("split_run", HERE.parent / "deep_brief_split" / "run.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
from research_app import brief_refine, deep_brief, discovery  # noqa: E402
from research_app.adapters import AdapterError, Codex  # noqa: E402
from research_app.research import build_context  # noqa: E402

SPLIT, SEED = HERE.parent / "deep_brief_split", 20261226
base.HERE, base.WORK, base.SEED = HERE, Path("/home/claude/bench/br"), SEED
WORK, read, write, dumps, emit, response, sign, text_of = base.WORK, base.read, base.write, base.dumps, base.emit, base.response, base.sign, base.text_of
ARMS, PAIRS, EXTRA = ("draft", "reread", "refine"), (("refine", "draft"), ("refine", "reread")), ("reread", "draft")
JUDGE = base.JUDGE.replace("一則公司公告、共用的證據，以及兩份深度假說 A、B。", "一則公司公告，以及兩份深度假說 A、B，各自附上它拿到的證據。")
assert JUDGE != base.JUDGE


def short(*parts): return hashlib.sha256(":".join(map(str, (SEED, *parts))).encode()).hexdigest()[:10]
def events(): return read(SPLIT / "events.json")


def snap():
    files = [HERE / n for n in ("run.py", "check.py", "PROTOCOL.md")] + [SPLIT / n for n in ("run.py", "check.py", "events.json", "briefs.json")]
    files += [base.ROOT / "research_app" / n for n in ("brief_refine.py", "deep_brief.py", "discovery.py", "auto_questions.py", "research.py")]
    return {str(p.relative_to(base.ROOT)): base.sha(p) for p in files}


def frozen():
    if read(HERE / "freeze.json")["hashes"] != snap():
        raise RuntimeError("frozen inputs changed")


def freeze():
    if (HERE / "freeze.json").exists():
        raise RuntimeError("already frozen")
    write(HERE / "freeze.json", {"frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "seed": SEED, "hashes": snap()})


def start(e):
    """The event with the evidence its draft was written from."""
    event = base.event_for(e).model_copy(update={"search_mode": "historical_replay"})
    raw = read(SPLIT / "responses" / f"s{hashlib.sha256(f'20261225:{e['id']}:collect'.encode()).hexdigest()[:10]}.json")
    docs, _ = discovery.collect(event, base.Saved(raw), linkages=False)
    return event.model_copy(update={"documents": [*event.documents, *docs]})


class Replay(Codex):
    """Answers from saved files. A missing answer is noted and reported as an engine error, which the product survives."""

    def __init__(self, saved):
        super().__init__()
        self.saved, self.pending, self.calls = saved, {}, Counter()

    def _ask(self, schema, instruction, data, search=False):
        text = self._prompt(instruction, data, search=search)
        key = short(schema.__name__, text)
        self.calls[schema.__name__] += 1
        if key not in self.saved:
            self.pending[key] = {"schema": schema.__name__, "text": text, "json": schema.model_json_schema()}
            raise AdapterError("pending")
        return self.saved[key]

    def _generate(self, schema, instruction, data):
        return schema.model_validate(self._ask(schema, instruction, data))

    def search(self, schema, instruction, data):
        row = self._ask(schema, instruction, data, search=True)
        return schema.model_validate({k: v for k, v in row.items() if k != "seen_urls"}), [{"results": [{"url": u} for u in row["seen_urls"]]}]


class Draft(Codex):
    def __init__(self, brief):
        super().__init__()
        self.brief = brief

    def _generate(self, schema, instruction, data): return schema.model_validate(self.brief)


def answers():
    out = {}
    for p in WORK.glob("*.keys.json"):
        name, done = p.name.removesuffix(".keys.json"), WORK / p.name.replace(".keys.json", ".response.json")
        if done.exists():
            value, keys = response(name), read(p)
            write(HERE / "responses" / f"{name}.keys.json", keys)
            out.update({key: value[label] if label != "*" else value for label, key in keys.items()})
    return out


def runs(saved):
    briefs, out = read(SPLIT / "briefs.json"), {}
    for e in events():
        event = start(e)
        draft = deep_brief.generate(build_context(event), Draft(briefs[e["id"]]["old"]["brief"]))
        one, two = Replay(saved), Replay(saved)
        try:
            reread = deep_brief.generate(build_context(event), one, draft=draft["brief"])
        except AdapterError:
            reread = None
        refined = brief_refine.refine(event, draft, two, live_now=False)
        out[e["id"]] = {"draft": (draft, None), "reread": (reread, one), "refine": (refined, two)}
    return out


def step():
    frozen()
    WORK.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HERE / "check.py", WORK / "check.py")
    waiting = 0
    for i, arms in runs(answers()).items():
        for arm in ("reread", "refine"):
            pending = arms[arm][1].pending
            if not pending:
                continue
            waiting += len(pending)
            kind = {"DeepBrief": "brief", "GapPlan": "plan", "SearchPass": "searches"}[next(iter(pending.values()))["schema"]]
            name = {"brief": "b", "plan": "p", "searches": "s"}[kind] + short(i, arm, *sorted(pending))
            schema = json.dumps(next(iter(pending.values()))["json"], ensure_ascii=False)
            if kind == "searches":
                labels = {f"T{n}": k for n, k in enumerate(pending, 1)}
                text = (f"This file holds {len(labels)} independent search task(s): {', '.join(labels)}. Each has its own budget. Write one JSON object whose keys are "
                        "the task names. Every value must match the schema, plus one extra key \"seen_urls\": every URL returned by a search or opened for that task."
                        f"\n\nSCHEMA\n{schema}" + "".join(f"\n\n===== {n} =====\n{pending[k]['text']}" for n, k in labels.items()))
            else:
                (key, call), labels = next(iter(pending.items())), None
                labels, text = {"*": key}, f"{call['text']}\n\nResponse schema:\n{schema}"
            emit(name, text, kind, list(labels) if kind == "searches" else (), web=kind == "searches")
            write(WORK / f"{name}.keys.json", labels)
    print("pending calls", waiting)


def sets():
    out = {}
    for i, arms in runs(answers()).items():
        out[i] = {}
        for arm, (made, engine) in arms.items():
            out[i][arm] = {"text": text_of(clean(made)), "brief": made["brief"], "audit": made["audit"], "refinement": made.get("refinement"),
                           "calls": dict(engine.calls) if engine else {}, "sources": made["sources"]}
    return out


def clean(made):
    """Without the lines that name the arm: the gap-search note above the text."""
    return {"markdown": deep_brief.markdown(made["brief"], made["audit"])}


def packets():
    """Every arm's evidence, as its writer saw it."""
    saved, out = answers(), {}
    for e in events():
        event = start(e)
        first = [{"id": r["id"], "source": r["source"], "published_at": r["published_at"], "quote": r["quote"]} for r in deep_brief.numbered(build_context(event))["evidence"]]
        engine = Replay(saved)
        plan = engine._generate(brief_refine.GapPlan, brief_refine.PLAN_PROMPT, deep_brief.packet_for(build_context(event))[1] | {"draft": read(SPLIT / "briefs.json")[e["id"]]["old"]["brief"]})
        docs, _ = brief_refine.look_up(event, plan, engine, live_now=False) if plan.questions else ([], [])
        more = event.model_copy(update={"documents": [*event.documents, *docs]})
        full = [{"id": r["id"], "source": r["source"], "published_at": r["published_at"], "quote": r["quote"]} for r in deep_brief.numbered(build_context(more))["evidence"]]
        assert full[:len(first)] == first
        out[e["id"]] = {"draft": first, "reread": first, "refine": full}
    return out


def judge(pairs=PAIRS):
    frozen()
    made, packs, head = sets(), packets(), {e["id"]: f"公告：{e['source_title']}（{e['target']}，{e['as_of']}）" for e in events()}
    write(HERE / "briefs.json", {i: {a: {k: v for k, v in row.items() if k != "text"} for a, row in arms.items()} for i, arms in made.items()})
    write(HERE / "evidence.json", packs)
    private = read(HERE / "private.json") if (HERE / "private.json").exists() else {"first": {}, "judge": {}}
    ids = list(made)
    for left, right in pairs:
        pair, rng = f"{left}_{right}", random.Random(f"{SEED}{left}{right}")
        first = private["first"][pair] = {i: rng.randrange(2) for i in ids}
        private["judge"][pair] = {"0": [], "1": []}
        for rep in range(2):
            for part in range(4):
                text, group = JUDGE, ids[part::4]
                for i in group:
                    a, b = (left, right) if first[i] ^ rep else (right, left)
                    text += f"\n\n######## 事件 {i}\n{head[i]}" + "".join(
                        f"\n\n=== {side} 的證據 ===\n{dumps(packs[i][arm])}\n\n=== {side} ===\n{made[i][arm]['text']}" for side, arm in (("A", a), ("B", b)))
                name = "j" + short("judge", pair, rep, part)
                private["judge"][pair][str(rep)].append(name)
                emit(name, text, "votes", group)
    if "audit" not in private:
        private |= {"audit": {"0": [], "1": []}, "brief": {}}
        rows = [(i, a) for i in ids for a in ARMS if a != "refine" or made[i][a]["brief"] != made[i]["draft"]["brief"]]
        random.Random(SEED).shuffle(rows)
        for i, a in rows:
            private["brief"]["k" + short("audit", i, a)[:6]] = {"event": i, "arm": a}
        names = list(private["brief"])
        for who in range(2):
            for part in range(6):
                group = names[part::6][::-1 if who else 1]
                name = "a" + short("audit", who, part)
                private["audit"][str(who)].append(name)
                emit(name, base.AUDIT + "".join(material(n, private, made, packs, head) for n in group), "audit", group)
    write(HERE / "private.json", private)


def material(name, private, made, packs, head):
    i, a = private["brief"][name]["event"], private["brief"][name]["arm"]
    return f"\n\n######## {name}\n{head[i]}\n\n=== evidence ===\n{dumps(packs[i][a])}\n\n=== brief ===\n{made[i][a]['text']}"


def verify():
    frozen()
    private, made, packs = read(HERE / "private.json"), sets(), read(HERE / "evidence.json")
    head = {e["id"]: f"公告：{e['source_title']}（{e['target']}，{e['as_of']}）" for e in events()}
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
        name = "v" + short("verify", part)
        private["verify"].append(name)
        emit(name, base.VERIFY + "".join(material(n, private, made, packs, head) for n in group) + "\n\n######## claims\n" + dumps(rows), "verify", [r["id"] for r in rows])
    write(HERE / "private.json", private)
    print(len(private["claims"]), "listed errors")


def summarize():
    frozen()
    private, made = read(HERE / "private.json"), read(HERE / "briefs.json")
    out = {"pairs": {}, "arms": {}}
    for pair, first in private["first"].items():
        left, right = pair.split("_")
        votes = [{r["id"]: ("tie" if r["winner"] == "tie" else left if (r["winner"] == "A") == bool(first[r["id"]] ^ rep) else right, r["reason"])
                  for f in private["judge"][pair][str(rep)] for r in response(f)} for rep in range(2)]
        rows = {i: {"outcome": votes[0][i][0] if votes[0][i][0] == votes[1][i][0] != "tie" else "undecided", "votes": [v[i] for v in votes]} for i in first}
        total = Counter(r["outcome"] for r in rows.values())
        out["pairs"][pair] = {"total": dict(total), "sign_p": sign(total[left], total[right]), "events": rows}
        print(pair, dict(total), "p", out["pairs"][pair]["sign_p"])
    verdicts = {r["id"]: r for f in private.get("verify", []) for r in response(f)}
    out["claims"] = {c: {**x, **private["brief"][x["brief"]], "verdict": verdicts[c]["verdict"], "reason": verdicts[c]["reason"]} for c, x in private.get("claims", {}).items()}
    for arm in ARMS:
        texts = ["\n".join(t for _, t in deep_brief._pieces(m[arm]["brief"])) for m in made.values()]
        asked = [q for m in made.values() for q in ((m[arm]["refinement"] or {}).get("questions") or [])]
        out["arms"][arm] = {"listed_by_verdict": dict(Counter(c["verdict"] for c in out["claims"].values() if c["arm"] == arm)),
                            "characters": [min(map(len, texts)), round(sum(map(len, texts)) / len(texts)), max(map(len, texts))],
                            "open_figures": sum(len(m[arm]["audit"]["open"]) for m in made.values()),
                            "questions": dict(Counter(q["status"] for q in asked)), "found": sum(len(q["sources"]) for q in asked),
                            "reread_filings": sum(s["reread"] for q in asked for s in q["sources"]), "calls": sum(sum(m[arm]["calls"].values()) for m in made.values())}
        print(arm, out["arms"][arm])
    write(HERE / "summary.json", out)


if __name__ == "__main__":
    {"freeze": freeze, "step": step, "judge": judge, "extra": lambda: judge((EXTRA,)), "verify": verify, "summarize": summarize}[sys.argv[1]]()
