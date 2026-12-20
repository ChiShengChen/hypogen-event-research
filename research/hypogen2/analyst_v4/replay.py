"""Repeatable point-in-time diagnostics using private, digest-checked input snapshots."""

import json
import sys
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from random import Random
from statistics import mean

from pydantic import ValidationError

from research.hypogen2.analyst_v3 import replay as old
from research_app import analyst_numbers as model
from research_app import analyst_v3 as v3

ROOT = Path(__file__).resolve().parent
PERIODS = (9, 10, 11, 13, 14, 15)
ARMS = ("original", "corrected", "owners", "weighted", "comparative")


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def checked_panel(panel, statements):
    """Never difference a standalone column. Require an independent YTD cross-check."""
    if set(panel) != set(statements):
        raise ValueError("issuer mismatch")
    proof = read("issuer_check.json")
    if [p["period"] for p in proof] != [old.period_at(i) for i in range(8, 16)]:
        raise ValueError("incorrect YTD periods")
    patched = deepcopy(panel)
    changes = []
    for code, company in sorted(panel.items()):
        if len(statements[code]) != 16:
            raise ValueError("incomplete snapshot")
        for j, (raw, fresh) in enumerate(
            zip(company["quarters"], statements[code], strict=True)
        ):
            if len(fresh) != 6 or fresh[5] != raw[5]:
                raise ValueError("unexpected EPS change")
            if code == "1904" and j >= 8:
                prev = proof[j - 9]["ytd"] if j % 4 else [0] * 5
                if any(proof[j - 8]["ytd"][k] - prev[k] != fresh[k] for k in range(5)):
                    raise ValueError("standalone and issuer YTD disagree")
            elif raw != fresh:
                raise ValueError("unconfirmed correction")
            if fresh != raw:
                changes.append([code, old.period_at(j)])
                patched[code]["quarters"][j] = fresh.copy()
    return patched, changes


def reconcile(panel, supplements):
    refs = read("sources.json")
    if set(supplements) != set(refs):
        raise ValueError("supplement companies changed")
    result = deepcopy(panel)
    for c, issuer in supplements.items():
        ytd = issuer["ytd"]
        weights = issuer["weights"]
        if len(ytd) != 11 or len(weights) != 11:
            raise ValueError("require 2023Q1–2025Q3")
        for idx, value in enumerate(ytd):
            label = old.period_at(idx + 4)
            if type(value) is not int or not refs[c]["ytd"].get(label):
                raise ValueError("missing owner evidence")
            if (label in refs[c]["weights"]) != (weights[idx] is not None):
                raise ValueError("missing share evidence")
            net = value - (ytd[idx - 1] if idx % 4 else 0)
            result[c]["quarters"][idx + 4][4] = net
            if weights[idx] is not None:
                model.Statement(
                    **old.ext_statement(result[c], idx + 4).model_dump(
                        exclude={"shares_m"}
                    ),
                    shares_m=weights[idx],
                )
    return result


def monthly_ok(d, i):
    for j in range(i - 4, i):
        sales = sum(d["months"][3 * j : 3 * j + 3])
        if abs(sales - d["quarters"][j][0]) > max(5000, sales * 0.001):
            return False
    return True


def predict(code, company, i, budget, feedback, arm, supplements):
    # No access to current earnings. Slice observations at the budget before any forecast.
    d = {
        **company,
        "quarters": company["quarters"][:i],
        "months": company["months"][: 3 * i + budget],
    }
    h, s, r, reason = old.ext_predict(code, d, i, budget, feedback)
    if arm in ("original", "corrected"):
        return h, s, r, reason
    if not monthly_ok(d, i):
        return h, s, None, "monthly_reconciliation"
    if code not in supplements:
        raise ValueError("missing issuer attribution")
    if code == "2002":
        return h, s, None, "preferred_dividends"
    if reason or arm == "owners":
        return h, s, r, reason
    shares = supplements[code]["weights"][i - 5]
    if arm == "comparative" and code == "1301" and i == 14:
        # Only verified from the subsequent year's comparative EPS note.
        shares = 6365.741
    if shares is None:
        return h, s, r, None
    rows = [old.ext_statement(d, j) for j in range(i - 4, i)]
    rows[-1] = model.Statement(**{**rows[-1].model_dump(), "shares_m": shares})
    req = old.ext_brief(code, d, i, budget)
    packet = model.Packet(
        as_of=req.brief.cutoff,
        code=code,
        eps_basis="reported",
        sales=req,
        unit="TWD_m",
        locator="歸母淨利與上季加權平均股數，假設公告日",
        history_sources={k[:4]: d["monthly_source"] for k in req.brief.history},
        quarters=rows,
    )
    out = v3.forecast(v3.Input(packet=packet, sector=d["sector"]), feedback)
    if out["screen"] != s:
        raise ValueError("share evidence changed the operating screen")
    return h, s, out, None


