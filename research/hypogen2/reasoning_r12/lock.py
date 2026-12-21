"""Seal a fresh benchmark, policies and delivered packets."""

from pathlib import Path

from research.hypogen2.reasoning_r2.sources import digest, encode
from research.hypogen2.reasoning_r6.blind import file
from research.hypogen2.reasoning_r6.pipeline import receipt
from research_app import (
    active_contrasts,
    contrast_review,
    experiment_partner,
    verified_contrasts,
)

from . import packets, worlds

HERE = Path(__file__).resolve().parent


def seal_answers(root, t, verify):
    name = f"answers{t}.sha256"
    receipt(
        root, name, [f"wave{t}.sha256", *[f"a{t}{i}.json" for i in range(4)]], verify
    )
    return name


def stage(root, t, verify=True):
    if t == 0:
        cases, hidden = worlds.make(int((root / "seed").read_text()))
        files = [
            Path(m.__file__)
            for m in (
                packets,
                worlds,
                active_contrasts,
                contrast_review,
                verified_contrasts,
                experiment_partner,
            )
        ]
        file(root, "PROTOCOL.md", (HERE / "PROTOCOL.md").read_bytes(), verify)
        for name, obj in [
            ("public", cases),
            ("secret", hidden),
            ("engine", {f.name: digest(f.read_bytes()) for f in files}),
        ]:
            file(root, name + ".json", encode(obj), verify)
        prior = ["PROTOCOL.md", "public.json", "secret.json", "seed", "engine.json"]
    else:
        prior = [seal_answers(root, t - 1, verify)]
    stats = packets.wave(root, t, verify)
    return receipt(
        root, f"wave{t}.sha256", prior + [f"w{t}{i}.txt" for i in range(4)], verify
    ), stats
