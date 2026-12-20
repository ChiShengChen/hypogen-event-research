"""Keep independent quality votes, actual losses, and response budgets distinct."""

from collections import Counter
from statistics import mean, median

from research.hypogen2.reasoning_r2.packets import count
from research.hypogen2.reasoning_r2.score import effect, signs
from research.hypogen2.reasoning_r2.sources import digest, read
from research.hypogen2.reasoning_r3.score import flip, holm
from research.hypogen2.reasoning_r3.sources import truth
from research_app.hypothesis_generation import joint
from research_app.reasoning_rank import loss
from research_app.research_selection import ALERT, EXTREME

from . import blind


def avg(values):
    return round(mean(values), 8) if values else None


def measure(pred, y, choice):
    if not pred or not y or not choice:
        return {"name": choice, "hit": 0, "joint": 0, "loss": None, "regret": None}
    cards = pred["menu"]["candidates"]
    base = pred["menu"]["base"]
    errors = {n: loss(c["forecast"], y, base) for n, c in cards.items()}
    gap = errors[choice] - min(errors.values())
    return {
        "name": choice,
        "hit": int(gap * base / 50 <= 1e-6),
        "joint": int(joint(cards[choice]["forecast"], y, base)),
        "loss": errors[choice],
        "regret": gap,
    }


def summarize(items):
    losses = [i["loss"] for i in items if i["loss"] is not None]
    return {
        "n": len(items),
        "scored": len(losses),
        "first": sum(i["hit"] for i in items),
        "joint": sum(i["joint"] for i in items),
        "loss": avg(losses),
        "median": round(median(losses), 8) if losses else None,
        "extreme": sum(x > EXTREME for x in losses),
        "regret": avg([i["regret"] for i in items if i["regret"] is not None]),
    }


def paired(rows, new, old):
    a = effect([i[new]["hit"] - i[old]["hit"] for i in rows])
    gains = [
        i[old]["loss"] - i[new]["loss"]
        for i in rows
        if i[new]["loss"] is not None and i[old]["loss"] is not None
    ]
    b = effect(gains)
    if b:
        b["sign_p"] = b.pop("p")
        b["p"] = flip(gains)
    return {"hit": a, "loss_reduction": b}


def risk_summary(pairs, rate):
    # Report candidate-level probabilities separately from deployed decision risk.
    flagged = sum(p >= ALERT for p, y in pairs)
    actual = sum(y for p, y in pairs)
    tp = sum(p >= ALERT and y for p, y in pairs)
    return {
        "n": len(pairs),
        "flagged": flagged,
        "extremes": actual,
        "true_positives": tp,
        "precision": round(tp / flagged, 7) if flagged else None,
        "recall": round(tp / actual, 7) if actual else None,
        "mean_probability": avg([p for p, y in pairs]),
        "brier": avg([(p - y) ** 2 for p, y in pairs]),
        "constant_brier": avg([(rate - y) ** 2 for p, y in pairs]),
    }


