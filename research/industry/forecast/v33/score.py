"""Compare sealed policies and a chronological read queue. Never rank with subsequent outcomes."""

import argparse
from collections import Counter, defaultdict
from decimal import Decimal as D

from ..v27.holdout.prepare import persist
from ..v27.lock import checked, digest, fmt, old
from ..v31 import score as metrics
from .data import BLOCKS, HERE
from .freeze import ARMS, PRICE, frozen
from .outcomes import actual

CONTROLS = ("v32", "v31", "v30", "common", "one", "free")


def queue(records, budget):
    """Inputs are sealed policy choices only. No labels or errors are available to this function."""
    if type(budget) != int or budget < 0:
        raise ValueError("Invalid queue capacity")
    remaining = {k: budget for k in ARMS}
    results = {}
    order = sorted(records, key=lambda k: (records[k]["filed"], records[k]["cik"], k))
    for key in order:
        r = records[key]
        actions = {}
        for arm in r["arms"]:
            left = remaining[arm]
            if left >= 2:
                path = r["arms"][arm]
            elif left == 1:
                path = r["last"].get(arm, r["arms"]["one"])
            else:
                path = dict(asks=[], eps=r["free"], rethink=None)
            remaining[arm] -= len(path["asks"])
            if remaining[arm] < 0:
                raise ValueError("Exceeded queue budget")
            actions[arm] = path
        results[key] = dict(cik=r["cik"], filed=r["filed"], free=r["free"], arms=actions, checks=[])
    return results


def transition(r):
    a, b = [r["paths"][arm][:1] for arm in ("v32", "v33")]
    if a == b:
        return "same"
    if not a:
        return "started"
    if not b:
        raise ValueError("A positive option cannot suppress all purchases")
    return "switched"


def describe_changes(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[transition(r)].append(r)
    stats = {}
    for group, cases in groups.items():
        delta = [r["loss"]["v33"] - r["loss"]["v32"] for r in cases if "loss" in r]
        extra = sum(r["asks"]["v33"] - r["asks"]["v32"] for r in cases)
        stats[group] = dict(
            n=len(cases),
            matched=len(delta),
            better=sum(d < 0 for d in delta),
            worse=sum(d > 0 for d in delta),
            same=sum(d == 0 for d in delta),
            extra_reads=extra,
            sum_errors=fmt(sum(delta, D(0))),
            sum_cost_adjusted=fmt(sum(delta, D(0)) + extra * PRICE),
        )
    return stats


def arms(rows):
    valid = [r for r in rows if "loss" in r]
    if not valid or len(valid) != len({(r["cik"], r["end"]) for r in valid}):
        raise ValueError("Empty or duplicated outcomes")
    return {arm: metrics.arm_stats(rows, valid, arm) for arm in ARMS}


def summarize(rows, limited, cap):
    valid = [r for r in rows if "loss" in r]
    shared = arms(limited)
    if any(a["attempts"] > cap for a in shared.values()):
        raise ValueError("Excess total spending")
    return dict(
        eligible=len(rows),
        firms=len({r["cik"] for r in rows}),
        matched=len(valid),
        issuers=len({r["cik"] for r in valid}),
        arms=arms(rows),
        v33_minus={a: metrics.compare(rows, a, treatment="v33", seed=33) for a in CONTROLS},
        equal_attempts={a: metrics.equal_cost(rows, a, treatment="v33") for a in CONTROLS if a != "free"},
        changes=describe_changes(rows),
        first=dict(Counter(r["paths"]["v33"][0] for r in rows if r["paths"]["v33"])),
        queue=dict(cap=cap, arms=shared),
    )


def study():
    locks = {p: frozen(p) for p in BLOCKS}
    ids = [{r["cik"] for r in checked(lock).values()} for lock in locks.values()]
    if ids[0] & ids[1] or PRICE != metrics.PRICE:
        raise ValueError("Invalid panels or scoring cost")
    panels, limited, caps, sources, trace = {}, {}, {}, {}, {}
    for p, lock in locks.items():
        caps[p] = lock["config"]["queue"]
        q = queue(checked(lock), caps[p])
        labels, source = actual(p, lock)
        panels[p], sources[p] = metrics.unpack(lock, labels, source)
        limited[p], _ = metrics.unpack(dict(cases=q, fingerprint=digest(q)), labels, source)
        trace.update(
            {
                p + "/" + k: dict(filed=r["filed"], slots={a: len(v["asks"]) for a, v in r["arms"].items()})
                for k, r in q.items()
            }
        )
    summary = {p: summarize(panels[p], limited[p], caps[p]) for p in BLOCKS}
    summary["primary"] = summarize(sum(panels.values(), []), sum(limited.values(), []), sum(caps.values()))
    return (
        dict(price=str(PRICE), sources=sources, fingerprint=digest(summary), cases=summary),
        dict(sources=sources, fingerprint=digest(trace), cases=trace),
    )


def save(filename, report, write):
    dst = HERE / filename
    if write:
        persist(dst, report)
    if old.read(dst) != report:
        raise ValueError(f"Changed results in {filename}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    report, trace = study()
    save("summary.json", report, args.write)
    save("queue.json", trace, args.write)
    for p, r in checked(report).items():
        print(p, r["matched"], r["arms"]["v33"]["attempts"], r["v33_minus"]["v32"], flush=True)
