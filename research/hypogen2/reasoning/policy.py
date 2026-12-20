"""Sequential replay of optional archive lookup on the previously locked panel.

The policy observes only the issuer and past outcomes of paid, released lookups.
No new quarterly forecasts or prospectively actionable lookups are created here.
"""

from collections import defaultdict
from datetime import date

from research.hypogen2.evidence_replay.score import loss


def choose(history, opportunity, price):
    if price < 0 or opportunity < 1:
        raise ValueError("negative cost or zero opportunity")
    # Two cold starts, then probe every fourth opportunity regardless of yield.
    if opportunity <= 2 or opportunity % 4 == 0:
        return True, "explore"
    if not history:
        return False, "pending"
    net = sum(g - price * u for g, u in history) / (len(history) + 2)
    return net > 0, "positive" if net > 0 else "stop"


def panel_replay(rows, price=0.005):
    ordered = sorted(rows, key=lambda r: (r["cutoff"], r["code"]))
    if len({(r["code"], r["target"]) for r in rows}) != len(rows):
        raise ValueError("duplicated issuer-quarter")
    paid = defaultdict(list)
    opportunities = defaultdict(int)
    decisions = []
    for r in ordered:
        day = date.fromisoformat(r["cutoff"])
        if date.fromisoformat(r["released"]) <= day:
            raise ValueError("target already observable")
        code = r["code"]
        # B uses available attachment only. Lookup eligibility is known at B.
        eligible = not r["original_guide"] and not any(
            item["lane"] == "attached" and item["status"] == "used" for item in r["log"]
        )
        history = [
            (gain, units) for released, gain, units in paid[code] if released < day
        ]
        action = False
        why = "already_covered"
        if eligible:
            opportunities[code] += 1
            action, why = choose(history, opportunities[code], price)
        # Only after committing to an action may the archive and outcome be scored.
        lookup = [x for x in r["log"] if x["lane"] == "search"]
        if len(lookup) != int(eligible):
            raise ValueError("inconsistent replay")
        units = int(eligible) + int(bool(lookup and lookup[0]["status"] != "miss"))
        before, after = loss(r, "B"), loss(r, "C")
        if not eligible and before != after:
            raise ValueError("unpaid effect")
        if action:
            paid[code].append(
                (date.fromisoformat(r["released"]), before - after, units)
            )
        decisions.append(
            {
                "code": code,
                "target": r["target"],
                "eligible": eligible,
                "action": action,
                "history": len(history),
                "why": why,
                "units": units,
                "before": before,
                "after": after,
            }
        )
    return decisions


def summarize(rows):
    out = {}
    for price in (0.0, 0.005, 0.02):
        trace = panel_replay(rows, price)
        eligible = sum(d["eligible"] for d in trace)
        rate = sum(d["action"] for d in trace) / eligible if eligible else 0
        result = {}
        for policy in ("none", "all", "uniform_expected", "sequential"):

            def weight(d, rate=rate, policy=policy):
                return {
                    "none": 0,
                    "all": 1,
                    "uniform_expected": rate,
                    "sequential": int(d["action"]),
                }[policy]

            queries = sum(weight(d) * d["eligible"] for d in trace)
            units = sum(weight(d) * d["units"] for d in trace)
            gains = [weight(d) * (d["before"] - d["after"]) for d in trace]
            loss_sum = sum(d["before"] for d in trace) - sum(gains)
            result[policy] = {
                "queries": round(queries, 6),
                "units": round(units, 6),
                "mae": round(loss_sum / len(trace), 8),
                "with_price": round((loss_sum + units * price) / len(trace), 8),
                "gain_without_best": round((sum(gains) - max(gains)) / len(trace), 8),
            }
        out[str(price)] = result
    return out
