"""Offline filing evaluation. Reacquisition has a different clock from historical availability."""

from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

from research_app.filing_search import search, timestamp

from .blind import read, save

BENCH = Path(__file__).resolve().parents[3] / "benchmarks"
SETS = (
    "execution_holdout",
    "full_holdout",
    "full_pilot",
    "units_holdout",
    "units_pilot",
    "verifier_holdout",
    "verifier_pilot",
)


def cases():
    for name in SETS:
        for x in read(BENCH / f"earnings_{name}.json"):
            yield name, x


def catalog(folder):
    """Pin a NEW local capture. Files named by original digest plus .bin or .diff."""
    out = {}
    for _, x in cases():
        for d in x["documents"]:
            expected = d["sha256"]
            files = [folder / (expected + ext) for ext in (".bin", ".diff")]
            found = [p for p in files if p.is_file()]
            if len(found) != 1:
                raise ValueError("expected one fresh source per input")
            p = found[0]
            out[expected] = {
                "file": p.name,
                "sha256": sha256(p.read_bytes()).hexdigest(),
                "retrieved": datetime.fromtimestamp(p.stat().st_mtime, UTC).isoformat(),
            }
    return out


def run(folder, manifest, *, expand=True):
    out = []
    for dataset, x in cases():
        docs = []
        original = []
        for m in x["documents"]:
            pinned = manifest[m["sha256"]]
            if pinned["file"] not in [m["sha256"] + s for s in (".bin", ".diff")]:
                raise ValueError("invalid capture path")
            if timestamp(pinned["retrieved"]) < timestamp(m["published_at"]):
                raise ValueError("invalid retrieval clock")
            item = dict(
                m,
                ticker=x["ticker"],
                obtained_at=pinned["retrieved"],
                file=pinned["file"],
            )
            original.append(item)
            docs.append(dict(item, sha256=pinned["sha256"]))

        def fetch(meta):
            return (folder / meta["file"]).read_bytes()

        strict = search(dict(x, documents=original), fetch)
        as_of = max((d["obtained_at"] for d in docs), key=timestamp)
        fresh = search(dict(x, documents=docs, as_of=as_of), fetch, expand=expand)
        out.append(
            {
                "dataset": dataset,
                "id": x["id"],
                "ticker": x["ticker"],
                "fresh": fresh,
                "strict_status": strict["status"],
                "hash_match": all(
                    a["sha256"] == b["sha256"] for a, b in zip(original, docs)
                ),
            }
        )
    return out


def matches(proof, expected):
    return (
        proof["status"] == expected["disposition"]
        and all(
            Decimal(proof[k]) == Decimal(expected[k]) for k in ("new_low", "new_high")
        )
        and Decimal(proof["remaining_delta"]) == Decimal(expected["delta"])
    )


def measure(rows):
    if [(r["dataset"], r["id"]) for r in rows] != [(n, c["id"]) for n, c in cases()]:
        raise ValueError("incomplete filing set")
    stats = {k: Counter() for k in ("all", "pilot", "holdout")}
    for row in rows:
        gold = read(BENCH / f"earnings_{row['dataset']}_gold.json")[row["id"]]
        positive = gold["disposition"] != "blocked"
        result = row["fresh"]
        proof = result["proof"]
        if proof:
            verdict = "exact" if positive and matches(proof, gold) else "wrong_accept"
        elif result["status"] == "abstain" and not positive:
            verdict = "correct_block"
        else:
            verdict = "miss_or_unresolved"
        for group in ("all", row["dataset"].split("_")[-1]):
            s = stats[group]
            s.update(["n", verdict])
            s.update(
                dict(
                    positives=int(positive),
                    original_hash_matches=int(row["hash_match"]),
                    strict_verified=int(row["strict_status"] == "verified"),
                    **result["usage"],
                )
            )
    return stats


def evaluate(folder, save_to):
    manifest = read(folder / "manifest.json")
    rows = {
        name: run(folder, manifest, expand=flag)
        for name, flag in (("first", False), ("expanded", True))
    }
    save(save_to, rows)
    return {k: measure(v) for k, v in rows.items()}
