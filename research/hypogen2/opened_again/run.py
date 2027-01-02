"""Second opened-sources test (PROTOCOL.md). Stages: freeze, collect, step (repeat until nothing is pending), judge, verify, summarize."""
from pathlib import Path
import importlib.util, sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("opened_run", HERE.parent / "opened" / "run.py")
first = importlib.util.module_from_spec(spec)
spec.loader.exec_module(first)
tp, read, write, native_check = first.tp, first.read, first.write, first.native_check
WORK = Path("/home/claude/bench/oa")
# "current" is main at 8ea5995, checked out next to the work files: git worktree add --detach WORK/main 8ea5995
ARMS = {"current": WORK / "main", "opened": first.REPO}
for module in (first, tp):
    module.HERE, module.WORK, module.ARMS = HERE, WORK, ARMS
tp.SEED = 20270103
all_events, all_arms, old_snap, old_emit = tp.events, first.arms, first.snap, first.emit


def dropped():
    """Events whose searches hung twice, written down by hand with the task that hung."""
    path = HERE / "dropped.json"
    return read(path) if path.exists() else {}


def events(): return [e for e in all_events() if e["id"] not in dropped()]
def arms(): return {arm: {i: row for i, row in rows.items() if i not in dropped()} for arm, rows in all_arms().items()}
def snap(): return old_snap() | {"opened/run.py": tp.sha(HERE.parent / "opened" / "run.py")}


def emit(name, text, kind, spec, web=False):
    if kind != "pages":  # Not repeated here.
        old_emit(name, text, kind, spec, web=web)


tp.events = events
for module in (first, tp):
    module.arms, module.snap, module.emit = arms, snap, emit


def judge():
    first.judge()
    write(HERE / "private.json", read(HERE / "private.json") | {"pages": [], "documents": {}})


def summarize():
    first.summarize()
    out, made = read(HERE / "summary.json"), read(HERE / "briefs.json")
    for arm, row in out["arms"].items():
        counts = [sum(len(native_check.figures(d["quote"])) for d in part) for i in made for part in first.brought(made[i][arm])]
        row |= {"figures": sum(counts), "questions_with_a_figure": sum(map(bool, counts))}
        del row["pages_opened"], row["pages_with_a_wrong_figure"]
        print(arm, row)
    del out["documents"]
    old, new, wins = out["arms"]["current"], out["arms"]["opened"], out["preference"]["total"]
    out["rule"] = {"1 empty answers at most half": 2 * new["of_those_empty"] <= old["of_those_empty"], "2 delivered at most 5 points lower": new["delivered"] >= old["delivered"] - 0.05,
                   "3 a figure for at most five questions fewer": new["questions_with_a_figure"] >= old["questions_with_a_figure"] - 5,
                   "4 at most two more events lost than won": wins.get("current", 0) - wins.get("opened", 0) <= 2,
                   "5 at most five more passages with a material error": new["passages_with_material_error"] <= old["passages_with_material_error"] + 5}
    print(out["rule"])
    write(HERE / "summary.json", out)


if __name__ == "__main__":
    {f.__name__: f for f in (first.freeze, first.collect, first.step, judge, first.verify, summarize)}[sys.argv[1]]()
