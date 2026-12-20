"""Independent checks on the paired aggregate and selected per-case arithmetic."""

import json
import sys
from math import isclose
from pathlib import Path
from statistics import mean, median

from .diagnostics import diagnose
from .evaluate import run


def read(folder, key):
    return json.loads((folder / (key + ".json")).read_bytes())


def verify(src, dest, expected):
    if dest.resolve() == src.resolve():
        raise ValueError("use a new output directory")
    run(src, dest)
    summary = read(dest, "summary")
    if summary != json.loads(expected.read_bytes()):
        raise ValueError("differences from archived results")
    inputs = read(src, "inputs")
    outcomes = read(src, "outcomes")
    result = read(dest, "scores")
    price = []
    flat = []
    eps = []
    for x, y, z in zip(inputs, outcomes, result, strict=True):
        if not x["id"] == y["id"] == z["id"] or x["as_of"] < x["snapshot"]:
            raise ValueError("mismatched panel or date")
        if any(k > x["as_of"][:7] for k in x["history_pe"]) or x["code"] in x["peers"]:
            raise ValueError("unexpected market observation")
        if z["eps_status"] == "scored":
            eps.append(abs(x["eps_v6"] + sum(x["past"][1:]) - sum(y["actual"])))
        if z["price_status"] == "scored":
            if not x["comparable"] or y["action"] or not y["prices"][-1]:
                raise ValueError("ineligible price pair")
            origin = x["close"]
            multiple = sorted(
                [
                    origin / sum(x["past"]),
                    median(x["peers"].values()),
                    median(x["history_pe"].values()),
                ]
            )[1]
            target = multiple * (x["eps_v6"] + sum(x["past"][1:]))
            if not isclose(
                target, z["market"]["prices"]["both"], rel_tol=1e-9, abs_tol=1e-9
            ):
                raise ValueError("target mismatch")
            price.append(100 * abs(target - y["prices"][-1]) / origin)
            flat.append(100 * abs(origin - y["prices"][-1]) / origin)
    a = summary["all"]
    for series, n, metric in [
        (eps, a["eps_n"], a["eps_mae"]["v6"]),
        (price, a["price_n"], a["prices"]["both"]["error_pct"]),
        (flat, a["price_n"], a["prices"]["flat"]["error_pct"]),
    ]:
        if len(series) != n or not isclose(mean(series), metric, abs_tol=1e-9):
            raise ValueError("independent arithmetic did not reproduce the aggregate")
    print("Verified", len(result), "cases,", len(eps), "EPS,", len(price), "prices")
    return diagnose(result)


if __name__ == "__main__":
    root, output = map(Path, sys.argv[1:])
    ref = Path(__file__).resolve().parent
    for name, expected in (
        ("primary", "summary.json"),
        ("expanded", "supplement_summary.json"),
    ):
        checks = verify(root / name, output / name, ref / expected)
        if checks != read(ref, "diagnostics")[name]:
            raise ValueError("diagnostic mismatch")
