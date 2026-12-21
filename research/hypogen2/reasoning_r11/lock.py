"""Freeze inputs, generated responses and decision code. Rebuild before scoring."""

from pathlib import Path

from research.hypogen2.reasoning_r2.sources import digest, encode
from research.hypogen2.reasoning_r6.blind import file
from research.hypogen2.reasoning_r6.pipeline import receipt
from research_app import (
    active_contrasts,
    filing_experiments,
    source_dependence,
    source_shift,
)

from . import issuers, packets, worlds

HERE = Path(__file__).resolve().parent
FILES = [
    "PROTOCOL.md",
    "engine.json",
    "seed",
    "pool.json",
    "captures.log",
    "public.json",
    "secret.json",
    "issuers.json",
    "audit.json",
]


def prepare(root, verify=True):
    paths = [
        Path(m.__file__)
        for m in (
            issuers,
            worlds,
            packets,
            active_contrasts,
            source_shift,
            filing_experiments,
            source_dependence,
        )
    ]
    obs, hidden = worlds.make(int((root / "seed").read_text()))
    cases, audit = issuers.panel(root)
    file(root, "PROTOCOL.md", (HERE / "PROTOCOL.md").read_bytes(), verify)
    for name, v in [
        ("engine", {p.name: digest(p.read_bytes()) for p in paths}),
        ("public", obs),
        ("secret", hidden),
        ("issuers", cases),
        ("audit", audit),
    ]:
        file(root, name + ".json", encode(v), verify)
    return stage(root, 0, verify)


def stage(root, n, verify=True):
    files = FILES
    if n:
        name = f"answers{n - 1}.sha256"
        receipt(
            root,
            name,
            [f"wave{n - 1}.sha256", *[f"a{n - 1}{i}.json" for i in range(4)]],
            verify,
        )
        files = [name]
    costs = packets.wave(root, n, verify)
    return receipt(
        root, f"wave{n}.sha256", [*files, *[f"w{n}{i}.txt" for i in range(4)]], verify
    ), costs
