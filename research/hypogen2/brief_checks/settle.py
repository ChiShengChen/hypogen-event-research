"""The checks of the fourteen briefs, looked up for real when they are due. Fixed before the first number was out.

    python3 settle.py ask 2027-01-12     writes one task for each brief that has something due
    python3 settle.py settle 2027-01-12  takes the agents' answers, lets the product compare, writes settled.json

Prompt and comparison are the product's. The agents do not see the thresholds. ``settled.json`` is worked out from
``noted.json`` and the saved answers of every day, so it can be checked from the repository alone.
"""
from tempfile import TemporaryDirectory
import json, sys

import run as test
from run import HERE, WORK, product, read, write

KEPT = HERE / "responses"


def after(day, states, replies):
    """``(states, prompts)`` once the product has looked up what is due on ``day``."""
    product.today = lambda: day
    engine = test.Saved(replies)
    with TemporaryDirectory() as folder:
        memory = test.Memory(folder)
        for i, state in states.items():
            memory.put(i, state)
            engine.key = i
            product.look(memory.store, i, engine)
        return product.read(memory.store), engine.asked


def saved(day):
    """``{brief: answer}`` and ``{"brief seen": addresses}`` that the repository has for one day."""
    out = {}
    for path in KEPT.glob(f"due_{day}_*.json"):
        brief, *seen = path.name.removesuffix(".json").split("_", 2)[2].split(".")
        out[" ".join([brief, *seen])] = read(path)
    return out


def until(day):
    """The states before the lookups of ``day``, from the answers of all earlier days."""
    states = read(HERE / "noted.json")
    for earlier in sorted({path.name.split("_")[1] for path in KEPT.glob("due_*.json")}):
        if earlier < day:
            states, _ = after(earlier, states, saved(earlier))
    return states


def ask(day):
    _, prompts = after(day, until(day), {})
    for i, prompt in prompts.items():
        name = f"due_{day}_{i}"
        test.emit(name, prompt, web=True)
        task = WORK / f"{name}.task"
        task.write_text(task.read_text(encoding="utf-8").replace(str(HERE / "run.py"), str(HERE / "settle.py")), encoding="utf-8")


def settle(day):
    before = until(day)
    _, prompts = after(day, before, {})
    for i in prompts:
        for name, fresh in ((f"due_{day}_{i}", f"due_{day}_{i}.response"), (f"due_{day}_{i}.seen", f"due_{day}_{i}.seen")):
            if not (KEPT / f"{name}.json").exists():
                write(KEPT / f"{name}.json", read(WORK / f"{fresh}.json"))
    states, _ = after(day, before, saved(day))
    write(HERE / "settled.json", states)
    for i, state in states.items():
        for k, (old, new) in enumerate(zip(before[i]["checks"], state["checks"]), 1):
            if new != old:
                print(json.dumps({"id": f"{i}-{k}", **{key: new.get(key) for key in ("what", "unit", "value", "status", "doubts", "said", "url", "published_on", "not_seen_on")},
                                  "next_try": new["next_try"] if new["status"] == "waiting" else None, "thresholds": [{key: b[key] for key in ("op", "value", "effect", "then")} for b in new["branches"]]}, ensure_ascii=False, indent=1))
    print({i: product.tally(state) for i, state in states.items()})


def check(name):
    """The format of one answer, for the agent that wrote it."""
    try:
        _, day, i = name.split("_")
        due = [n for n, c in enumerate(until(day)[i]["checks"], 1) if c["status"] == "waiting" and c["next_try"] <= day]
        rows = product.Findings.model_validate(read(WORK / f"{name}.response.json")).findings
        assert sorted(row.number for row in rows) == due, f"one finding for each number: {due}"
        assert isinstance(read(WORK / f"{name}.seen.json"), list), "the list of addresses is missing"
        print("OK")
    except Exception as exc:
        print("PROBLEM", str(exc)[:1500])


if __name__ == "__main__":
    {"ask": ask, "settle": settle, "check": check}[sys.argv[1]](sys.argv[2])
