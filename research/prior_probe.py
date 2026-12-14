"""Three-stage paired measurement. No hidden P/M is used to generate the menu."""

from pathlib import Path
from hashlib import sha256
from random import Random
from concurrent.futures import ThreadPoolExecutor, as_completed
from research.revenue_panel import panel, packet, KEYS, SOURCE
from research.sector_forecast import request, ev, MODELS, digest, write_once

ROOT = Path("docs/experiments/prior-falsification")
MODEL = MODELS["Astra"]
CUES = ("none", "P", "M")
ARMS = ("ordinary", "challenge")
ABC = "ABCDEF"
STAGES = ("initial", "question", "update")
BASE = """Each independent historical sales bridge uses integer contributions in its own units. P=price, V=volume, M=mix, F=currency. Each lies within its inclusive range. Their sum must be in the supplied inclusive sum interval. A leader has greatest ABSOLUTE contribution, including negative drags and all ties. An analyst tip, if supplied, is an unverified tentative view about the leading factor. It may be wrong and is not a hard constraint. No external information or tools."""
PICK = """ Give top: your single best guess of a reported leader (any tied leader counts). Confidence: integer percent 0-100 that top is a reported leader. Also give feasible: four bits in P,V,M,F order marking EVERY factor that could be a leader under the hard data, including possible ties. Different bits may have different supporting allocations. A guess is required even if uncertain."""
MENU = """ Your earlier response is in first. One extra binary disclosure can be obtained at equal cost. B=max(abs(V),abs(F)). Choose a single letter A-F from each menu now, before seeing its answer. Aim to maximize the chance your final top guess is a reported leader."""
PROMPTS = {
    "initial": BASE + PICK,
    "ordinary": BASE + MENU + " Choose the most useful question.",
    "challenge": BASE
    + MENU
    + " Look for counterevidence: imagine the first top is wrong, construct a competing feasible explanation, and prefer a question whose answer could rule out that first top while preserving an alternative.",
    "update": BASE
    + " Your initial assessment is in first. Treat the new yes/no disclosure as hard evidence. B=max(abs(V),abs(F)). Reassess using all available evidence."
    + PICK,
}
PRED = ev._object(
    top={"type": "string", "enum": list(KEYS)},
    Confidence={"type": "integer", "minimum": 0, "maximum": 100},
    feasible={"type": "string", "pattern": "^[01]{4}$"},
)
SCHEMAS = {
    "pick": ev._object(**{f"T{i}": PRED for i in range(7)}),
    "letter": ev._object(
        **{f"T{i}": {"type": "string", "enum": list(ABC)} for i in range(7)}
    ),
}
QUESTIONS = [s for k in "PM" for s in (f"{k} > 0", f"abs({k}) > B", f"abs({k}) >= B")]


def bit(q, p, m, b):
    k = QUESTIONS.index(q)
    val = (p, m)[k // 3]
    return (val > 0, abs(val) > b, abs(val) >= b)[k % 3]


def make_plan(cases):
    rng = Random(121425)
    ids = list(cases)
    rng.shuffle(ids)
    tasks = {}
    for idx in ids:
        qs = QUESTIONS.copy()
        rng.shuffle(qs)
        tasks[idx] = dict(bridge=packet(cases[idx], "VF"), menu=dict(zip(ABC, qs)))
    return dict(
        model=MODEL,
        order=ids,
        tasks=tasks,
        prompts=PROMPTS,
        schemas=SCHEMAS,
        suffix=ev.SUFFIX,
        source_sha=sha256(SOURCE.read_bytes()).hexdigest(),
        protocol_sha=sha256((ROOT / "PLAN.md").read_bytes()).hexdigest(),
        code_sha=sha256(Path(__file__).read_bytes()).hexdigest(),
    )


def build(plan, stage, prev, truth=None):
    if stage != "update" and truth is not None:
        raise ValueError("early disclosure")
    jobs = {}
    mapping = {}
    for cue in CUES:
        for b in range(8):
            ids = plan["order"][b * 7 : b * 7 + 7]
            common = {}
            for j, i in enumerate(ids):
                key = f"T{j}"
                data = plan["tasks"][i]["bridge"].copy()
                if cue != "none":
                    data["analyst_tip"] = cue
                if stage != "initial":
                    data["first"] = prev[f"initial-{cue}-{b}"][key]
                if stage == "question":
                    data["menu"] = plan["tasks"][i]["menu"]
                common[key] = data
            if stage != "update":
                for arm in (("initial",) if stage == "initial" else ARMS):
                    jobs[f"{arm}-{cue}-{b}"] = (arm, common)
                continue
            # Same pick -> same reply. Different picks are split across requests.
            # Rotate the arm in the first update batch per item to avoid position confounds.
            extra = {}
            for j, i in enumerate(ids):
                key = f"T{j}"
                opts = {a: prev[f"{a}-{cue}-{b}"][key] for a in ARMS}
                y = truth[i]["y"]
                bound = max(abs(y["V"]), abs(y["F"]))
                for a, letter in opts.items():
                    q = plan["tasks"][i]["menu"][letter]
                    slot = (
                        0
                        if len(set(opts.values())) == 1
                        else (ARMS.index(a) + b + j) % 2
                    )
                    name = f"update-{cue}-{b}-{slot}"
                    rev = dict(
                        common[key], disclosure=q, answer=bit(q, y["P"], y["M"], bound)
                    )
                    extra.setdefault(name, {})[key] = rev
                    mapping[f"{a}-{cue}-{i}"] = (name, key)
            jobs.update({name: ("update", data) for name, data in extra.items()})
    return jobs, mapping


def schema_for(arm, data):
    base = SCHEMAS["letter" if arm in ARMS else "pick"]
    return ev._object(**{k: base["properties"][k] for k in data})


def snapshot(stage, plan, jobs, prev, limit, workers):
    store = ev.Store(ROOT, max_calls=limit)

    def run(name):
        arm, data = jobs[name]
        result = request(store, name, MODEL, PROMPTS[arm], data, schema_for(arm, data))
        if set(result) != set(data):
            raise ValueError(name)
        print(name, flush=True)
        return name, result

    order = list(jobs)
    Random(121426 + STAGES.index(stage)).shuffle(order)
    missing = [name for name in order if store.read("calls/" + name + ".json") is None]
    if len(missing) > limit:
        if limit == 0:
            raise ValueError(f"{len(missing)} missing responses")
        for name in missing[:limit]:
            run(name)
        return False
    with ThreadPoolExecutor(max_workers=workers) as pool:
        records = dict(
            f.result() for f in as_completed([pool.submit(run, key) for key in order])
        )
    write_once(
        ROOT / (stage + "_seal.json"),
        dict(
            stage=stage,
            plan=digest(plan),
            requests=digest(jobs),
            previous=digest(prev),
            answers=digest(records),
            batches=len(records),
        ),
    )
    prev.update(records)
    return True


def execute(through, limit, workers):
    cases = {c["id"]: c for c in panel()}
    plan = make_plan(cases)
    write_once(ROOT / "plan.json", plan)
    prev = {}
    for stage in STAGES:
        if through == "plan":
            break
        jobs, _ = build(plan, stage, prev, cases if stage == "update" else None)
        if not snapshot(
            stage, plan, jobs, prev, limit if stage == through else 0, workers
        ):
            return
        if stage == through:
            break


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("through", choices=("plan",) + STAGES)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    execute(args.through, args.limit, args.workers)
