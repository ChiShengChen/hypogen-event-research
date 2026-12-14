"""Compare selection on archived scenarios and information acquisition in known worlds."""

import csv
from decimal import Decimal
from itertools import combinations, permutations, product
import json
from math import factorial
from pathlib import Path
from statistics import mean

from research_app.hypothesis_shortlist import MAX_SELECTED
from research_app.objective import select
from research_app.joint_session import card_quality, initial_plan
from research_app.joint import Optimizer, Plan, moments, ANSWERS
from research.joint_sets.benchmark import generate, evaluate

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = "docs/experiments/statement-scenarios/"
SEED = 20261216


def read(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(name, rows):
    with (HERE / name).open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def legacy(cards):
    return select(cards, cards[0]["target"])["selected_ids"]


def historical_card(r):
    """Only the archived candidate is visible. No fiscal outcomes or event labels."""
    key = r["stance"] + r["path"]
    prob = int(r["p_high"])
    condition = {"bear": "below", "base": "within", "bull": "above"}[r["stance"]]
    card = dict(
        id=key,
        root_id=key,
        target=r["event"].split("-")[0],
        stance=r["stance"],
        evidence_ids=[r["citation"]],
        condition=r["condition"],
        mechanism=r["mechanism"],
        baseline=r["quote"],
        financial_effect=r["axis"],
        public_check=r["follow_up"],
        prediction=f"Revenue {condition} band. P({r['test']} | path) = {prob}%.",
        invalidation=f"Revenue outside the {condition} scenario.",
    )
    card["quality"] = card_quality(card)
    assert card["quality"] == 1 and r["citation"]
    return card


def static_choices(cards):
    first = {}
    for c in cards:
        first.setdefault(c["stance"], c["id"])
    model = Optimizer(initial_plan(cards), cards)
    return dict(
        v12=[c["id"] for c in cards[:MAX_SELECTED]],
        review=legacy(cards),
        quota=list(first.values()),
        joint=model.best(moments(model.prior))["selected_ids"],
    )


def outcome(actual, paths):
    revenue = Decimal(actual["revenue_m"])
    stance = (
        "bull"
        if revenue > Decimal(actual["guide_high_m"])
        else "bear" if revenue < Decimal(actual["guide_low_m"]) else "base"
    )
    assert len({(r["axis"], r["test"]) for r in paths}) == 1
    if paths[0]["axis"] == "operating_income":
        above = Decimal(actual["op_income_m"]) > 0
    else:
        assert paths[0]["axis"] == "gross_margin"
        threshold = (Decimal(actual["margin_low"]) + Decimal(actual["margin_high"])) / 2
        assert threshold * 100 == Decimal(paths[0]["test"].split()[-1].rstrip("%"))
        above = Decimal(actual["gross_profit_m"]) > revenue * threshold
    correct = {
        r["stance"] + r["path"]
        for r in paths
        if r["stance"] == stance
        and int(r["p_high"]) != 50
        and (int(r["p_high"]) > 50) == above
    }
    return stance, above, correct


def history():
    events = {
        r["event"]: r for r in read(DATA + "events.csv") if r["method"] == "paired"
    }
    paths = [
        r
        for r in read(DATA + "paths.csv")
        if r["method"] == "paired" and r["stance"] != "wait"
    ]
    actuals = {
        r["case"]: r
        for tag in ["residual", "turns"]
        for r in read(f"benchmarks/earnings_{tag}_cases.csv")
    }
    assert (
        set(events) == set(actuals)
        and len(events) == 18
        and len(paths) == 108
        and MAX_SELECTED == 3
    )
    per_event = []
    for key, e in events.items():
        pool = [r for r in paths if r["event"] == key]
        cards = [historical_card(r) for r in pool]
        stance = {c["id"]: c["stance"] for c in cards}
        assert len(stance) == len(cards) == 6
        # Preserve archive order, then average over every common input permutation.
        choices = [static_choices(list(order)) for order in permutations(cards)]
        actual, high, compatible = outcome(actuals[key], pool)
        assert actual == e["stance"] and e["status"] == "resolved"
        row = dict(
            event=key,
            issuer=e["issuer"],
            actual=actual,
            secondary_high=int(high),
            compatible=" ".join(sorted(compatible)),
            possible=int(bool(compatible)),
        )

        def score(s):
            stances = {stance[i] for i in s}
            hits = len(set(s) & compatible)
            return dict(
                n=len(s),
                stances=len(stances),
                revenue=int(actual in stances),
                both=int(hits > 0),
                hits=hits,
            )

        for name, ids in choices[0].items():
            row[name + "_ids"] = " ".join(ids)
            all_scores = [score(choice[name]) for choice in choices]
            for metric, value in all_scores[0].items():
                row[name + "_" + metric] = value
                row[name + "_perm_" + metric] = mean(x[metric] for x in all_scores)
        per_event.append(row)
    methods = list(choices[0])
    report = dict(
        n=len(events),
        candidates=len(paths),
        issuers=len({r["issuer"] for r in per_event}),
        orders=factorial(6),
        attainable=sum(r["possible"] for r in per_event),
    )
    for tag in ["", "perm_"]:
        table = {}
        for name in methods:
            table[name] = {
                m: round(sum(r[name + "_" + tag + m] for r in per_event), 6)
                for m in ("n", "stances", "revenue", "both", "hits")
            }
        for m in ("revenue", "both"):
            delta = [r["joint_" + tag + m] - r["review_" + tag + m] for r in per_event]
            table[m + "_joint_vs_review_WTL"] = [
                sum(x > 1e-9 for x in delta),
                sum(abs(x) <= 1e-9 for x in delta),
                sum(x < -1e-9 for x in delta),
            ]
        report["order_average" if tag else "archive"] = table
    # Preserve all years of an issuer in the same sign flip.
    by_issuer = {
        i: sum(
            row["joint_both"] - row["review_both"]
            for row in per_event
            if row["issuer"] == i
        )
        for i in sorted({row["issuer"] for row in per_event})
    }
    distribution = [
        sum(x * d for x, d in zip(signs, by_issuer.values()))
        for signs in product((-1, 1), repeat=len(by_issuer))
    ]
    report["archive"]["both_delta_by_issuer"] = by_issuer
    report["archive"]["issuer_two_sided_sign_flip_p"] = mean(
        abs(v) >= abs(sum(by_issuer.values())) for v in distribution
    )
    write("events.csv", per_event)
    return report


def shared_cards(source):
    # Give both versions the same count of populated fields. These are fixtures.
    fields = (
        "condition",
        "mechanism",
        "prediction",
        "invalidation",
        "baseline",
        "financial_effect",
        "public_check",
    )
    cards = []
    for c in source.cards:
        filled = {k: k for k in fields[: round(7 * c["quality"])]}
        card = dict(c, root_id=c["id"], target="fixture", **filled)
        card["quality"] = card_quality(card)
        cards.append(card)
    return cards


def alternative(truth, mode):
    """Neutral, or match every true marginal while dropping / reversing association."""
    m = moments(truth.prior)
    prob = {k: m[1 << i] for i, k in enumerate(truth.ids)}
    edges = []
    prior = prob.copy()
    if mode == "neutral":
        prior = dict.fromkeys(prob, 0.5)
    elif mode == "flipped":
        # The generator gives each child at most one parent. For each inverted
        # odds ratio solve for its intercept, leaving the child marginal fixed.
        assert len({e.child for e in truth.plan.edges}) == len(truth.plan.edges)
        for e in truth.plan.edges:
            ratio = 1 / e.odds_ratio
            edges.append(e.model_copy(update=dict(odds_ratio=ratio)))
            parent = prob[e.parent]
            lo, hi = 0.0, 1.0
            for _ in range(60):
                x = (lo + hi) / 2
                marginal = (1 - parent) * x + parent * ratio * x / (1 - x + ratio * x)
                if marginal < prob[e.child]:
                    lo = x
                else:
                    hi = x
            prior[e.child] = (lo + hi) / 2
    else:
        assert mode == "marginal"
    checks = [q.model_copy(update=dict(prior=prior[q.id])) for q in truth.q]
    model = Optimizer(
        Plan.model_validate(
            {**truth.plan.model_dump(), "instruments": checks, "edges": edges}
        ),
        truth.cards,
    )
    if mode != "neutral":
        after = moments(model.prior)
        assert all(abs(after[1 << i] - m[1 << i]) < 1e-10 for i in range(len(checks)))
    return model


METRICS = ("net", "true", "false", "any", "questions", "cost")


def fixed_questions(model):
    """Commit to at most two affordable checks using the assumed model only."""

    def value(belief, order):
        if not order:
            return model.best(belief)["utility"]
        i = order[0]
        return (
            sum(p * value(b, order[1:]) for _, p, b in model.branches(belief, i))
            - model.q[i].cost
        )

    start = moments(model.prior)
    best = value(start, ())
    chosen = ()
    for k in (1, 2):
        for order in combinations(range(len(model.ids)), k):
            if sum(model.q[i].cost for i in order) > model.plan.budget + 1e-12:
                continue
            score = value(start, order)
            if score > best + 1e-12:
                best, chosen = score, order
    return chosen


def assess(truth, model, horizon, selected=None, fixed=None):
    """Compute expected realized returns independently by summing all worlds and answer paths."""
    assert truth.ids == model.ids
    cfg = truth.plan

    def terminal(ids, masses):
        assert len(ids) <= cfg.size
        chosen = [truth.ids.index(k) for k in ids]
        net = hits = any_hit = 0.0
        for world, p in enumerate(masses):
            active = [truth.cards[j] for j in chosen if world & (1 << j)]
            # Each fixture has one citation, so Jaccard reduces to equality.
            redundant = sum(
                a["evidence_ids"] == b["evidence_ids"]
                for a, b in combinations(active, 2)
            )
            payoff = (
                sum(c["quality"] for c in active)
                - cfg.false_cost * (len(ids) - len(active))
                - cfg.read_cost * len(ids)
                + cfg.coverage * bool(active)
                + cfg.diversity * len({c["stance"] for c in active})
                - cfg.redundancy * redundant
            )
            net += p * payoff
            hits += p * len(active)
            any_hit += p * bool(active)
        return dict(
            net=net,
            true=hits,
            false=len(ids) - hits,
            any=any_hit,
            questions=0.0,
            cost=0.0,
        )

    def walk(belief, masses, unused, budget, depth):
        if depth == 0:
            return terminal(model.best(belief)["selected_ids"], masses)
        if fixed is not None:
            i = fixed[-depth]
        else:
            policy = model.policy(belief, unused, budget, depth)
            if policy["action"] == "stop":
                return terminal(policy["stop"]["selected_ids"], masses)
            i = truth.ids.index(policy["next_id"])
        q = truth.q[i]
        assert i in unused and q.cost <= budget + 1e-12
        result = dict.fromkeys(METRICS, 0.0)
        result.update(net=-q.cost, questions=1.0, cost=q.cost)
        total = 0.0
        children = {a: b for a, _, b in model.branches(belief, i)}
        for answer in ANSWERS:
            weights = []
            for world, p in enumerate(masses):
                agrees = (answer == "support") == bool(world & (1 << i))
                likelihood = (
                    1 - q.availability
                    if answer == "unknown"
                    else q.availability
                    * (q.reliability if agrees else 1 - q.reliability)
                )
                weights.append(p * likelihood)
            prob = sum(weights)
            if not prob:
                continue
            total += prob
            child = walk(
                children[answer],
                [w / prob for w in weights],
                tuple(j for j in unused if j != i),
                max(0.0, budget - q.cost),
                depth - 1,
            )
            for key in METRICS:
                result[key] += prob * child[key]
        assert abs(total - 1) < 1e-10
        return result

    if selected is not None:
        return terminal(selected, truth.prior)
    return walk(
        moments(model.prior),
        truth.prior,
        tuple(range(len(truth.ids))),
        cfg.budget,
        horizon,
    )


def simulation():
    rows = []
    for number, kind, source in generate(SEED):
        cards = shared_cards(source)
        truth = Optimizer(source.plan.model_copy(update=dict(size=MAX_SELECTED)), cards)
        neutral = alternative(truth, "neutral")
        marginal = alternative(truth, "marginal")
        flipped = alternative(truth, "flipped")
        preset = fixed_questions(neutral)
        policies = dict(
            v12=assess(truth, truth, 0, truth.ids[:MAX_SELECTED]),
            review=assess(truth, truth, 0, legacy(cards)),
            neutral_stop=assess(truth, neutral, 0),
            neutral_fixed=assess(truth, neutral, len(preset), fixed=preset),
            neutral_ask=assess(truth, neutral, 2),
            marginal_stop=assess(truth, marginal, 0),
            marginal_ask=assess(truth, marginal, 2),
            graph_stop=assess(truth, truth, 0),
            graph_ask=assess(truth, truth, 2),
            flipped_ask=assess(truth, flipped, 2),
        )
        reference = evaluate(truth)
        fixed = fixed_questions(truth)
        assert (
            abs(
                assess(truth, truth, len(fixed), fixed=fixed)["net"]
                - reference["fixed"]
            )
            < 1e-9
        )
        for arm, metric in [("graph_stop", "stop"), ("graph_ask", "adaptive")]:
            assert abs(policies[arm]["net"] - reference[metric]) < 1e-9
        assert (
            abs(policies["graph_ask"]["questions"] - reference["adaptive_questions"])
            < 1e-9
        )
        assert all(x["net"] <= reference["adaptive"] + 1e-9 for x in policies.values())
        if kind in ("uninformative", "expensive"):
            assert all(x["questions"] == 0 for x in policies.values())
        if kind == "independent":
            assert (
                abs(policies["graph_ask"]["net"] - policies["flipped_ask"]["net"])
                < 1e-9
            )
        row = dict(case=number, network=kind)
        for name, metrics in policies.items():
            for k, v in metrics.items():
                row[name + "_" + k] = round(v, 9)
        for k in ("fixed", "fixed_questions", "greedy", "greedy_questions"):
            row[k] = round(reference[k], 9)
        rows.append(row)
    write("networks.csv", rows)
    report = {}
    for kind in ["all", "independent", "linked", "uninformative", "expensive"]:
        group = [r for r in rows if kind == "all" or r["network"] == kind]
        table = {k: round(mean(r[k] for r in group), 8) for k in list(rows[0])[2:]}
        table["n"] = len(group)
        for a, b in [
            ("neutral_stop", "review"),
            ("neutral_ask", "neutral_stop"),
            ("neutral_ask", "review"),
            ("neutral_ask", "neutral_fixed"),
            ("graph_ask", "graph_stop"),
            ("graph_ask", "marginal_ask"),
            ("flipped_ask", "marginal_ask"),
            ("graph_ask", "fixed"),
        ]:
            diffs = [
                r[a + "_net"] - r[b if b == "fixed" else b + "_net"] for r in group
            ]
            table[a + "_vs_" + b + "_WTL"] = [
                sum(x > 1e-8 for x in diffs),
                sum(abs(x) <= 1e-8 for x in diffs),
                sum(x < -1e-8 for x in diffs),
            ]
        report[kind] = table
    return report


if __name__ == "__main__":
    result = dict(seed=SEED, history=history(), simulation=simulation())
    (HERE / "summary.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print("Wrote events.csv, networks.csv and summary.json")
