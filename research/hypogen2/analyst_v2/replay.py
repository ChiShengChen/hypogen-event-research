"""Paired, chronological historical scoring. Run with python -m ...analyst_v2.replay."""

import csv
import hashlib
import json
from collections import Counter
from io import StringIO
from statistics import mean

from research.hypogen2.tw_earnings.replay import encode
from research_app import analyst_v2 as model
from research_app.tw_earnings import sign

from .panel import NAMES, ROOT, Panel, cohort, read, targets

VERSIONS = ("flat", "v1", "v2")
CROSSINGS = {"to_profit", "to_loss"}
BUDGETS = (0, 1, 2)


def digest(packet):
    raw = json.dumps(
        packet.model_dump(mode="json"),
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(raw.encode()).hexdigest()


def freeze(panel):
    reports = []
    for code, target in targets():
        for budget in BUDGETS:
            packet = panel.packet(code, target, budget)
            result = model.forecast(packet)
            reports.append({**result, "packet_sha256": digest(packet)})
    return reports


def _directions(q, p):
    return [sign(x - 1) if abs(x - 1) > 1e-9 else 0 for x in (q, p)]


def _driver_report(labels, code, actual, previous, result):
    observation = labels.get(code, {}).get(actual.period)
    if observation is None:
        return None
    if code == "2408":
        kind, truth = "bits_asp", observation
        if len(truth) != 2 or any(x not in (-1, 0, 1) for x in truth):
            raise ValueError("invalid sign pair")
    else:
        if code == "2330":
            kind = "wafer_proxy"
            quantity = observation / labels[code][previous["period"]]
        elif code == "2303":
            kind = "shipment_proxy"
            quantity = 1 + observation / 100
        else:
            raise ValueError("unknown driver basis")
        truth = _directions(
            quantity, actual.revenue_m / previous["revenue_m"] / quantity
        )
    v1 = result["v1"]
    before = previous["revenue_m"] - previous["gross_m"]
    after = v1["revenue_m"] - v1["gross_m"]
    proxy = None
    if min(before, after) > 0:
        q = after / before
        proxy = _directions(q, v1["revenue_m"] / previous["revenue_m"] / q)
    lead = result["drivers"]["lead"]
    return {
        "kind": kind,
        "actual": truth,
        "both_up": [1, 1],
        "v1_fixed_cost_per_unit": proxy,
        "v2": _directions(lead["volume_ratio"], lead["price_ratio"]) if lead else None,
    }


def _metrics(row, previous, actual):
    eps = row["eps"]
    old = previous["eps"]
    return {
        "gross_error_pp": row["gross_pct"] - 100 * actual.gross_m / actual.revenue_m,
        "eps_error": eps - actual.eps if eps is not None else None,
        "eps_direction_hit": sign(round(eps, 2) - old) == sign(actual.eps - old)
        if eps is not None
        else None,
        "eps_sign_hit": sign(round(eps, 2)) == sign(actual.eps)
        if eps is not None
        else None,
        "turn": model.transition(old, eps),
        "op_turn": model.transition(previous["operating_m"], row["operating_m"]),
    }


def error_bridge(row, shares, actual):
    """Signed EPS error. Change revenue first at the forecast GM, then GM at actual sales."""
    if shares is None:
        return None
    return {
        "sales": (row["revenue_m"] - actual.revenue_m)
        * row["gross_pct"]
        / (100 * shares),
        "gross_rate": (actual.revenue_m * row["gross_pct"] / 100 - actual.gross_m)
        / shares,
        "operating_expenses": (
            actual.gross_m - actual.operating_m - row["gross_m"] + row["operating_m"]
        )
        / shares,
        "below_operating": (
            row["net_m"] - row["operating_m"] - actual.net_m + actual.operating_m
        )
        / shares,
        "denominator": actual.net_m / shares - actual.eps,
    }


def score(panel, labels, result):
    code = result["code"]
    target = result["v2"]["period"]
    actual = panel.actual(code, target, result["as_of"])
    previous = result["previous"]
    prior = {**previous, "gross_pct": 100 * previous["gross_m"] / previous["revenue_m"]}
    if (
        result["v1"]["revenue_m"] != result["v2"]["revenue_m"]
        or result["v1"]["period"] != target
    ):
        raise ValueError("unpaired forecast")
    return {
        "code": code,
        "period": target,
        "budget": len(result["observations"]),
        "group": cohort(code, target),
        "as_of": result["as_of"],
        "actual": actual.model_dump(mode="json"),
        "actual_gross_pct": 100 * actual.gross_m / actual.revenue_m,
        "turn": model.transition(previous["eps"], actual.eps),
        "op_turn": model.transition(previous["operating_m"], actual.operating_m),
        "review_flag": result["turn"]["sensitive"],
        "sales_ape": 100 * abs(result["v1"]["revenue_m"] / actual.revenue_m - 1),
        "drivers": _driver_report(labels, code, actual, previous, result),
        "eps_errors": {
            k: error_bridge(result[k], result["shares_m"], actual) for k in ("v1", "v2")
        },
        **{
            k: _metrics(r, previous, actual)
            for k, r in (("flat", prior), ("v1", result["v1"]), ("v2", result["v2"]))
        },
    }


def _turns(rows, version, key):
    positive = [r for r in rows if r[key] in CROSSINGS]
    predicted = [r for r in rows if r[version][key] in CROSSINGS]
    tp = sum(r[version][key] == r[key] for r in predicted)
    return {
        "actual": len(positive),
        "tp": tp,
        "fp": len(predicted) - tp,
        "fn": len(positive) - tp,
        "to_profit": sum(r[key] == r[version][key] == "to_profit" for r in positive),
        "to_loss": sum(r[key] == r[version][key] == "to_loss" for r in positive),
        "abstain": sum(r[version][key] is None for r in rows),
    }


def _factor_counts(samples, key):
    pairs = [(d[key], d["actual"]) for d in samples if d[key] is not None]
    return {
        "n": len(pairs),
        "volume": sum(x[0] == y[0] for x, y in pairs),
        "price": sum(x[1] == y[1] for x, y in pairs),
        "joint": sum(x == y for x, y in pairs),
    }


def _mae(rows, k, field):
    return mean(abs(r[k][field]) for r in rows) if rows else None


def summarize(rows):
    paired = [r for r in rows if all(r[k]["eps_error"] is not None for k in VERSIONS)]
    summary = {
        "n": len(rows),
        "n_eps": len(paired),
        "sales_mape": mean(r["sales_ape"] for r in rows),
        "review_flags": sum(r["review_flag"] for r in rows),
        "turns_flagged": sum(r["review_flag"] and r["turn"] in CROSSINGS for r in rows),
        "eps_improved": sum(
            abs(r["v2"]["eps_error"]) < abs(r["v1"]["eps_error"]) for r in paired
        ),
        "gm_improved": sum(
            abs(r["v2"]["gross_error_pp"]) < abs(r["v1"]["gross_error_pp"])
            for r in rows
        ),
        "turns_by_type": dict(
            Counter(r["turn"] for r in rows if r["turn"] in CROSSINGS)
        ),
    }
    for k in VERSIONS:
        summary[k] = {
            "gm_mae_pp": _mae(rows, k, "gross_error_pp"),
            "eps_mae": _mae(paired, k, "eps_error"),
            "eps_direction": sum(r[k]["eps_direction_hit"] for r in paired),
            "eps_sign": sum(r[k]["eps_sign_hit"] for r in paired),
            "turn": _turns(rows, k, "turn"),
            "op_turn": _turns(rows, k, "op_turn"),
        }
    summary["factors"] = {}
    for kind in ("bits_asp", "wafer_proxy", "shipment_proxy"):
        observed = [
            r["drivers"] for r in rows if r["drivers"] and r["drivers"]["kind"] == kind
        ]
        if observed:
            summary["factors"][kind] = {
                "observed": len(observed),
                **{
                    k: _factor_counts(observed, k)
                    for k in ("both_up", "v1_fixed_cost_per_unit", "v2")
                },
            }
    return summary


def compare(scored):
    groups = {
        "development": lambda r: r["group"] == "development",
        "additional": lambda r: r["group"] != "development",
        "later_original": lambda r: r["group"] == "later",
        "new_issuer": lambda r: r["group"] == "new_issuer",
        "without_2408": lambda r: r["group"] != "development" and r["code"] != "2408",
        "all": lambda r: True,
    }
    for code in NAMES:
        groups[code] = lambda r, c=code: r["group"] != "development" and r["code"] == c
    return {
        name: [
            summarize([r for r in scored if keep(r) and r["budget"] == b])
            for b in BUDGETS
        ]
        for name, keep in groups.items()
    }


def evaluate():
    verify_manifest()
    panel = Panel()
    frozen = freeze(panel)
    labels = read("drivers.json")
    scored = [score(panel, labels, r) for r in frozen]
    return frozen, scored, compare(scored)


def verify_manifest():
    """Fail closed on a mismatched forecast or archived input."""
    for line in (ROOT / "manifest.sha256").read_text(encoding="utf-8").splitlines():
        checksum, name = line.split(maxsplit=1)
        if (
            hashlib.sha256((ROOT.parents[2] / name).read_bytes()).hexdigest()
            != checksum
        ):
            raise ValueError(f"Replay snapshot mismatch in {name}")


def audit_csv(frozen, scored):
    stream = StringIO()
    writer = None
    for f, s in zip(frozen, scored, strict=True):
        lead = f["drivers"]["lead"] or {}
        row = {
            **{
                k: s[k]
                for k in ("code", "period", "budget", "group", "as_of", "sales_ape")
            },
            "packet_sha256": f["packet_sha256"],
            "previous_eps": f["previous"]["eps"],
            "sales_m": f["v1"]["revenue_m"],
            "gm_zero_pct": f["turn"]["gross_zero_pct"],
            "sensitive": f["turn"]["sensitive"],
        }
        for key in ("v1", "v2"):
            row.update(
                {key + "_" + k: f[key][k] for k in ("gross_pct", "operating_m", "eps")}
            )
            row.update({key + "_" + k: v for k, v in s[key].items()})
            for component in (
                "sales",
                "gross_rate",
                "operating_expenses",
                "below_operating",
                "denominator",
            ):
                row[key + "_error_" + component] = (s["eps_errors"][key] or {}).get(
                    component
                )
        row.update(
            {
                "v2_" + k: lead.get(k)
                for k in ("volume_ratio", "price_ratio", "cost_ratio")
            }
        )
        row.update(
            {
                "actual_" + k: s["actual"][k]
                for k in ("published", "revenue_m", "operating_m", "eps", "source")
            }
        )
        row.update(
            actual_gross_pct=s["actual_gross_pct"],
            actual_turn=s["turn"],
            actual_op_turn=s["op_turn"],
        )
        d = s["drivers"] or {}
        row["label_kind"] = d.get("kind")
        for k in ("actual", "v2", "v1_fixed_cost_per_unit"):
            row[k + "_volume_direction"], row[k + "_price_direction"] = d.get(k) or (
                None,
                None,
            )
        if writer is None:
            writer = csv.DictWriter(stream, fieldnames=row.keys(), lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
    return stream.getvalue()


if __name__ == "__main__":
    import sys

    predictions, scores, results = evaluate()
    print(
        audit_csv(predictions, scores) if "--csv" in sys.argv else encode(results),
        end="",
    )
