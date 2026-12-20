"""Exploratory robustness diagnostics after the V2 replay. Never used for V2 forecasts."""

from dataclasses import dataclass
from math import exp, log, sqrt
from statistics import mean

from research.hypogen2.tw_earnings.replay import encode

from . import replay
from .panel import NAMES

K = len(replay.VERSIONS)


@dataclass(frozen=True)
class Hedge:
    """One company, one stage and one metric. No future loss in the decision."""

    cumulative: tuple = (0.0,) * K
    sum_squared_range: float = 0.0
    absolute_error: float = 0.0

    def predict(self, values):
        if len(values) != K or any(x is None for x in values):
            raise ValueError("all three forecasts are required")
        spread = max(values) - min(values)
        scale = self.sum_squared_range + spread * spread
        eta = 2 * sqrt(log(K) / scale) if scale else 0.0
        raw = [exp(-eta * (loss - min(self.cumulative))) for loss in self.cumulative]
        weights = [x / sum(raw) for x in raw]
        point = sum(w * x for w, x in zip(weights, values, strict=True))
        return point, weights, scale

    def observe(self, values, actual):
        point, _, scale = self.predict(values)
        return Hedge(
            tuple(
                c + abs(x - actual)
                for c, x in zip(self.cumulative, values, strict=True)
            ),
            scale,
            self.absolute_error + abs(point - actual),
        )

    @property
    def bound(self):
        return sqrt(log(K) * self.sum_squared_range)


def _stream(pairs, key):
    state = Hedge()
    released = None
    crossings = hits = false_alarms = 0
    for forecast, score in pairs:
        if released and released > forecast["as_of"]:
            raise ValueError("previous outcome unavailable")
        old = forecast["previous"]
        previous = (
            old["eps"] if key == "eps" else 100 * old["gross_m"] / old["revenue_m"]
        )
        values = (previous, forecast["v1"][key], forecast["v2"][key])
        point, _, _ = state.predict(values)
        released = score["actual"]["published"]
        if released <= forecast["as_of"]:
            raise ValueError("target already published")
        actual = score["actual"]["eps"] if key == "eps" else score["actual_gross_pct"]
        if key == "eps":
            prediction = replay.model.transition(previous, point)
            crossings += score["turn"] in replay.CROSSINGS
            if prediction in replay.CROSSINGS:
                hits += prediction == score["turn"]
                false_alarms += prediction != score["turn"]
        state = state.observe(values, actual)
    regret = state.absolute_error - min(state.cumulative)
    if regret > state.bound + 1e-9:
        raise ArithmeticError("regret certificate violated")
    return {
        "n": len(pairs),
        "error": state.absolute_error,
        "best_fixed": min(state.cumulative),
        "v2_error": state.cumulative[-1],
        "upper_bound": state.bound,
        **(
            {"crossings": crossings, "hits": hits, "false_alarms": false_alarms}
            if key == "eps"
            else {}
        ),
    }


def _summary(rows):
    n = sum(r["n"] for r in rows)
    totals = {k: sum(r[k] for r in rows) for k in rows[0]}
    return {
        "n": n,
        "v2_mae": totals["v2_error"] / n,
        "hedge_mae": totals["error"] / n,
        "best_per_issuer_mae": totals["best_fixed"] / n,
        "regret_per_quarter": (totals["error"] - totals["best_fixed"]) / n,
        "bound_per_quarter": totals["upper_bound"] / n,
        "issuers_better_than_v2": sum(r["error"] < r["v2_error"] for r in rows),
        **{k: totals[k] for k in ("crossings", "hits", "false_alarms") if k in totals},
    }


def evaluate(predictions, scores):
    # Do not use the four development quarters to update the weights.
    pairs = [
        (f, s)
        for f, s in zip(predictions, scores, strict=True)
        if s["group"] != "development"
    ]
    output = []
    for budget in replay.BUDGETS:
        rows = [(f, s) for f, s in pairs if s["budget"] == budget]
        if len({(s["code"], s["period"]) for _, s in rows}) != len(rows):
            raise ValueError("duplicate quarterly target")
        groups = {
            code: sorted(
                [(f, s) for f, s in rows if s["code"] == code],
                key=lambda p: p[1]["period"],
            )
            for code in NAMES
        }
        excluded = {}
        for code in NAMES:
            other = [s for _, s in rows if s["code"] != code]
            excluded[code] = {
                "n": len(other),
                **{
                    name: {
                        k: mean(abs(s[k][field]) for s in other)
                        for k in replay.VERSIONS
                    }
                    for name, field in (
                        ("gm_mae_pp", "gross_error_pp"),
                        ("eps_mae", "eps_error"),
                    )
                },
            }
        by_issuer = {
            k: {code: _stream(seq, k) for code, seq in groups.items()}
            for k in ("eps", "gross_pct")
        }
        output.append(
            {
                "budget": budget,
                "leave_one_out": excluded,
                "online": {
                    k: _summary(list(group.values())) for k, group in by_issuer.items()
                },
                "by_issuer": by_issuer,
            }
        )
    return output


if __name__ == "__main__":
    f, s, _ = replay.evaluate()
    print(encode(evaluate(f, s)), end="")
