"""Join outcomes only after frozen calls and ratings. One observation per company-year."""
from collections import Counter
from itertools import product
import json
from statistics import mean

from .records import read
from .design import HERE, ROOT, ARMS, ISSUERS, events, save
from .judge import DIMS, judge, load, validate
from .blind import masked


def outcomes():
    obs = {}
    for year in (2024, 2025):
        base = json.loads((ROOT / f"benchmarks/airline_inputs_{year}.json").read_text())
        results = json.loads((ROOT / f"benchmarks/airline_outcomes_{year}.json").read_text())
        for r in base[:6]:
            actual, = [a for a in results if a["issuer"] == r["issuer"] and a["year"] == year]
            assert actual["source"]["reported"] > r["cutoff"]
            def direction(k):
                change = actual["actual"][k] - r["q2_prior"][k]
                return "up" if change > 0 else "down" if change < 0 else "flat"
            obs[f'{year}-{r["issuer"]}'] = dict(revenue=direction("total"), operating_income=direction("op"))
    return obs


def cluster_interval(pairs):
    # Enumerate all ordered bootstrap resamples of six issuers with replacement.
    values = [mean(pairs[f"{y}-{i}"] for y in (2024, 2025)) for i in ISSUERS]
    draws = sorted(sum(b) / 6 for b in product(values, repeat=6))
    return [round(draws[int(len(draws) * q)], 3) for q in (.025, .975)]


def frontier(stats, cost="tokens"):
    return [a for a, p in stats.items() if not any(
        x[cost] <= p[cost] and x["quality"] >= p["quality"] and
        (x[cost] < p[cost] or x["quality"] > p["quality"]) for x in stats.values())]


def report():
    actual = outcomes()
    rows, references, translations = {}, set(), {}
    repeated = Counter()
    stage_costs = {a: Counter() for a in ARMS}
    for case, event in events():
        baseline = load(case, "v6")
        for arm in ("v5", "v7", "random"):
            comparison = load(case, arm)
            if comparison["trace"] == baseline["trace"]:
                repeated[arm] += 1
            if arm == "random":
                for side, info in baseline["audit"]["stance_evidence"].items():
                    assert len(info["included"]) == len(comparison["audit"]["stance_evidence"][side]["included"])

        orders = [judge(case, event, reverse) for reverse in (False, True)]
        packet, key, draft_key = masked(case, event)
        independent = validate(packet, read(HERE / "independent" / f"{case}.json"))
        third = {a: independent[label] for label, group in key.items() for a in group}
        rows[case] = {}
        translations[case] = dict(final=key, drafts=draft_key)
        for arm in ARMS:
            result = load(case, arm)
            assert not result["audit"]["errors"]
            calls = [read(HERE / "calls" / (k + ".json")) for k in result["trace"]]
            references.update(result["trace"])
            for call in calls:
                stage_costs[arm][call["stage"]] += call["usage"]["input_tokens"] + call["usage"]["output_tokens"]

            usage = result["usage"]
            for k, v in usage.items():
                assert sum(r["usage"][k] for r in calls) == v
            tokens = usage["input_tokens"] + usage["output_tokens"]
            follow = sum(r["usage"]["input_tokens"] + r["usage"]["output_tokens"]
                         for r in calls if r["stage"] == "SupplyBatch")
            scores = {d: mean(v[arm][d] for v in orders) for d in DIMS}
            checked = {}
            for field in actual[case]:
                a, b = [v[arm][field] for v in orders]
                if a == b and a != "missing":
                    checked[field] = a == actual[case][field]
            rows[case][arm] = dict(quality=sum(scores.values()), dimensions=scores,
                alternate=sum(third[arm][d] for d in DIMS), draft_score=sum(independent[draft_key[arm]][d] for d in DIMS), cards=len(result["cards"]),
                tokens=tokens, without_questions=tokens-follow, uncached=tokens-usage["cached_input_tokens"],
                checked=checked, **usage)
    stats = {}
    for arm in ARMS:
        data = [r[arm] for r in rows.values()]
        numeric = ("tokens","without_questions","uncached","input_tokens","output_tokens","cached_input_tokens","cards")
        sums = {k: sum(r[k] for r in data) for k in numeric}
        differences = {k: v[arm]["quality"] - v["off"]["quality"] for k, v in rows.items()}
        draft_diff = {k: v[arm]["draft_score"] - v["off"]["draft_score"] for k, v in rows.items()}
        checks = [b for r in data for b in r["checked"].values()]
        assert sums["tokens"] == sum(stage_costs[arm].values())
        stats[arm] = dict(**sums, stage_costs=stage_costs[arm],
                          draft_cluster95=cluster_interval(draft_diff), draft_difference=mean(draft_diff.values()), quality=mean(r["quality"] for r in data),
                          alternate=mean(r["alternate"] for r in data), draft_score=mean(r["draft_score"] for r in data),
                          dimensions={d: mean(r["dimensions"][d] for r in data) for d in DIMS},
                          base_hits=sum(checks), base_explicit=len(checks),
                          paired_difference=mean(differences.values()), cluster95=cluster_interval(differences))
    for metrics in stats.values():
        metrics["saving"] = 1 - metrics["tokens"] / stats["off"]["tokens"]
        metrics["target"] = metrics["saving"] >= .30 and metrics["paired_difference"] >= 0
    assert len(rows) == 12
    return dict(stats=stats, identical_traces_to_v6=dict(repeated), unique_generation_requests=len(references),
                frontier=frontier(stats), core_frontier=frontier(stats, "without_questions"),
                cases=rows, key=translations, actual=actual)


if __name__ == "__main__":
    save(HERE / "results.json", report())
