"""Post-hoc attribution on exactly the already rated sets. No imputation of unknown pair scores."""

from collections import Counter

from .design import CASES, HERE, RAW, digest, read, write
from .panels import display, run
from .score import DIMS, averages, paired


def analyze():
    stats = read(HERE / "revised.json")
    records = run()
    ratings = stats["by_judge_case"]
    traces = {}
    types = Counter()
    for case in CASES:
        row = records[case]
        before, after = row["v20"], row["economic"]
        old, new = (display(r, True) for r in (before, after))
        keep = {digest(q) for q in old} < {digest(q) for q in new}
        target = "economic" if keep else "v20"
        ratings[case]["keep_and_fill"] = ratings[case][target]
        origin = [p["path"]["kind"] for p in after["pending"] if "path" in p]
        types.update(origin)
        traces[case] = dict(
            old=[q[2] for q in old],
            new=[q[2] for q in new],
            kinds=origin,
            switched=sorted(map(digest, old)) != sorted(map(digest, new)),
            strict_superset=keep,
            audit=after["selection"],
            delta={
                d: stats["per_event"][case]["economic"][d] - stats["per_event"][case]["v20"][d] for d in DIMS
            },
        )

    def summarize(cases):
        return {dim: paired(ratings, cases, "economic", "v20", dim) for dim in DIMS}

    changed = [c for c, t in traces.items() if t["switched"]]
    additions = [c for c, t in traces.items() if t["strict_superset"]]
    swaps = [c for c in changed if c not in additions]
    return dict(
        generation=dict(
            candidates=sum(
                len(x["candidates"]) for n in (1, 2, 3) for x in read(RAW / f"a{n}.json").values()
            ),
            paths=sum(len(x["paths"]) for n in (1, 2, 3) for x in read(RAW / f"a{n}.json").values()),
            eligible_paths=sum(t["audit"]["industry_eligible"] for t in traces.values()),
            in_main_by_kind=dict(types),
            tied_cases=[k for k, t in traces.items() if t["audit"]["tied_sets"] > 1],
        ),
        groups={
            name: dict(cases=cases, changes=summarize(cases))
            for name, cases in (
                ("added", additions),
                ("swapped", swaps),
                ("unchanged", [c for c in CASES if c not in changed]),
            )
            if cases
        },
        posthoc_keep_and_fill=dict(
            scores=averages(averages(g["keep_and_fill"]) for g in ratings.values()),
            comparison=paired(ratings, CASES, "keep_and_fill", "v20", "total"),
            changed=additions,
        ),
        traces=traces,
    )


if __name__ == "__main__":
    out = analyze()
    write(HERE / "effects.json", out)
    print(out["generation"])
    print(out["posthoc_keep_and_fill"])
    for k, g in out["groups"].items():
        print(k, g["cases"], {d: round(vals["delta"], 3) for d, vals in g["changes"].items()})
