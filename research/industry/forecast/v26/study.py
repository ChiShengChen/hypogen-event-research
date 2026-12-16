"""Lock all five cohorts before scoring. Use only archived inputs, no network or model."""

import argparse
import random
from collections import defaultdict
from decimal import Decimal as D
from decimal import localcontext
from pathlib import Path
from statistics import mean

from research.industry.forecast.v24 import study as old
from research_app import active_forecast as active
from research_app import historical_sec as sec
from research_app.earnings_baseline import fmt
from research_app.enrichment import digest
from research_app.historical_estimates import proportion
from research_app.sec_quarters import Quarter, Snapshot

HERE = Path(__file__).resolve().parent
LOCK = HERE / "locked.json"
RESULTS = HERE / "results.json"


def source(panel):
    return (old.HERE if panel == "transfer" else old.OLD) / panel


def peer_counts():
    # A dated, leave-one-issuer-out base rate. No row is used before its own target filing.
    pairs = []
    for raw in old.PRIOR.values():
        book = Snapshot.model_validate(raw)
        for (_, _, _, target), states, _ in sec.pairs(book.quarters):
            pairs.append((book.cik, target.filed, states))
    return pairs


def pooled(peers, book, date):
    states = [row for cik, filed, row in peers if cik != book.cik and filed < date]
    result = {}
    for key, parents in sec.PARENTS.items():
        eligible = [r[key] for r in states if r[key] is not None and all(r[p] is True for p in parents)]
        k, n = sum(eligible), len(eligible)
        result[key] = dict(n=n, k=k, prior=proportion(k, n)[0])
    return result


def controls(result, base):
    if not result["forecast"]:
        return {}
    prob = {k: item["prior"] for k, item in result["nodes"].items()}
    amounts = {k: D(item["effects"][k]["p50"]) for k, item in result["nodes"].items()}
    certain = dict.fromkeys(prob, 1)
    full = {k: D(x) for k, x in result["full_change"].items()}
    inputs = active.baseline(base)
    return dict(
        baseline=result["forecast"]["baseline"]["eps"],
        full_carry=sec.scenarios(inputs, certain, full)["median_eps"],
        probability_only=sec.scenarios(inputs, prob, full)["median_eps"],
        magnitude_only=sec.scenarios(inputs, certain, amounts)["median_eps"],
        v26_median=result["forecast"]["median_eps"],
        v26_mean=result["forecast"]["expected_eps"],
    )


def lock():
    cases = {}
    with localcontext() as ctx:
        ctx.prec = 60
        peers = peer_counts()
        for panel in old.PANELS24:
            data = old.read(source(panel) / "inputs.json")["cases"]
            v24 = old.read(old.HERE / panel / "locked.json")
            if digest(v24["cases"]) != v24["fingerprint"] or data.keys() != v24["cases"].keys():
                raise ValueError("V24 lock or cohort mismatch")
            for ticker, raw in data.items():
                prior = v24["cases"][ticker]
                book = Snapshot.model_validate(raw)
                event = book.quarters[-1]
                if (
                    ticker != book.issuer
                    or digest(raw) != prior["snapshot"]
                    or prior["cutoff"] != event.published.isoformat()
                ):
                    raise ValueError("Changed issuer, cutoff or input")
                result = sec.estimate(sec.FilingInput(kind="sec", snapshot=book), event.published)
                base = Quarter.model_validate(result["anchor"])
                models = controls(result, base)
                models["v24"] = prior["models"]["v24"]["eps"]
                nodes = {
                    key: {k: item[k] for k in ("n", "k", "prior", "wilson95", "effects")}
                    for key, item in result["nodes"].items()
                }
                cases[panel + "/" + ticker] = dict(
                    panel=panel,
                    issuer=ticker,
                    cik=book.cik,
                    as_of=prior["cutoff"],
                    input_sha256=digest(raw),
                    trace=digest(result),
                    nodes=nodes,
                    peers=pooled(peers, book, event.filed),
                    models=models,
                    gaps=result["gaps"],
                    v24_queries=prior["models"]["v24"]["queries"],
                )
    if len(cases) != 97:
        raise ValueError("Expected all 97 cases")
    return dict(fingerprint=digest(cases), cases=cases)


