"""Exploratory diagnostics on sealed evaluation predictions. No additional forecast rules."""

import argparse
from collections import Counter, defaultdict
from decimal import Decimal as D

from ..v27.holdout.prepare import persist
from ..v27.lock import checked, digest, fmt, old
from ..v28.score import compare
from .data import HERE, TRANSFER
from .score import score


def direction(loss):
    diff = D(loss["adaptive"]) - D(loss["statistical"])
    return "better" if diff < 0 else "worse" if diff > 0 else "tie"


def diagnostics(rows):
    matched = [r for r in rows if "loss" in r]
    changed = [r for r in matched if r["eps"]["adaptive"] != r["eps"]["statistical"]]
    joint = Counter()
    discordant = []
    by_cik = defaultdict(list)
    for r in matched:
        by_cik[r["cik"]].append(D(r["loss"]["adaptive"]) - D(r["loss"]["statistical"]))
    for r in changed:
        margin, eps = direction(r["margin"]["error"]), direction(r["loss"])
        joint[f"margin_{margin}_eps_{eps}"] += 1
        if margin != eps:
            discordant.append([r["issuer"], r["event"]])
    total = sum(sum(values) for values in by_cik.values())
    omitted = {k: fmt((total - sum(values)) / (len(matched) - len(values))) for k, values in by_cik.items()}
    return dict(
        v28_minus_original=compare(matched, "statistical", "original"),
        changes=len(changed),
        joint=dict(joint),
        discordant=discordant,
        # The product retains full precision. The net-only control uses the exported 8 decimal places.
        net_diff_above_microdollar=sum(
            abs(D(r["eps"]["adaptive"]) - D(r["eps"]["net"])) > D(".000001") for r in matched
        ),
        sum_delta=fmt(total),
        omit_one=omitted,
        sign_flips=[k for k, d in omitted.items() if D(d) * total < 0],
    )


def report():
    source = old.read(HERE / "summary.json")
    summary = checked(source)
    cases = {}
    for name, panels in [("calendar", ["calendar"]), ("transfer", TRANSFER)]:
        rows = []
        for panel in panels:
            records, provenance = score(panel)
            if source["artifacts"][panel] != provenance:
                raise ValueError("Inputs differ from the frozen comparison")
            rows.extend(records.values())
        result = diagnostics(rows)
        pair = summary[name]["adaptive_minus"]["statistical"]
        influence = pair["influence"]
        if (
            result["changes"] != pair["changed"]
            or result["omit_one"][influence["cik"]] != influence["omit_delta"]
        ):
            raise ValueError("Inconsistent issuer deletion")
        cases[name] = result
    return dict(summary=digest(source), fingerprint=digest(cases), cases=cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    output = report()
    path = HERE / "diagnostics.json"
    if args.write:
        persist(path, output)
    if old.read(path) != output:
        raise ValueError("Diagnostics changed")
    for name, r in output["cases"].items():
        print(name, {k: v for k, v in r.items() if k != "omit_one"})
