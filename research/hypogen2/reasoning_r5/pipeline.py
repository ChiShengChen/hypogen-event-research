"""Seal decisions, anonymous answers and judgments before revealing test labels."""

from pathlib import Path

from research.hypogen2.reasoning_r2.sources import digest, put, read
from research.hypogen2.reasoning_r3 import sources
from research.hypogen2.reasoning_r3.pipeline import require_same
from research_app.research_selection import select

from . import blind, cohort, evidence

HERE = Path(__file__).resolve().parent
GENERATOR = HERE.parent / "reasoning_r4" / "model.json"
PUBLIC = ["model.json", "training.json", "PROTOCOL.md"]


def prepare(root, verify=False):
    from .learn import learn

    slate = cohort.roster(root)
    raw = evidence.training(root)
    if verify:
        require_same(slate, root / "slate.json")
        require_same(raw, root / "historical.json")
    else:
        put(root / "slate.json", slate)
        put(root / "historical.json", raw)
    m, t = learn(raw)
    require_same(m, HERE / "model.json")
    require_same(t, HERE / "training.json")
    return screen(root, verify)


def screen(root, verify=False):
    require_same(cohort.roster(root), root / "slate.json")
    inputs, audit = sources.screen(root)
    if len(audit) != cohort.N or not inputs:
        raise ValueError("screen incomplete")
    for name, data in (("inputs.json", inputs), ("audit.json", audit)):
        if verify:
            require_same(data, root / name)
        else:
            put(root / name, data)
    return len(inputs)


def lock(root, q):
    if q not in (2, 3):
        raise ValueError("invalid quarter")
    files = [
        *cohort.LOCKS,
        "slate.json",
        "historical.json",
        "inputs.json",
        "audit.json",
        f"evidence{q}.json",
        f"q{q}.json",
    ]
    if q == 2:
        files.extend(f"task{i}.txt" for i in range(4))
    else:
        files.extend(["q2_lock.json", "targets2.json", "ballots.json"])
    return {
        "sources": blind.receipt(root, files),
        "public": blind.receipt(HERE, PUBLIC),
        "generator": digest(GENERATOR.read_bytes()),
        "quarter": q,
    }


def validate(root, q):
    require_same(lock(root, q), root / f"q{q}_lock.json")
    if q == 3:
        validate(root, 2)


def forecast(root, periods, q, archived=None):
    model = read(HERE / "model.json")
    generator = read(GENERATOR)
    audit = read(root / "audit.json")
    hashes = {a["cik"]: a["sha256"] for a in audit if a["status"] == "eligible"}
    if (
        not periods
        or set(periods) != set(hashes)
        or [r["cik"] for r in cohort.roster(root)] != [a["cik"] for a in audit]
    ):
        raise ValueError("inconsistent roster")
    receipts = {}
    preds = {}
    for c, rows in sorted(periods.items()):
        if f"2026Q{q}" in rows:
            raise ValueError("outcome in history")
        h = sources.history(rows, 2026, q)
        if h is None:
            preds[c] = None
            continue

        def request(field, issuer=c, statements=rows):
            if issuer in receipts:
                raise ValueError("query budget exceeded")
            if archived is not None:
                answer = archived[issuer]
            else:
                raw = sources.capture(root, issuer)
                if digest(raw) != hashes[issuer]:
                    raise ValueError("release changed")
                answer = evidence.lookup(
                    evidence.facts(raw), statements, 2026, q, field
                )
            receipts[issuer] = answer
            return answer

        preds[c] = select(model, generator, h, 2026, q, lookup=request)
    return preds, receipts


def seal(root, q, verify=False, raw=False):
    if q not in (2, 3):
        raise ValueError("invalid quarter")
    if not verify and (root / f"targets{q}.json").exists():
        raise ValueError("outcomes already opened")
    periods = read(root / "inputs.json")
    if q == 3:
        validate(root, 2)
        blind.ballots(root, True)
        periods = sources.append(periods, read(root / "targets2.json"), 2)
    ref = root / f"evidence{q}.json"
    preds, receipts = forecast(
        root, periods, q, read(ref) if verify and not raw else None
    )
    if verify:
        require_same(receipts, ref)
        require_same(preds, root / f"q{q}.json")
    else:
        put(ref, receipts)
        put(root / f"q{q}.json", preds)
    tokens = blind.write_tasks(root, verify) if q == 2 else []
    if verify:
        validate(root, q)
    else:
        put(root / f"q{q}_lock.json", lock(root, q))
    return {
        "questions": len(receipts),
        "tokens": tokens,
        "digest": digest((root / f"q{q}_lock.json").read_bytes()),
    }


def reveal(root, q, verify=False):
    validate(root, q)
    blind.ballots(root, True)
    targets = sources.next_round(root, read(root / "audit.json"), q)
    if set(targets) != set(read(root / "inputs.json")):
        raise ValueError("outcome set changed")
    for y in targets.values():
        if y and not sources.truth({f"2026Q{q}": y}, 2026, q):
            raise ValueError("outcome outside window")
    if verify:
        require_same(targets, root / f"targets{q}.json")
    else:
        put(root / f"targets{q}.json", targets)
    return sum(bool(x) for x in targets.values())


def run(root, action):
    if action == "prepare":
        return prepare(root)
    if action in ("seal2", "seal3", "open2", "open3"):
        return (seal if action.startswith("seal") else reveal)(root, int(action[-1]))
    if action in ("reviews", "ballots"):
        validate(root, 2)
        return blind.reviews(root) if action == "reviews" else blind.ballots(root)[1]
    if action not in ("score", "verify", "verify-raw"):
        raise ValueError("bad step")
    raw = action == "verify-raw"
    if raw:
        prepare(root, True)
    for q in (2, 3):
        seal(root, q, True, raw)
        if raw:
            reveal(root, q, True)
    from .score import score

    stats, details = score(root)
    if action == "score":
        put(root / "summary.json", stats)
        put(root / "details.json", details)
    else:
        require_same(stats, root / "summary.json")
        require_same(stats, HERE / "summary.json")
        require_same(details, root / "details.json")
    return digest((root / "summary.json").read_bytes())
