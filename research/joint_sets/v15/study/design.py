"""Frozen task generation and paired decision rule. Importing this file draws no data."""

import numpy as np
from ...robust.core import family, BITS

SEED = 150731
PRICE = 0.04
FEES = (0.0, 0.01, 0.02, 0.04, 0.06, 0.08)
GRID = np.arange(11) / 10
TRAIN = slice(0, 6000)
DEV = slice(6000, 8000)
TEST = slice(8000, 10000)
MODELS = {
    "qwen": (
        "Qwen/Qwen2.5-Coder-0.5B-Instruct-GGUF",
        "ebb2015119c907b064c512bf053e945850b5875f",
        "qwen2.5-coder-0.5b-instruct-q4_k_m.gguf",
        "1d9614638d18024d0fbb36575a15f1302a3adf044df10345688ec4f6e1c4ff32",
    ),
    "smol": (
        "bartowski/SmolLM2-360M-Instruct-GGUF",
        "7be6f65f1db715fe5dc5a4634c0d459b4eed42ec",
        "SmolLM2-360M-Instruct-Q4_K_M.gguf",
        "2fa3f013dcdd7b99f9b237717fa0b12d75bbb89984cc1274be1471a465bac9c2",
    ),
}
COMPANIES = {
    "MSFT": 789019,
    "AMZN": 1018724,
    "META": 1326801,
    "NFLX": 1065280,
    "CRM": 1108524,
    "ORCL": 1341439,
    "ADBE": 796343,
    "IBM": 51143,
    "GOOGL": 1652044,
    "CSCO": 858877,
    "DELL": 1571996,
    "HPQ": 47217,
    "AVGO": 1730168,
    "COST": 909832,
    "WMT": 104169,
    "NKE": 320187,
    "PEP": 77476,
    "KO": 21344,
    "PG": 80424,
    "CAT": 18230,
    "DE": 315189,
    "HON": 773840,
    "GM": 1467858,
    "TSLA": 1318605,
}


def draw(index):
    rng = np.random.default_rng([SEED, index])
    p = rng.choice([0.15, 0.30, 0.50, 0.70, 0.85], 4)
    parents = [0, int(rng.integers(2)), int(rng.integers(3))]
    w = rng.choice([-1, 1], 3) * np.log(rng.choice([1.25, 2.0, 4.0, 10.0, 25.0], 3))
    worlds, _ = family(p, parents, np.exp(w))
    tables = []
    repeats = []
    for j, i in enumerate(parents, 1):
        cell = 2 * BITS[:, i].astype(int) + BITS[:, j]
        probs = np.bincount(cell, weights=worlds[0], minlength=4)
        n = int(rng.choice([8, 32, 128, 512]))
        copies = int(rng.choice([1, 4]))
        tables.append(rng.multinomial(n // copies, probs) * copies)
        repeats.append(copies)
    return p, parents, w, worlds, np.array(tables), np.array(repeats)


def choose(validation):
    """Highest mean utility, then smallest global log-odds multiplier."""
    return int(np.argmax(np.round(np.mean(validation, axis=0), 12)))


def compare(test):
    """Paired mean differences. Three two-sided percentile intervals, family level 95%."""
    delta = np.column_stack(
        [test["adaptive"] - test[k] for k in ("nominal", "mixture", "global")]
    )
    assert delta.shape == (2000, 3) and np.isfinite(delta).all()
    rng = np.random.default_rng(SEED + 1)
    samples = np.vstack(
        [delta[rng.integers(0, 2000, (100, 2000))].mean(axis=1) for _ in range(100)]
    )
    lo, hi = np.quantile(samples, [0.05 / 6, 1 - 0.05 / 6], axis=0)
    return {
        k: dict(delta=float(d), lo=float(a), hi=float(b))
        for k, d, a, b in zip(
            ("nominal", "mixture", "global"), delta.mean(axis=0), lo, hi
        )
    }


def prompt(counts, reverse):
    a, b, c, d = map(int, counts)
    first, second = ("negative", "positive") if reverse else ("positive", "negative")
    return (
        f"Two binary claims X and Y have these observation counts:\n"
        f"X=0 Y=0: {a}\nX=0 Y=1: {b}\nX=1 Y=0: {c}\nX=1 Y=1: {d}\n"
        f"Is the association between X and Y positive or negative? "
        f"Positive means Y=1 is more likely when X=1 than when X=0. "
        f"Choose A for {first}, B for {second}. Answer with A or B only.\nAnswer:"
    )
