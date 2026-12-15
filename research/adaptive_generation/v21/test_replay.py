"""Checks that do not require fresh model calls or network access."""

import importlib.util
import os
from pathlib import Path
import tempfile

import pytest

from .design import ARMS, CASES, HERE, RAW, digest, read
from .score import SEALED, contrast, score


def test_all_blind_returns_are_accounted_for():
    results = read(HERE / "results.json")
    assert set(results["cases"]) == set(CASES)
    assert set(results["summary"]) == set(ARMS)
    assert sum(item["card_votes"] for item in results["summary"].values()) == 138
    assert contrast([1, 1, 1, 1, 1, 1])["two_sided"] == 0.03125
    assert contrast([0, 0, 0, 0, 0, 0])["two_sided"] == 1
    for n, row in enumerate(results["rotations"]):
        assert row["packet_hash"] == SEALED[n]
        assert row["ballot_hash"] == digest(read(RAW / f"r{n}.json"))


def test_full_replay_with_cached_o200k():
    cache = Path(
        os.getenv("TIKTOKEN_CACHE_DIR")
        or os.getenv("DATA_GYM_CACHE_DIR")
        or Path(tempfile.gettempdir()) / "data-gym-cache"
    )
    if (
        not importlib.util.find_spec("tiktoken")
        or not (cache / "fb374d419588a4632f3f557e76b4b70aebbca790").exists()
    ):
        pytest.skip("optional tiktoken and cached o200k_base vocabulary needed")
    from .example import run

    assert score() == read(HERE / "results.json")
    assert run() == read(HERE / "example.json")