def run(data, arm, supplements, budget):
    rows = {}
    history = []
    for i in PERIODS:
        frozen = {
            c: predict(c, d, i, budget, history, arm, supplements)
            for c, d in sorted(data.items())
        }
        for c, (h, s, r, reason) in frozen.items():
            d = data[c]
            sales, gross, _, _, _, eps = d["quarters"][i]
            score = old.grade(c, h, s, eps, 100 * gross / sales, r, reason)
            score["method"] = r["share_method"] if r else reason
            rows[c + "-" + old.period_at(i)] = score
            if not r:
                continue
            try:
                actual = old.ext_statement(d, i)
            except ValidationError:
                # Same V3 calibration rule. GM and EPS can still be scored separately.
                continue
            history.append(v3.settle(r, actual, actual.published))
    return rows


def paired(rows):
    return {k for k, r in rows.items() if r.get("eps_v3") is not None}


def compare(a, b):
    def part(rows, keys):
        return {
            "n": len(keys),
            "companies": len({k[:4] for k in keys}),
            "mae": {
                k: round(mean(abs(rows[i]["eps_" + k]) for i in sorted(keys)), 6)
                if keys
                else None
                for k in ("flat", "v2", "v3")
            },
        }

    x, y = paired(a), paired(b)
    return {
        "before": part(a, x & y),
        "after": part(b, x & y),
        "lost": part(a, x - y),
        "added": part(b, y - x),
    }


def paired_uncertainty(left, right, left_key, right_key):
    """Paired, issuer-clustered sensitivity, resampling fixed predictions only."""
    by_code = {}
    for ticket in sorted(paired(left) & paired(right)):
        delta = abs(right[ticket][right_key]) - abs(left[ticket][left_key])
        by_code.setdefault(ticket[:4], []).append(delta)
    groups = [(sum(v), len(v)) for v in by_code.values()]
    rng = Random(20261220)
    draws = []
    for _ in range(10000):
        sample = rng.choices(groups, k=len(groups))
        draws.append(sum(x for x, _ in sample) / sum(n for _, n in sample))
    draws.sort()
    return {
        "companies": len(groups),
        "n": sum(n for _, n in groups),
        "improved": sum(s < 0 for s, _ in groups),
        "worse": sum(s > 0 for s, _ in groups),
        "mean": round(sum(s for s, _ in groups) / sum(n for _, n in groups), 6),
        "range95": [round(draws[i], 6) for i in (249, 9749)],
    }


def evaluate(panel, statements, supplements):
    corrected, changes = checked_panel(panel, statements)
    owners = reconcile(corrected, supplements)
    original = read("../analyst_v3/extension.json")["scores"]
    results = {
        "changed": changes,
        "quarters": sum(len(d["quarters"]) for d in panel.values()),
        "scores": {},
    }
    for budget in (0, 1, 2):
        runs = {
            arm: run(
                panel
                if arm == "original"
                else corrected
                if arm == "corrected"
                else owners,
                arm,
                supplements,
                budget,
            )
            for arm in ARMS
        }
        if old.summarize(list(runs["original"].values())) != original[str(budget)]:
            raise ValueError("V3 reproduction failed")
        results["scores"][str(budget)] = {
            "arms": {
                a: {
                    **old.metrics(list(v.values())),
                    "methods": dict(Counter(r["method"] for r in v.values())),
                }
                for a, v in runs.items()
            },
            "pairs": {
                a + "_to_" + b: compare(runs[a], runs[b])
                for a, b in [
                    ("original", "weighted"),
                    ("corrected", "owners"),
                    ("owners", "weighted"),
                    ("weighted", "comparative"),
                ]
            },
        }
        if budget == 2:
            results["sensitivity"] = {
                "v3_minus_v2": paired_uncertainty(
                    runs["weighted"], runs["weighted"], "eps_v2", "eps_v3"
                ),
                "weighted_minus_original": paired_uncertainty(
                    runs["original"], runs["weighted"], "eps_v3", "eps_v3"
                ),
            }
            results["screen_changes"] = {
                k: [v["screen"], runs["corrected"][k]["screen"], v["actual"]]
                for k, v in runs["original"].items()
                if v["screen"] != runs["corrected"][k]["screen"]
            }
            results["audit"] = {
                k: [runs[a][k]["method"] for a in ARMS]
                for k in sorted(runs["original"])
            }
    return results


def main(paths):
    if len(paths) != 3:
        raise ValueError("requires panel.json single_quarters.json owners.json")
    raw = [Path(p).read_bytes() for p in paths]
    hashes = [sha256(b).hexdigest() for b in raw]
    if hashes[0] != read("../analyst_v3/extension.json")["sha256"]:
        raise ValueError("wrong V3 panel")
    if hashes[1:] != read("snapshot_ids.json"):
        raise ValueError("wrong reconciliation snapshot")
    return evaluate(*(json.loads(b) for b in raw))


if __name__ == "__main__":
    print(old.encode(main(sys.argv[1:])))