def paired(differences):
    groups = defaultdict(list)
    for issuer, delta in differences:
        groups[issuer].append(delta)
    clusters = [(float(sum(g)), len(g)) for g in groups.values()]
    rng = random.Random(26)
    samples = []
    for _ in range(10000):
        sums, counts = zip(*rng.choices(clusters, k=len(clusters)))
        samples.append(sum(sums) / sum(counts))
    samples.sort()
    return dict(
        n=len(differences),
        issuers=len(groups),
        delta=fmt(mean(d for _, d in differences)),
        ci95=[round(samples[i], 8) for i in (249, 9749)],
    )


def summary(rows, *, intervals=False):
    complete = [r for r in rows if "v26_median" in r["errors"]]
    eps = {k: fmt(mean(D(r["errors"][k]) for r in complete)) for k in complete[0]["errors"]}
    nodes = {}
    for key in sec.PARENTS:
        scored = [(r["cik"], r["nodes"][key]) for r in rows if r["nodes"][key]["brier"] is not None]
        scores = {
            name: fmt(mean(D(node[name]) for _, node in scored))
            for name in ("brier", "always", "half", "peers")
        }
        if intervals:
            scores["vs_peers"] = paired([(c, D(n["brier"]) - D(n["peers"])) for c, n in scored])
        nodes[key] = dict(n=len(scored), k=sum(n["continued"] for _, n in scored), **scores)
    result = dict(
        n=len(rows),
        issuers=len({r["cik"] for r in rows}),
        complete=len(complete),
        nodes=nodes,
        mae=eps,
        v24_queries=sum(r["v24_queries"] for r in complete),
        v26_queries=len(complete) * 3,
    )
    if intervals:
        result["vs"] = {
            k: paired([(r["cik"], D(r["errors"]["v26_median"]) - D(r["errors"][k])) for r in complete])
            for k in ("v24", "full_carry", "probability_only", "magnitude_only")
        }
    return result


def score(frozen):
    if frozen != old.read(LOCK) or digest(frozen["cases"]) != frozen["fingerprint"]:
        raise ValueError("Refusing to score changed forecasts")
    rows, hashes = {}, {}
    for panel in old.PANELS24:
        inputs = old.read(source(panel) / "inputs.json")["cases"]
        outcomes = old.read(source(panel) / "outcomes.json")
        if inputs.keys() != outcomes.keys():
            raise ValueError("Outcome cohort mismatch")
        hashes[panel] = digest(outcomes)
        for ticker, raw in inputs.items():
            key = panel + "/" + ticker
            r = frozen["cases"][key]
            req = sec.FilingInput(kind="sec", snapshot=raw)
            result = sec.estimate(req, req.snapshot.quarters[-1].published)
            if digest(result) != r["trace"]:
                raise ValueError("Forecast trace mismatch")
            target = Quarter.model_validate(outcomes[ticker])
            scored = sec.score(result, target)
            nodes = scored["nodes"]
            for k, node in nodes.items():
                if node["brier"] is not None:
                    y = int(node["continued"])
                    node.update(
                        always=str(1 - y), half="0.25", peers=fmt((D(str(r["peers"][k]["prior"])) - y) ** 2)
                    )
            errors = {k: fmt(abs(D(x) - target.eps)) for k, x in r["models"].items()}
            rows[key] = dict(
                panel=panel,
                issuer=ticker,
                cik=r["cik"],
                actual=scored["eps"],
                nodes=nodes,
                errors=errors,
                v24_queries=r["v24_queries"],
            )
    return dict(
        lock=frozen["fingerprint"],
        outcomes=hashes,
        overall=summary(list(rows.values()), intervals=True),
        panels={p: summary([r for r in rows.values() if r["panel"] == p]) for p in old.PANELS24},
        cases=rows,
    )


def run(action):
    fresh = lock()
    if action == "lock":
        if LOCK.exists() and fresh != old.read(LOCK):
            raise ValueError("Refusing to replace the lock")
        old.save(LOCK, fresh)
        print(fresh["fingerprint"], {k: r["gaps"] for k, r in fresh["cases"].items() if r["gaps"]})
        return
    result = score(fresh)
    if action == "score":
        old.save(RESULTS, result)
    elif result != old.read(RESULTS):
        raise ValueError("Changed evaluation")
    print(result["overall"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["lock", "score", "verify"])
    run(parser.parse_args().action)
