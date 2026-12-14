"""Sum-only paired contrasts. The report tally is computed offline."""

from itertools import product
from random import Random
import argparse
from pathlib import Path

from research.filing_benchmark import (
    ROOT,
    KEYS,
    YEARS,
    bits,
    design,
    dump,
    frozen,
    obj,
    run,
    sources,
)

GROUPS = ("pairA", "pairB")
SEED = 20261220


def label(ranges, center):
    out = [False] * 4
    for v in product(*(range(l, h + 1) for l, h in ranges)):
        if abs(sum(v) - center) <= 1:
            peak = max(map(abs, v))
            for j, q in enumerate(v):
                if abs(q) == peak:
                    out[j] = True
    assert any(out)
    return "".join(str(int(x)) for x in out)


def interval_check(ranges, center):
    bits_out = []
    for j, (low, high) in enumerate(ranges):
        ok = False
        for x in range(low, high + 1):
            a = b = x
            for i, (l, h) in enumerate(ranges):
                if i == j:
                    continue
                le, ri = max(l, -abs(x)), min(h, abs(x))
                if le > ri:
                    break
                a += le
                b += ri
            else:
                if a <= center + 1 and b >= center - 1:
                    ok = True
                    break
        bits_out.append(str(int(ok)))
    return "".join(bits_out)


def create():
    rng = Random(SEED)
    raw = {z["id"]: z for z in sources()}
    options = {}
    for year, records in design().items():
        for z in records:
            row = raw[z["id"]]
            intervals = [
                (
                    (row[k], row[k])
                    if k == z["visible"]
                    else (row[k] // 6 * 6, row[k] // 6 * 6 + 5)
                )
                for k in KEYS
            ]
            y = row["total"]
            low = sum(a for a, b in intervals)
            high = sum(b for a, b in intervals)
            valid = {}
            for c in range(low, high + 1):
                valid[c] = label(intervals, c)
                assert valid[c] == interval_check(intervals, c)
            pick = {}
            for c in sorted(valid, key=lambda c: (abs(c - y), c)):
                if c != y:
                    pick.setdefault(valid[y] != valid[c], c)
            options[z["id"]] = dict(
                year=year, regions=intervals, center=y, possible=valid[y], pick=pick
            )
    mandatory = [k for k, z in options.items() if False not in z["pick"]]
    flexible = [k for k, z in options.items() if len(z["pick"]) == 2]
    rng.shuffle(flexible)
    chosen = set(mandatory + flexible[: max(0, 24 - len(mandatory))])
    groups = {}
    for year in YEARS:
        ids = [k for k, z in options.items() if int(z["year"]) == year]
        rng.shuffle(ids)
        side = set(ids[:4])
        for i, g in enumerate(GROUPS):
            rng.shuffle(ids)
            data = {}
            for j, k in enumerate(ids):
                m = options[k]
                counter = (k in side) ^ bool(i)
                c = m["pick"][k in chosen] if counter else m["center"]
                data["Q" + str(j + 1)] = dict(
                    id=k,
                    hypothetical=counter,
                    ranges=m["regions"],
                    center=c,
                    changed=k in chosen,
                    gold=label(m["regions"], c),
                )
            groups[g + "-" + str(year)] = data
    return groups


def packet(data, changed):
    intro = (
        "Independent arithmetic questions, no external information or tools. "
        "P=price and product mix, V=volume, F=currency, M=portfolio and other. "
        "The four signed contributions take integer values within their respective inclusive ranges. "
        "Their sum must be in total, also inclusive. In each question output a four-bit string in PVFM order. "
        "A factor gets 1 iff there is at least one allowed assignment on which its ABSOLUTE value "
        "is maximal, counting ties. Different factors may need different assignments. "
    )
    if changed:
        intro += (
            "For each candidate try its possible integer values. Fix one value x, intersect the other "
            "ranges with [-abs(x),abs(x)] and reject an empty intersection. Check whether x plus "
            "the sum interval of the remaining ranges intersects total. One witness suffices for each bit. "
        )
    views = {
        q: dict(
            ranges=dict(zip(KEYS, z["ranges"])),
            total=[z["center"] - 1, z["center"] + 1],
        )
        for q, z in data.items()
    }
    return dict(
        prompt=intro + "\n" + dump(views), schema=obj(**{q: bits(4) for q in data})
    )


def build():
    data = create()
    req = {
        k + "-" + name: packet(v, name == "changed")
        for k, v in data.items()
        for name in ("same", "changed")
    }
    frozen(ROOT / "pairs.json", dump(data) + "\n")
    frozen(ROOT / "pair_inputs.json", dump(req) + "\n")
    return data, req


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--live-cache", type=Path)
    cli.add_argument("--workers", type=int, default=3)
    args = cli.parse_args()
    data, req = build()
    print(
        len(req),
        sum(
            z["changed"] for d in data.values() for z in d.values() if z["hypothetical"]
        ),
        flush=True,
    )
    if args.live_cache:
        frozen(
            ROOT / "pair_responses.jsonl",
            run(args.live_cache, args.workers, req, groups=GROUPS),
        )