def performance(root, q, rate):
    preds = read(root / f"q{q}.json")
    targets = read(root / f"targets{q}.json")
    audit = {
        r["cik"]: r["ticker"]
        for r in read(root / "audit.json")
        if r["status"] == "eligible"
    }
    if not audit or set(audit) != set(preds) or set(preds) != set(targets):
        raise ValueError("cohort mismatch")
    risks = []
    selected = []
    rows = []
    actions = Counter()
    states = Counter()
    changes = []
    names = ("r4_hit", "r4_error", "hit", "static", "active")
    for c, ticker in sorted(audit.items()):
        p = preds[c]
        t = targets[c]
        y = truth({f"2026Q{q}": t}, 2026, q)
        if t and not y:
            raise ValueError("invalid result time")
        selections = dict.fromkeys(names)
        if p:
            d = p["decision"]
            picks = p["menu"]["picks"]
            selections.update(
                r4_hit=picks["hit"],
                r4_error=picks["error"],
                hit=d["hit"],
                static=d["error"],
                active=p["selected"],
            )
            actions[d["ask"] or "skip"] += 1
            if p["evidence"]:
                states[p["evidence"]["state"]] += 1
            if y:
                for n, b in d["scores"].items():
                    pair = (b["tail"], int(measure(p, y, n)["loss"] > EXTREME))
                    risks.append(pair)
                    if n == p["selected"]:
                        selected.append(pair)
        metrics = {key: measure(p, y, n) for key, n in selections.items()}
        rows.append({"cik": c, "ticker": ticker, "metrics": metrics})
        if selections["active"] != selections["static"]:
            changes.append(metrics)
    items = [r["metrics"] for r in rows]
    hit = paired(items, "hit", "r4_hit")["hit"]
    loss_reduction = paired(items, "active", "r4_error")["loss_reduction"]
    comparison = {"hit": hit, "loss_reduction": loss_reduction}
    if q == 2:
        comparison["holm_hit"], comparison["holm_loss"] = holm(
            hit["p"], loss_reduction["p"] if loss_reduction else None
        )
    return {
        "roster": len(items),
        "missing_inputs": sum(p is None for p in preds.values()),
        "missing_targets": sum(y is None for y in targets.values()),
        "metrics": {n: summarize([r[n] for r in items]) for n in names},
        "primary": comparison,
        "candidate_tail": risk_summary(risks, rate),
        "selected_tail": risk_summary(selected, rate),
        "actions": dict(actions),
        "signals": dict(states),
        "changed": len(changes),
        "changed_effect": paired(changes, "active", "static"),
        "query_effect": paired(items, "active", "static"),
        "lock": digest((root / f"q{q}_lock.json").read_bytes()),
        "targets": digest((root / f"targets{q}.json").read_bytes()),
    }, rows


def blinded(root):
    cases = blind.cases(root)
    answers, tokens = blind.replies(root)
    votes, checks = blind.ballots(root, True)
    targets = read(root / "targets2.json")
    rows = []
    results = []
    deltas = []
    agree = 0
    direct, assisted = blind.ARMS
    for name in sorted(votes):
        entry = cases[name]
        y = targets[entry["cik"]]
        record = {}
        for arm in blind.ARMS:
            ans = answers[arm][name]
            n = entry["key"][ans[0]] if ans else None
            record[arm] = measure(entry["pred"], y["level"] if y else None, n)
        v = votes[name]
        diff = [sum(a[assisted]) - sum(a[direct]) for a in v]
        agree += int((diff[0] > 0) == (diff[1] > 0) and (diff[0] < 0) == (diff[1] < 0))
        deltas.append(sum(diff))
        results.append(record)
        rows.append(
            {
                "id": name,
                "cik": entry["cik"],
                "key": entry["key"],
                "metrics": record,
                "votes": v,
                "answers": {a: answers[a][name] for a in blind.ARMS},
            }
        )
    quality = {
        a: [
            sum(mark[a][k] for group in votes.values() for mark in group)
            for k in range(3)
        ]
        for a in blind.ARMS
    }
    return {
        "budget": {k: dict(v) for k, v in tokens.items()},
        "judge_tokens": [count((root / f"review{j}.txt").read_text()) for j in (0, 1)],
        "controls_passed": checks,
        "quality": quality,
        "agreement_including_ties": agree,
        "quality_sign": signs(deltas),
        "numeric": {a: summarize([r[a] for r in results]) for a in blind.ARMS},
        "paired_numeric": paired(results, assisted, direct),
        "same_choice": sum(
            r[direct]["name"] == r[assisted]["name"] and r[direct]["name"] is not None
            for r in results
        ),
        "ballot_lock": digest((root / "ballots.json").read_bytes()),
    }, rows


def score(root):
    from .pipeline import HERE

    rate = read(HERE / "training.json")["extreme_frequency"]
    stats = {"screen": dict(Counter(r["status"] for r in read(root / "audit.json")))}
    details = {}
    for q in (2, 3):
        stats[f"q{q}"], details[f"q{q}"] = performance(root, q, rate)
    stats["blind"], details["blind"] = blinded(root)
    return stats, details
