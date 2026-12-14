"""Exploratory follow-up. Reuse identical disclosures and measure new answers."""

from research.prior_probe import (
    ROOT,
    ARMS,
    CUES,
    MODEL,
    KEYS,
    bit,
    request,
    ev,
    PROMPTS,
    schema_for,
    digest,
    write_once,
)
from research.prior_score import (
    panel,
    assess,
    read,
    partition,
    policies,
    verify,
    save,
    groups,
    evaluate,
    intervals,
)
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import re
from statistics import mean


def pick(plan, prior):
    # One committed table for all initial assessments, before materializing
    # the additional yes/no answers. No case labels are passed here.
    result = {}
    for idx, i in enumerate(plan["order"]):
        b, j = divmod(idx, 7)
        for c in CUES:
            first = prior[f"initial-{c}-{b}"][f"T{j}"]
            _, opt = partition(plan["tasks"][i], first["top"])
            result[c + "-" + i] = policies(opt)["falsify"]
    return result


def prepare():
    cases = {c["id"]: c for c in panel()}
    plan, prior, _ = verify(cases, "question")
    choices = pick(plan, prior)
    return dict(
        algorithm_sha=sha256(Path(__file__).read_bytes()).hexdigest(),
        spec=sha256((ROOT / "RULE.md").read_bytes()).hexdigest(),
        inputs=digest(prior),
        choices=choices,
        model=MODEL,
    )


def follow():
    cases = {c["id"]: c for c in panel()}
    plan, prev, mapping = verify(cases)
    frozen = read("rule_plan.json")
    assert frozen == prepare()
    extra = {}
    mapped = {}
    for idx, i in enumerate(plan["order"]):
        b, j = divmod(idx, 7)
        key = f"T{j}"
        for c in CUES:
            letter = frozen["choices"][c + "-" + i]
            name = f"rule-{c}-{b}"
            for arm in ARMS:
                if prev[f"{arm}-{c}-{b}"][key] == letter:
                    mapped[i, c] = mapping[f"{arm}-{c}-{i}"]
                    break
            else:
                task = plan["tasks"][i]
                first = prev[f"initial-{c}-{b}"][key]
                item = task["bridge"].copy()
                if c != "none":
                    item["analyst_tip"] = c
                q = task["menu"][letter]
                y = cases[i]["y"]
                a = bit(q, y["P"], y["M"], max(abs(y["V"]), abs(y["F"])))
                extra.setdefault(name, {})[key] = dict(
                    item, first=first, disclosure=q, answer=bool(a)
                )
                mapped[i, c] = (name, key)
    return extra, mapped, prev


def run(limit, workers):
    jobs, where, prev = follow()
    store = ev.Store(ROOT, max_calls=limit)

    def update(name):
        data = jobs[name]
        pred = request(
            store, name, MODEL, PROMPTS["update"], data, schema_for("update", data)
        )
        assert set(pred) == set(data)
        for v in pred.values():
            assert (
                v["top"] in list(KEYS)
                and 0 <= v["Confidence"] <= 100
                and re.fullmatch("[01]{4}", v["feasible"])
            )
        print(name, flush=True)
        return name, pred

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = dict(pool.map(update, sorted(jobs)))
    write_once(
        ROOT / "rule_update_seal.json",
        dict(
            plan=digest(read("rule_plan.json")),
            requests=digest(jobs),
            answers=digest(results),
            batches=len(results),
        ),
    )
    prev.update(results)
    prior, actions, _ = evaluate()
    observed = []
    for r in actions:
        if r["method"] != "falsify":
            continue
        name, k = where[r["id"], r["cue"]]
        p = assess(prev[name][k], r["actual"], r["post"])
        observed.append(
            dict(
                r,
                **p,
                receipt=name,
                item=k,
                new=int(name in jobs),
                rescued=int(not r["initial_hit"] and p["hit"]),
                harmed=int(r["initial_hit"] and not p["hit"]),
            )
        )
    save("rule_updates", observed)
    summary = []
    for group, s in groups(observed).items():
        summary.append(
            dict(
                group=group,
                n=len(s),
                **{
                    k: sum(r[k] for r in s)
                    for k in (
                        "new",
                        "initial_hit",
                        "refuted",
                        "hit",
                        "rescued",
                        "harmed",
                        "exact",
                        "omitted",
                        "impossible",
                    )
                },
                confidence=mean(r["confidence"] for r in s),
            )
        )
    save("rule_updates_summary", summary)
    for ref in ARMS:
        compare = [
            dict(r, method="ordinary") for r in actions if r["method"] == ref
        ] + [dict(r, method="challenge") for r in observed]
        save("falsify_minus_" + ref, intervals(prior, compare)[2:])


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--plan", action="store_true")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    if a.plan:
        write_once(ROOT / "rule_plan.json", prepare())
    else:
        run(a.limit, a.workers)
