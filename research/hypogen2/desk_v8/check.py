import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path


def verify(src, results):
    a = json.loads((src / "results.json").read_text())
    b = json.loads((results / "results.json").read_text())
    assert a == b
    buckets = defaultdict(list)
    count = Counter()
    for x in b["cases"]:
        old, new = x["control"], x["v8"]
        if new[3] is None:
            assert new[1] == old[1]
        if x["actual"] is None:
            continue
        count["overlap_" + x["g"]] += new[3] is not None
        buckets[x["code"]].append(abs(old[1] - x["actual"]) - abs(new[1] - x["actual"]))
    assert count["overlap_C"] == 0 and count["overlap_D"] == 278
    assert sum(len(z) for z in buckets.values()) == 396
    values = [(sum(v), len(v)) for v in buckets.values()]
    rng = random.Random(20261220)
    draws = []
    for _ in range(4000):
        sample = rng.choices(values, k=len(values))
        draws.append(sum(z[0] for z in sample) / sum(z[1] for z in sample))
    draws.sort()
    print(
        "Matched all results, issuers",
        len(buckets),
        "95% MAE reduction",
        draws[99],
        draws[3899],
    )


if __name__ == "__main__":
    verify(*(Path(p) for p in sys.argv[1:]))
