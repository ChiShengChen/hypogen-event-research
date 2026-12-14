"""One-query selection with all possible observations integrated out."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from hashlib import sha256
from pathlib import Path
from math import floor
from random import Random
from statistics import mean
from research.sector_sets import (
    ROOT,
    panel,
    clues,
    MODELS,
    ev,
    digest,
    request,
    write_once,
)
from research.statement_evaluation import write_csv
from research.identification_audit import paired

DIR = ROOT / "query"
OPTIONS = "ABCD"
PROMPT = """For each independent case there are six equally likely hidden business mechanisms. They agree on revenue and profit. You may request just one of four equally costly disclosures A, B, C or D. Each list gives the reported discrete reading under each of the six mechanisms in order. If you choose a disclosure, all mechanisms matching the observed reading survive. Choose a disclosure minimizing the expected NUMBER of surviving mechanisms, averaged across all six possible truths. Any optimum is acceptable. """
ARMS = dict(
    direct=PROMPT + "Choose directly.",
    formula=PROMPT
    + "For each disclosure group identical readings. A group of size n is seen with probability n/6 and leaves n possibilities. Minimize the sum of squared group sizes.",
)
SCHEMA = ev._object(
    **{f"T{i}": dict(type="string", enum=list(OPTIONS)) for i in range(4)}
)


def items():
    rng = Random(121418)
    result = []
    for tasks, _ in panel():
        task = tasks["missing"]
        obs = []
        for m in task["candidates"]:
            v = clues(m, task["lambda"])
            obs.append(
                dict(
                    X=floor(v["X"] / 3),
                    Y=floor((v["Y"] - 100) / 1.5),
                    Q=floor(m["Q"] / 20),
                    F=floor(m["F"] / 8),
                )
            )
        fields = list("XYQF")
        rng.shuffle(fields)
        result.append(
            (
                {a: [r[k] for r in obs] for a, k in zip(OPTIONS, fields, strict=True)},
                dict(zip(OPTIONS, fields, strict=True)),
            )
        )
    return result


def freeze(limit=0, workers=1):
    data = items()
    batches = [{f"T{i}": data[b * 4 + i][0] for i in range(4)} for b in range(4)]
    plan = dict(
        code=sha256(Path(__file__).read_bytes()).hexdigest(),
        spec=(ROOT / "QUERY.md").read_text(),
        batches=batches,
        fields=[item[1] for item in data],
        models=MODELS,
        instructions=ARMS,
        suffix=ev.SUFFIX,
        schema=SCHEMA,
    )
    write_once(DIR / "plan.json", plan)
    store = ev.Store(DIR, max_calls=limit)
    jobs = [(name, arm, b) for name in MODELS for arm in ARMS for b in range(4)]
    Random(121419).shuffle(jobs)

    def one(job):
        name, arm, b = job
        key = f"{name}-{arm}-{b}"
        return key, request(store, key, MODELS[name], ARMS[arm], batches[b], SCHEMA)

    answers = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for f in as_completed([pool.submit(one, j) for j in jobs]):
            key, a = f.result()
            answers[key] = a
            if limit:
                print(len(answers), key, flush=True)
    answers = dict(sorted(answers.items()))
    write_once(DIR / "answers.json", answers)
    write_once(DIR / "seal.json", dict(plan=digest(plan), answers=digest(answers)))
    return answers


def utility(values):
    sizes = Counter(values).values()
    return sum(v * v for v in sizes) / 6, sum(v == 1 for v in sizes) / 6


def evaluate(raw):
    rows = []
    informative = unique = 0
    changes = []
    for i, (obs, labels) in enumerate(items()):
        loss = {a: utility(vals)[0] for a, vals in obs.items()}
        single = {a: utility(vals)[1] for a, vals in obs.items()}
        opt = min(loss, key=lambda a: (loss[a], -single[a]))
        best = loss[opt]
        informative += max(loss.values()) > best
        unique += sum(l == best for l in loss.values()) == 1

        def add(model, arm, a):
            choices = [a] if a else list(OPTIONS)
            e = mean(loss[k] for k in choices)
            rows.append(
                dict(
                    case=i,
                    model=model,
                    arm=arm,
                    disclosure=labels[a] if a else "uniform",
                    expected=e,
                    regret=e - best,
                    optimal=mean(int(loss[k] == best) for k in choices),
                    singleton=mean(single[k] for k in choices),
                )
            )

        add("rule", "uniform", None)
        add("rule", "optimal", opt)
        for a, f in labels.items():
            add("rule", f, a)
        diffs = []
        for model in MODELS:
            chosen = {}
            for arm in ARMS:
                a = raw[f"{model}-{arm}-{i//4}"][f"T{i%4}"]
                if a not in obs:
                    raise ValueError("invalid query")
                add(model, arm, a)
                chosen[arm] = loss[a]
            diffs.append(chosen["formula"] - chosen["direct"])
        changes.append(mean(diffs))
    scores = []
    for model in ["GPT", *MODELS, "rule"]:
        for arm in (
            ["uniform", "X", "Y", "Q", "F", "optimal"] if model == "rule" else ARMS
        ):
            subset = [
                r
                for r in rows
                if r["arm"] == arm
                and (r["model"] in MODELS if model == "GPT" else r["model"] == model)
            ]
            scores.append(
                dict(
                    model=model,
                    arm=arm,
                    n=len(subset),
                    **{
                        k: mean(r[k] for r in subset)
                        for k in ["expected", "regret", "optimal", "singleton"]
                    },
                )
            )
    write_csv(DIR / "choices.csv", rows)
    write_csv(DIR / "scores.csv", scores)
    write_once(
        DIR / "statistics.json",
        dict(
            informative=informative, unique=unique, paired=paired(changes, "one_query")
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--max-calls", type=int, default=0)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    evaluate(freeze(a.max_calls, a.workers))
