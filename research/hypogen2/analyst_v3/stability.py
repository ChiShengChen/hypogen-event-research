"""Post-hoc company resampling of fixed, rounded paired MAEs. No selection or fitting."""

import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def cohorts():
    core = json.loads((ROOT / "core.json").read_text(encoding="utf-8"))
    ext = json.loads((ROOT / "extension.json").read_text(encoding="utf-8"))
    return {
        "base": {key: row["original_57"] for key, row in core.items()},
        "ext": ext["scores"],
    }


def compare(panel, field, denom, rounds=10000, seed=20261220):
    pairs = [
        (code, v[denom], v[field]["v3"] - v[field]["v2"])
        for code, v in sorted(panel["by_issuer"].items())
        if v[denom]
    ]

    def delta(sample):
        return sum(n * d for _, n, d in sample) / sum(n for _, n, _ in sample)

    rng = random.Random(seed)
    draws = sorted(delta(rng.choices(pairs, k=len(pairs))) for _ in range(rounds))
    loo = {c: round(delta([p for p in pairs if p[0] != c]), 6) for c, _, _ in pairs}
    return {
        "companies": len(pairs),
        "observations": sum(n for _, n, _ in pairs),
        "better": sum(d < 0 for _, _, d in pairs),
        "equal": sum(d == 0 for _, _, d in pairs),
        "worse": sum(d > 0 for _, _, d in pairs),
        "difference": round(delta(pairs), 6),
        "resampling_95": [round(draws[int(rounds * i)], 6) for i in (0.025, 0.975)],
        "leave_one_company_out": loo,
    }


def results():
    return {
        name: {
            k: {
                "eps": compare(g, "eps_mae", "matched_eps_n"),
                "gm": compare(g, "gm_mae_pp", "full_n"),
            }
            for k, g in group.items()
        }
        for name, group in cohorts().items()
    }


if __name__ == "__main__":
    print(json.dumps(results(), ensure_ascii=False, indent=2, sort_keys=True))
