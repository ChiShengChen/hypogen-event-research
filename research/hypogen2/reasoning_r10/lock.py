"""Bind both study phases and generator before unblinding."""

from pathlib import Path

from research.hypogen2.reasoning_r2.sources import digest, encode
from research.hypogen2.reasoning_r6.blind import file
from research.hypogen2.reasoning_r6.pipeline import receipt
from research_app import intervention_discovery, source_dependence

from . import packets, worlds

HERE = Path(__file__).resolve().parent


def prepare(root, verify=True):
    paths = [
        Path(m.__file__)
        for m in (worlds, packets, intervention_discovery, source_dependence)
    ]
    file(root, "PROTOCOL.md", (HERE / "PROTOCOL.md").read_bytes(), verify)
    obs, trials, truth = worlds.make(int((root / "seed").read_text()))
    for n, v in [
        ("public", obs),
        ("trials", trials),
        ("secret", truth),
        ("engine", {p.name: digest(p.read_bytes()) for p in paths}),
    ]:
        file(root, n + ".json", encode(v), verify)
    costs = packets.wave(root, 0, verify)
    return receipt(
        root,
        "first.sha256",
        [
            "PROTOCOL.md",
            "seed",
            "engine.json",
            "public.json",
            "trials.json",
            "secret.json",
            *[f"w0{i}.txt" for i in range(4)],
        ],
        verify,
    ), costs


def update(root, verify=True):
    receipt(
        root,
        "initial.sha256",
        ["first.sha256", *[f"a0{i}.json" for i in range(4)]],
        verify,
    )
    costs = packets.wave(root, 1, verify)
    return receipt(
        root,
        "update.sha256",
        ["initial.sha256", *[f"w1{i}.txt" for i in range(4)]],
        verify,
    ), costs
