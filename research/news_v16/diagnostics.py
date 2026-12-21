"""Secondary diagnostics, never used to select a forecast."""

import json
from collections import Counter
from statistics import mean
from math import isclose

from research_app.news_v16 import menu
from .trial import read, packet, build
from .score import loss


def check():
    data = read("releases.json")
    cases = read("results.json")["cases"]
    if len(cases) != 100 or len({(c["symbol"], c["i"]) for c in cases}) != 100:
        raise ValueError("case coverage")
    fields = []
    by_group = Counter()
    for r in cases:
        f = packet(data[r["symbol"]], r["i"])
        opts = menu(f)
        if r["selection"]["n"] != sum(p["published"] < r["cut"] for p in cases):
            raise ValueError("training coverage")
        if r["last_training"] and r["last_training"] >= r["cut"]:
            raise ValueError("future")
        uniform = [(1 / len(opts), x["sales"]) for x in opts]
        d = r["distributions"]
        score = loss(uniform, r["y"])
        lo, hi = opts[0]["sales"], opts[-1]["sales"]
        miss = "below" if r["y"] < lo else "above" if r["y"] > hi else "inside"
        by_group[miss] += 1
        raw = d["raw"]
        expected = lambda a: sum(p * x for p, x in a)
        record = dict(
            symbol=r["symbol"],
            as_of=r["cut"],
            menu_crps=score,
            menu_gain=score - r["scores"]["raw"],
            position=miss,
            min_point_error=min(abs(x["sales"] - r["y"]) for x in opts),
            mean_effect=expected(raw) - expected(d["masked"]),
            aggregate_shift=expected(d["v16"]) - expected(d["masked_policy"]),
        )
        if not r["invalid"]["bridge"]:
            # Decompose R(C,m) exactly via the average of the two substitution orders.
            cost = r["cost"]
            margin = r["margin_pp"] / 100
            cost_error = margin_error = 0.0
            for p, x in raw:
                opt = next(a for a in opts if a["sales"] == x)
                cost_error += (
                    p
                    * 0.5
                    * (opt["cost"] - cost)
                    * (1 / (1 - margin) + 1 / (1 - opt["margin"]))
                )
                margin_error += (
                    p
                    * 0.5
                    * (opt["cost"] + cost)
                    * (1 / (1 - opt["margin"]) - 1 / (1 - margin))
                )
            if not isclose(
                cost_error + margin_error, expected(raw) - r["y"], abs_tol=1e-8
            ):
                raise ArithmeticError("decomposition")
            record.update(
                cost_effect=cost_error,
                margin_effect=margin_error,
                offset=cost_error * margin_error < 0,
            )
        fields.append(record)
    valid = [x for x in fields if "offset" in x]
    return dict(
        menu_positions=dict(by_group),
        menu_crps=mean(x["menu_crps"] for x in fields),
        raw_gain_over_uniform=mean(x["menu_gain"] for x in fields),
        offset_n=sum(x["offset"] for x in valid),
        valid_n=len(valid),
        absolute_mean_shift=mean(abs(x["mean_effect"]) for x in fields),
        absolute_policy_shift=mean(abs(x["aggregate_shift"]) for x in fields),
        cases=fields,
    )


if __name__ == "__main__":
    print(json.dumps(check(), ensure_ascii=False, indent=2))
