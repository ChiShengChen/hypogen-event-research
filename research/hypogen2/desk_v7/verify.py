"""Compare independent replays, including every rank and outcome."""

import json
import math
import sys
from pathlib import Path


def compare(a, b):
    if isinstance(a, dict):
        assert a.keys() == b.keys()
        for k in a:
            compare(a[k], b[k])
    elif isinstance(a, list):
        assert len(a) == len(b)
        for x, y in zip(a, b):
            compare(x, y)
    elif isinstance(a, float):
        assert math.isclose(a, b, abs_tol=1e-8, rel_tol=1e-7)
    else:
        assert a == b


if __name__ == "__main__":
    expected = json.loads(Path(__file__).with_name("results.json").read_text())
    actual = json.loads(Path(sys.argv[1]).read_text())
    compare(expected, actual)
    for name in ("main", "strict", "C", "observed"):
        rows = actual[name]["rows"]
        for budget, methods in actual[name]["stats"].items():
            for method, table in methods.items():
                selected = [
                    r
                    for r in rows
                    if r["rank"][method] <= math.ceil(r["pool"] * int(budget) / 100)
                ]
                m = table["all"]
                assert len(selected) == m["picks"] == methods["v7"]["all"]["picks"]
                assert m["covered_turns"] + m["covered_flat"] + m["pending"] == len(
                    selected
                )
                assert m["tp"] == sum(
                    r["y"] == 1 and (method != "screen" or r["screen"] is not None)
                    for r in selected
                )
    print("PASS: all results, ranks and budgets")
