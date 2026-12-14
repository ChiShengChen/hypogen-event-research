"""Exploratory question routing, fixed after inspecting the main experiment."""

from pathlib import Path
import argparse
from research.evidence_queries import View, support, summarize
from research.evidence_experiment import (
    ROOT,
    inputs,
    sources,
    packet,
    dump,
    frozen,
    live,
)


def route(v):
    pick = summarize(v, support(v))["program"]
    return "magnitude" if pick == v.known else "selected"


def build():
    design, reqs = inputs()
    truth = {r["id"]: r["x"] for r in sources()}
    plans = {}
    new = {}
    for batch, items in design.items():
        for q, r in items.items():
            arm = route(View(**r["view"]))
            plans[r["id"]] = arm
            r["tests"]["routed"] = r["tests"][arm]
        new[batch + "-routed"] = packet(items, truth, "routed")
    frozen(ROOT / "route.json", dump(plans) + "\n")
    frozen(ROOT / "route_packets.json", dump(new) + "\n")
    return plans, design, new


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--live-cache", type=Path)
    cli.add_argument("--workers", type=int, default=4)
    args = cli.parse_args()
    plans, _, new = build()
    if args.live_cache:
        live(new, args.live_cache, args.workers, "route_responses.jsonl")
