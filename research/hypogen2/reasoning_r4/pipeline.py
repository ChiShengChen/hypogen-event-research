"""Private replay with write-once decision files and independent outcome steps."""

from pathlib import Path

from research.hypogen2.reasoning_r2.sources import digest, put, read
from research.hypogen2.reasoning_r3 import sources
from research.hypogen2.reasoning_r3.pipeline import require_same
from research_app.dual_objective import decide, describe
from research_app.hypothesis_generation import build, context

from .cohort import LOCKS, N, roster

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "reasoning_r3" / "model.json"
TRAIN = "bbdaf2ce306f3b43637595e1445fd71e68b1ce6334a99bd50657a7f53e185007"
PRIVATE = (*LOCKS, "train.json", "slate.json", "inputs.json", "audit.json")


def prepare(root, verify=False):
    from .learn import learn

    save = (lambda p, v: require_same(v, p)) if verify else put
    save(root / "slate.json", roster(root))
    archive = sources.build_training(root)
    save(root / "train.json", archive)
    if digest((root / "train.json").read_bytes()) != TRAIN:
        raise ValueError("changed development inputs")
    model, stats = learn(archive)
    require_same(model, HERE / "model.json")
    require_same(stats, HERE / "training.json")
    return screen(root, verify)


def screen(root, verify=False):
    require_same(roster(root), root / "slate.json")
    inputs, audit = sources.screen(root)
    if len(audit) != N or not inputs:
        raise ValueError("incomplete screening")
    for name, value in (("audit.json", audit), ("inputs.json", inputs)):
        if verify:
            require_same(value, root / name)
        else:
            put(root / name, value)
    return len(inputs)


def forecasts(h, q, old, model):
    record = describe(h, 2026, q)
    ctx = context(h, 2026, q, record)
    return {
        "base": ctx["base"],
        "menus": {
            "r3": decide(old, record),
            "simple": build(model, ctx, simple=True),
            "pilot": build(model, ctx, pilot=True),
            "r4": build(model, ctx),
        },
    }


def lock(root, q):
    if q not in (2, 3):
        raise ValueError("invalid quarter")
    names = [*PRIVATE, f"q{q}.json"]
    if q == 3:
        names.extend(["q2_lock.json", "targets2.json"])
    return {
        "q": q,
        "public": {
            name: digest((HERE / name).read_bytes())
            for name in ("PROTOCOL.md", "model.json", "training.json")
        },
        "reference": digest(OLD.read_bytes()),
        "files": {f: digest((root / f).read_bytes()) for f in names},
    }


def validate(root, q):
    require_same(lock(root, q), root / f"q{q}_lock.json")
    if q == 3:
        validate(root, 2)


def seal(root, q, verify=False):
    if q not in (2, 3):
        raise ValueError("invalid quarter")
    require_same(roster(root), root / "slate.json")
    if digest((root / "train.json").read_bytes()) != TRAIN:
        raise ValueError("unexpected training input")
    if not verify and (root / f"targets{q}.json").exists():
        raise ValueError("outcomes already opened")
    rows = read(root / "inputs.json")
    audit = read(root / "audit.json")
    if (
        [r["cik"] for r in audit] != [r["cik"] for r in roster(root)]
        or not rows
        or set(rows) != {r["cik"] for r in audit if r["status"] == "eligible"}
    ):
        raise ValueError("changed roster")
    if q == 3:
        validate(root, 2)
        rows = sources.append(rows, read(root / "targets2.json"), 2)
    old, model = read(OLD), read(HERE / "model.json")
    predictions = {}
    for cik, periods in rows.items():
        if f"2026Q{q}" in periods:
            raise ValueError("test label in history")
        h = sources.history(periods, 2026, q)
        predictions[cik] = forecasts(h, q, old, model) if h else None
    path = root / f"q{q}.json"
    if verify:
        require_same(predictions, path)
        validate(root, q)
    else:
        put(path, predictions)
        put(root / f"q{q}_lock.json", lock(root, q))
    return digest((root / f"q{q}_lock.json").read_bytes())


def reveal(root, q, verify=False):
    validate(root, q)
    targets = sources.next_round(root, read(root / "audit.json"), q)
    if set(targets) != set(read(root / "inputs.json")):
        raise ValueError("outcome cohort mismatch")
    for t in targets.values():
        if t and not sources.truth({f"2026Q{q}": t}, 2026, q):
            raise ValueError("outcome outside window")
    path = root / f"targets{q}.json"
    if verify:
        require_same(targets, path)
    else:
        put(path, targets)
    return sum(v is not None for v in targets.values())


def run(root, stage):
    if stage == "prepare":
        return prepare(root)
    if stage in ("seal2", "seal3", "open2", "open3"):
        return (seal if stage.startswith("seal") else reveal)(root, int(stage[-1]))
    if stage not in ("score", "verify", "verify-raw"):
        raise ValueError("invalid stage")
    if stage == "verify-raw":
        prepare(root, True)
    for q in (2, 3):
        seal(root, q, True)
        if stage == "verify-raw":
            reveal(root, q, True)
    from .score import score

    summary, details = score(root)
    if stage == "score":
        put(root / "details.json", details)
        put(root / "summary.json", summary)
    else:
        require_same(details, root / "details.json")
        require_same(summary, root / "summary.json")
        require_same(summary, HERE / "summary.json")
    return digest((root / "summary.json").read_bytes())
