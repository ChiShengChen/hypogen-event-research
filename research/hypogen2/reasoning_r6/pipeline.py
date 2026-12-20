"""Offline study with separate decision and outcome stages."""

from pathlib import Path

from research.hypogen2.reasoning_r2.sources import digest, put, read
from research.hypogen2.reasoning_r3 import sources
from research.hypogen2.reasoning_r3.pipeline import require_same
from research.hypogen2.reasoning_r5 import evidence
from research_app.mechanism_research import route
from research_app.research_selection import select

from . import cohort, documents

HERE = Path(__file__).resolve().parent
M4 = HERE.parent / "reasoning_r4" / "model.json"
M5 = HERE.parent / "reasoning_r5" / "model.json"


def forecasts(root, inputs, audit, q):
    m, g = read(M5), read(M4)
    hashes = {a["cik"]: a["sha256"] for a in audit if a["status"] == "eligible"}
    if not inputs or set(inputs) != set(hashes):
        raise ValueError("cohort mismatch")
    result = {}
    for c, periods in sorted(inputs.items()):
        if f"2026Q{q}" in periods:
            raise ValueError("outcome leakage")

        def query(field, cik=c, rows=periods):
            raw = sources.capture(root, cik)
            if digest(raw) != hashes[cik]:
                raise ValueError("changed financials")
            return evidence.lookup(evidence.facts(raw), rows, 2026, q, field)

        h = sources.history(periods, 2026, q)
        p = select(m, g, h, 2026, q, lookup=query) if h else None
        result[c] = {"pred": p, "route": route(p)}
    return result


def stage(root, q, verify=False):
    def save(name, data):
        if verify:
            require_same(data, root / name)
        else:
            put(root / name, data)

    if q not in (2, 3) or (not verify and (root / f"targets{q}.json").exists()):
        raise ValueError("invalid or opened round")
    require_same(cohort.roster(root), root / "slate.json")
    if q == 2:
        inputs, audit = sources.screen(root)
        save("audit.json", audit)
        save("inputs.json", inputs)
    else:
        inputs = sources.append(
            read(root / "inputs.json"), read(root / "targets2.json"), 2
        )
        audit = read(root / "audit.json")
    preds = forecasts(root, inputs, audit, q)
    save(f"q{q}.json", preds)
    docs = documents.panel(root, q, inputs, audit)
    save(f"docs{q}.json", docs)
    return len(inputs)


def receipt(root, name, files, verify):
    lines = "".join(f"{digest((root / f).read_bytes())}  {f}\n" for f in files)
    if verify:
        if lines.encode() != (root / name).read_bytes():
            raise ValueError(f"receipt mismatch {name}")
    else:
        with (root / name).open("xb") as out:
            out.write(lines.encode())
    return digest(lines.encode())


def check(root, q):
    if (root / "PROTOCOL.md").read_bytes() != (HERE / "PROTOCOL.md").read_bytes():
        raise ValueError("plan changed")
    receipt(
        root,
        "seal2.sha256",
        [
            "PROTOCOL.md",
            "previous.json",
            "r3audit.json",
            "r4audit.json",
            "r5audit.json",
            "tickers.json",
            "slate.json",
            "audit.json",
            "inputs.json",
            "q2.json",
            "docs2.json",
            "sources2.log",
            "claims.txt",
            "alternates.json",
            *[f"task{i}.txt" for i in range(4)],
        ],
        True,
    )
    receipt(
        root,
        "answers.sha256",
        [
            "seal2.sha256",
            *[f"write{i}.json" for i in range(4)],
            "review0.txt",
            "review1.txt",
        ],
        True,
    )
    receipt(root, "votes.sha256", ["answers.sha256", "vote0.json", "vote1.json"], True)
    if q == 3:
        seal3(root, True)
        if (root / "EXPLORATORY.md").read_bytes() != (
            HERE / "EXPLORATORY.md"
        ).read_bytes():
            raise ValueError("challenge changed")
        receipt(
            root,
            "extra.sha256",
            [
                "seal3.sha256",
                "EXPLORATORY.md",
                "axes.txt",
                *[f"extra{i}.txt" for i in range(4)],
            ],
            True,
        )
        receipt(
            root,
            "work.sha256",
            [
                "extra.sha256",
                *[f"work{i}.json" for i in range(4)],
                "panel0.txt",
                "panel1.txt",
            ],
            True,
        )
        receipt(
            root, "marks.sha256", ["work.sha256", "marks0.json", "marks1.json"], True
        )


def seal3(root, verify=False):
    return receipt(
        root,
        "seal3.sha256",
        ["votes.sha256", "targets2.json", "sources3.log", "q3.json", "docs3.json"],
        verify,
    )


def reveal(root, q, verify=False):
    check(root, q)
    target = root / f"targets{q}.json"
    values = sources.next_round(root, read(root / "audit.json"), q)
    if verify:
        require_same(values, target)
    else:
        put(target, values)
