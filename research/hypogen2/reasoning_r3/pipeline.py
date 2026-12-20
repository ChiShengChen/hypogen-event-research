"""Separate historical fitting, pre-outcome decisions and subsequent adjudication."""

import json
from pathlib import Path

from research.hypogen2.reasoning_r2.sources import put
from research_app.dual_objective import decide, describe

from . import cohort, sources
from .sources import append, digest, history, read, truth

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
BASE_FILES = (
    "previous.json",
    "tickers.json",
    "slate.json",
    "train.json",
    "training.json",
    "model.json",
    "inputs.json",
    "audit.json",
)
PREVIOUS_SHA = "da0843208163c0430247796a11e82a89dfff02bc49614890bcf9615d1361b7da"


def require_same(value, ref):
    if value != read(ref):
        raise ValueError(f"mismatch in {ref.name}")


def prepare(root, verify=False):
    from .learn import learn

    if digest((root / "previous.json").read_bytes()) != PREVIOUS_SHA:
        raise ValueError("wrong R2 archive")
    slate = cohort.rebuild(root, REPO)
    if len(slate) != 600:
        raise ValueError("incomplete slate")
    save = (lambda p, v: require_same(v, p)) if verify else put
    # Preserve the original metadata export byte-for-byte in a fresh replay.
    if verify:
        require_same(slate, root / "slate.json")
    else:
        with (root / "slate.json").open("x", encoding="utf-8") as stream:
            json.dump(slate, stream)
    train = sources.build_training(root)
    save(root / "train.json", train)
    model, stats = learn(train)
    for name, obj in (("model.json", model), ("training.json", stats)):
        require_same(obj, HERE / name)
        save(root / name, obj)
    return screen(root, verify)


def screen(root, verify=False):
    inputs, audit = sources.screen(root)
    if not inputs or len(audit) != 600:
        raise ValueError("incomplete screening")
    for name, v in (("inputs.json", inputs), ("audit.json", audit)):
        if verify:
            require_same(v, root / name)
        else:
            put(root / name, v)
    return len(inputs)


def forecasts(model, inputs, q):
    out = {}
    for cik, periods in inputs.items():
        if f"2026Q{q}" in periods:
            raise ValueError("target in inputs")
        h = history(periods, 2026, q)
        if h is None:
            out[cik] = None
            continue
        r = describe(h, 2026, q)
        out[cik] = {"base": r["base"], "r2": r["r2"], "decision": decide(model, r)}
    return out


def lock(root, q):
    if q not in (2, 3):
        raise ValueError("invalid quarter")
    names = [*BASE_FILES, f"q{q}.json"]
    if q == 3:
        names += ["q2_lock.json", "targets2.json"]
    return {
        "quarter": q,
        "protocol": digest((HERE / "PROTOCOL.md").read_bytes()),
        "files": {f: digest((root / f).read_bytes()) for f in names},
    }


def validate(root, q):
    require_same(lock(root, q), root / f"q{q}_lock.json")
    if q == 3:
        validate(root, 2)


def seal(root, q, verify=False):
    inputs = read(root / "inputs.json")
    previous = read(root / "previous.json")
    roster = {r["cik"] for r in read(root / "audit.json") if r["status"] == "eligible"}
    if not roster or roster != set(inputs) or roster & {r["cik"] for r in previous}:
        raise ValueError("cohort mismatch")
    if q not in (2, 3):
        raise ValueError("invalid quarter")
    if q == 3:
        validate(root, 2)
        inputs = append(inputs, read(root / "targets2.json"), 2)
    model = read(root / "model.json")
    require_same(model, HERE / "model.json")
    require_same(read(root / "training.json"), HERE / "training.json")
    if not verify and (root / f"targets{q}.json").exists():
        raise ValueError("outcome already opened")
    predictions = forecasts(model, inputs, q)
    if verify:
        require_same(predictions, root / f"q{q}.json")
        validate(root, q)
    else:
        put(root / f"q{q}.json", predictions)
        put(root / f"q{q}_lock.json", lock(root, q))
    return digest((root / f"q{q}_lock.json").read_bytes())


def reveal(root, q, verify=False):
    validate(root, q)
    targets = sources.next_round(root, read(root / "audit.json"), q)
    if set(targets) != set(read(root / "inputs.json")):
        raise ValueError("outcome cohort mismatch")
    for t in targets.values():
        if t and not truth({f"2026Q{q}": t}, 2026, q):
            raise ValueError("outcome outside window")
    path = root / f"targets{q}.json"
    if verify:
        require_same(targets, path)
    else:
        put(path, targets)
    return len(targets)


def run(root, action):
    if action == "prepare":
        return prepare(root)
    if action in ("seal2", "seal3", "open2", "open3"):
        return (seal if action.startswith("seal") else reveal)(root, int(action[-1]))
    if action not in ("score", "verify", "verify-raw"):
        raise ValueError("unknown action")
    if action == "verify-raw":
        prepare(root, True)
    for q in (2, 3):
        seal(root, q, True)
        if action == "verify-raw":
            reveal(root, q, True)
    from .score import score

    summary, details = score(root)
    if action == "score":
        put(root / "details.json", details)
        put(root / "summary.json", summary)
    else:
        require_same(details, root / "details.json")
        require_same(summary, root / "summary.json")
        require_same(summary, HERE / "summary.json")
    return digest((root / "summary.json").read_bytes())
