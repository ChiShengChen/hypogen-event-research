"""Exploratory Q3 repetition of the automated decision on the same companies."""

from pathlib import Path

from research_app.reasoning_rank import guarded_pick, rank

from .score import evaluate, summarize
from .sources import digest, extract, put, raw_file, read


def predict(root):
    inputs = read(root / "inputs.json")
    known = read(root / "targets.json")
    result = {}
    for cik, past in inputs.items():
        row = known[cik]
        if not row or row["filed"] > "2026-08-31":
            result[cik] = None
            continue
        history = {k: v["level"] for k, v in past.items()}
        history["2026Q2"] = row["level"]
        r = rank(history, quarter=3)
        r["picks"]["guarded"] = guarded_pick(r)
        result[cik] = {"ranking": r, "scale": history["2025Q3"]["R"]}
    return result


def freeze(root):
    put(root / "next.json", predict(root))
    put(root / "transfer_lock.json", seal(root))


def seal(root):
    return {
        "protocol": digest(Path(__file__).with_name("TRANSFER.md").read_bytes()),
        "predictions": digest((root / "next.json").read_bytes()),
        "previous": digest((root / "targets.json").read_bytes()),
    }


def targets(root):
    targets = {}
    for meta in read(root / "audit.json"):
        if meta["status"] != "eligible":
            continue
        cik = meta["cik"]
        raw = raw_file(root / "edgar", cik).read_bytes()
        if digest(raw) != meta["sha256"]:
            raise ValueError("changed release")
        y = extract(raw, cik, "2026-12-15").get("2026Q3")
        if y and y["filed"] <= "2026-08-31":
            raise ValueError("target already known")
        targets[cik] = y
    return targets


def study(root, *, open_targets=False):
    frozen = read(root / "next.json")
    if seal(root) != read(root / "transfer_lock.json") or predict(root) != frozen:
        raise ValueError("temporal predictions changed")
    if open_targets:
        put(root / "next_targets.json", targets(root))
    observed = read(root / "next_targets.json")
    if set(observed) != set(frozen):
        raise ValueError("incomplete follow-up")
    rows = []
    for cik, item in frozen.items():
        empty = {"method": None, "hit": 0, "joint": 0, "loss": None}
        if not item:
            rows.append(
                dict.fromkeys(
                    (
                        "expected",
                        "robust",
                        "guarded",
                        "carry",
                        "recent",
                        "seasonal",
                        "r1",
                        "growth",
                        "damped",
                    ),
                    empty,
                )
            )
            continue
        _, assess = evaluate(item, observed[cik], item["scale"])
        methods = {a: assess(n) for a, n in item["ranking"]["picks"].items()}
        methods.update({n: assess(n) for n in item["ranking"]["cards"]})
        rows.append(methods)
    analysis = summarize(rows)
    analysis["guard_vs_carry"] = summarize(
        [{"expected": d["carry"], "robust": d["guarded"]} for d in rows]
    )["paired"]
    analysis["lock"] = digest((root / "transfer_lock.json").read_bytes())
    analysis["targets"] = digest((root / "next_targets.json").read_bytes())
    return analysis
