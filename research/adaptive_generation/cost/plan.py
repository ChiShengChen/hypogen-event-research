"""Inspect the cheapest disclosure bundle for named, fixed study metrics."""

import argparse
import json
from .checks import joint_plan, routes
from .design import FIELDS, tasks


def bundle(indices, fees):
    items = [t for t in tasks() if not t["expanded"]]
    if not indices or not set(indices) <= set(range(len(items))):
        raise ValueError("Choose measure numbers 0 through 17")
    chosen = [items[i] for i in dict.fromkeys(indices)]
    plan = joint_plan([routes(t) for t in chosen], fees)
    formulas = plan.pop("formulas")
    plan["inputs"] = {FIELDS[f]: fees[f] for f in plan["fields"]}
    plan["measurements"] = [
        dict(id=t["measure"], label=t["label"], original=t["target"], check=expr)
        for t, expr in zip(chosen, formulas, strict=True)
    ]
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "metrics", nargs="*", type=int, help="0-based metric numbers, default all"
    )
    parser.add_argument(
        "--fees", nargs=7, type=int, default=[1] * 7, metavar=tuple(FIELDS)
    )
    args = parser.parse_args()
    result = bundle(
        args.metrics or list(range(18)), dict(zip(FIELDS, args.fees, strict=True))
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
