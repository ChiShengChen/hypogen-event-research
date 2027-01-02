"""Second proofreading test (PROTOCOL.md). Stages: inputs, freeze, step (until nothing is pending), read, verify, summarize."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import importlib.util, json, sys

HERE = Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(f"first_{name}", HERE.parent / "proofread" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# The first test's harness, pointed at this folder.
first, reread = load("run"), load("reread")
tp, DATA = first.tp, first.DATA
first.HERE = tp.HERE = HERE
first.WORK = tp.WORK = Path("/home/claude/bench/pa")
tp.SEED = 20270103
from research_app import deep_brief, proofread  # noqa: E402
from research_app.adapters import AdapterError  # noqa: E402

read, write, ARMS, FILES = tp.read, tp.write, first.ARMS, 9


def inputs():
    """Recorded evidence of two older tests. A second search is known for the first twelve events; the others get one brief."""
    rows = []
    packets = read(DATA / "collection_value" / "packets.json")
    for e in read(DATA / "collection_value" / "events.json"):
        found, seen = packets[e["id"]], {r["url"] for r in packets[e["id"]]["hypogen"]}
        later = [r for r in found["free"] if r["url"] not in seen]
        rows.append((e, len(later), [{"source": r["url"], "published_at": r["published_on"] + "T23:59:59+00:00", "quote": r["summary"]} for r in found["hypogen"] + later]))
    packets = read(DATA / "native_first" / "packets.json")
    rows += [(e, 0, [{k: r[k] for k in ("source", "published_at", "quote")} for r in packets[e["id"]]["evidence"]]) for e in read(DATA / "native_first" / "events.json")
             if e["id"] != "D06"]  # the subject of the example in ../deep_brief
    write(HERE / "inputs.json", [{**{k: e[k] for k in ("id", "source_title", "target", "as_of")}, "new": new, "evidence": evidence} for e, new, evidence in rows])
    print(len(rows), "events")


def snap():
    files = [HERE / n for n in ("run.py", "check.py", "PROTOCOL.md", "inputs.json")] + [DATA / t / "run.py" for t in ("proofread", "turning_point", "deep_brief_split")]
    return {str(p.relative_to(tp.REPO)): tp.sha(p) for p in files + [DATA / "proofread" / "reread.py"] + [tp.REPO / "research_app" / f"{n}.py" for n in first.PRODUCT]}


def frozen():
    if read(HERE / "freeze.json")["hashes"] != snap():
        raise RuntimeError("frozen inputs changed")


def freeze():
    if (HERE / "freeze.json").exists():
        raise RuntimeError("already frozen")
    for row in first.events():
        first.report(row)
    write(HERE / "freeze.json", {"frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "seed": tp.SEED, "hashes": snap()})


def made():
    """Both versions of every brief, as far as the answers go, and the calls still open."""
    saved, out, pending = first.answers(), {}, []
    for row in first.events():
        engine, (context, fresh), extra = first.Replay(saved), first.report(row), {}
        try:
            if row["new"]:
                draft = deep_brief.generate(first.report({**row, "evidence": row["evidence"][:-row["new"]], "new": 0})[0], engine)
                extra = {"draft": draft["brief"], "new_ids": fresh}
            brief = deep_brief.generate(context, engine, **extra)
            out[row["id"]] = {"current": brief, "checked": proofread.check(deep_brief.packet_for(context)[0], brief, engine)}
        except AdapterError:
            pass
        pending += [(row["id"], *call) for call in engine.pending]
    return out, pending


def step():
    frozen()
    tp.WORK.mkdir(parents=True, exist_ok=True)
    out, pending = made()
    for i, key, schema, text in pending:
        name = {"DeepBrief": "b", "Proofread": "c"}[schema.__name__] + tp.short(i, key)
        tp.emit(name, f"Write one JSON object that matches this schema.\n\nSCHEMA\n{json.dumps(schema.model_json_schema(), ensure_ascii=False)}\n\n===== TASK =====\n{text}",
                "calls", {"root": str(tp.REPO), "schema": schema.__name__})
        (tp.WORK / f"{name}.key").write_text(key)
    print(Counter(schema.__name__ for _, _, schema, _ in pending))
    if not pending:
        write(HERE / "briefs.json", {i: {arm: {k: v[arm].get(k) for k in ("brief", "estimates", "audit", "proofread")} | {"text": first.text_of(v[arm])} for arm in ARMS} for i, v in out.items()})
        print(sum(map(len, first.changes(out).values())), "changed passages")


def cases():
    first.made = made
    return reread.cases_of(first)


def read_():
    frozen()
    write(HERE / "private.json", reread.read(tp, cases(), FILES))


def verify():
    frozen()
    private = reread.verify(tp, cases(), read(HERE / "private.json"), tp.base.VERIFY, 4)
    write(HERE / "private.json", private)
    print(len(private["claims"]), "listed errors")


def summarize():
    frozen()
    first.made = made
    out, result = first.finished(), reread.count(tp, read(HERE / "private.json"))
    old, new = (set(result["material"][side]) for side in ("before", "after"))
    logs = [v["checked"]["proofread"] for v in out.values() if "proofread" in v["checked"]]
    result |= {"events": len(out), "newly_wrong": sorted(new - old),
               "rule": {"three_fewer": len(old) - len(new) >= 3, "a_quarter": len(new) <= len(old) / 4, "one_in_twenty": len(new - old) <= result["passages"] / 20},
               "pass": {"status": dict(Counter(r["status"] for r in logs)), "passages": sum(r["passages"] for r in logs), "corrections": sum(len(r["corrections"]) for r in logs),
                        "refused": [r["refused"] for log in logs for r in log["refused"]], "completed": sum(len(r["completed"]) for r in logs)},
               "arms": {arm: {"characters": round(sum(len(first.text_of(v[arm])) for v in out.values()) / len(out)), "estimates": sum(len(v[arm]["estimates"]) for v in out.values()),
                              "without_origin": sum(r["kind"] in ("figure", "derived", "untraced", "differs", "unmarked") for v in out.values() for r in v[arm]["audit"]["open"])} for arm in ARMS}}
    write(HERE / "summary.json", result)
    print(json.dumps({k: v for k, v in result.items() if k != "claims"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    {"inputs": inputs, "freeze": freeze, "step": step, "read": read_, "verify": verify, "summarize": summarize}[sys.argv[1]]()
