"""Post-hoc robustness checks. No fitting, model calls or changes to the primary score."""

from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction as F
from itertools import permutations
from math import factorial
from pathlib import Path

from research.identification import ARMS, cases, split
from research.statement_evaluation import read, write_csv
from research.counterfactual_run import write_once

# Manual transcription of the eight first-ranked *conditional* paths of the joint arm.
# The literal condition is matched to make this fail closed on other drafts. Keep these
# diagnostic labels out of all generation and blind-judging payloads.
CONDITIONS = {
    "AAPL": (
        "base",
        "A、B各在參照上下226.8825百萬內，其他等於參照",
        "millions",
        "inside",
        "226.8825",
        "226.8825",
    ),
    "ADBE": ("base", "A高於參照20、B及其他業務等於參照", "millions", "equal", "20", "0"),
    "AMZN": (
        "bull",
        "折扣帶動新增需求，A及B年增率各較Q1高逾1.27222個百分點，其他業務持平參照",
        "growth_pp",
        "above",
        "1.27222",
        "1.27222",
    ),
    "GOOG": ("bull", "互動帶來更多收入；A及B各增逾475，其他等於參照", "millions", "above", "475", "475"),
    "IBM": (
        "bull",
        "兩項年增率各較Q1高逾1.17005及1.52249個百分點，其他等於參照",
        "growth_pp",
        "above",
        "1.17005",
        "1.52249",
    ),
    "MCD": (
        "bull",
        "若客次改善帶動直營，加盟收費也改善；A、B各高於參照逾32.45，其他等於參照",
        "millions",
        "above",
        "32.45",
        "32.45",
    ),
    "SBUX": (
        "bull",
        "交易改善使A多逾42.815；B亦多逾42.815，其他等於參照。",
        "millions",
        "above",
        "42.815",
        "42.815",
    ),
    "WMT": (
        "bear",
        "交易轉弱且國際電商放緩；A、B各減逾半個合併百分點，其他持平",
        "contribution_pp",
        "below",
        "-0.5",
        "-0.5",
    ),
}


def meets(value, op, edge):
    return {
        "above": value > edge,
        "below": value < edge,
        "inside": abs(value) <= edge,
        "equal": value == edge,
    }[op]


def magnitude(c, outcome, item):
    s, condition, unit, op, a, b = CONDITIONS[c.issuer]
    if s != outcome["stance"] or condition != item["condition"]:
        raise ValueError("manual audit is specific to the published joint forecasts")
    actual = split((outcome["total"], outcome["A"], outcome["B"]))
    deviation = [x - y for x, y in zip(actual, c.reference())]
    conversion = {
        "millions": [1, 1],
        "growth_pp": [100 / x for x in split(c.q2_last)[:2]],
        "contribution_pp": [100 / c.denominator] * 2,
    }[unit]
    va, vb = (x * z for x, z in zip(deviation[:2], conversion))
    ok = meets(va, op, F(a)) and meets(vb, op, F(b))
    return dict(
        issuer=c.issuer,
        stance=s,
        condition=condition,
        unit=unit,
        rule=op,
        threshold_A=a,
        threshold_B=b,
        actual_A=round(float(va), 6),
        actual_B=round(float(vb), 6),
        signature_matches=[item["A"], item["B"]] == outcome["signature"],
        both_magnitudes=ok,
        other_deviation_m=round(float(deviation[2]), 6),
        including_other_equal=ok and deviation[2] == 0,
    )


def shuffle_check(answers, outcomes, arm):
    """Permute the complete signature policy, not financial amounts or semantic ratings."""
    keys = sorted(outcomes)
    if not 1 <= len(keys) <= 9 or set(keys) != set(answers):
        raise ValueError("expected one complete small cohort")
    # Row is target, column is donor. Every donor retains its original within-stance order.
    table = []
    for k in keys:
        s, expected = outcomes[k]["stance"], outcomes[k]["signature"]
        row = []
        for donor in keys:
            paths = answers[donor][arm][s]["paths"]
            row.append(int(bool(paths) and [paths[0]["A"], paths[0]["B"]] == expected))
        table.append(row)
    n = len(table)
    real = sum(table[i][i] for i in range(n))
    hist = Counter(sum(table[i][j] for i, j in enumerate(p)) for p in permutations(range(n)))
    return {
        "identity_hits": real,
        "permutations": factorial(n),
        "mean_hits": sum(map(sum, table)) / n,
        "fraction_at_least_observed": sum(m for h, m in hist.items() if h >= real) / factorial(n),
        "histogram": {str(k): v for k, v in sorted(hist.items())},
    }


def diagnose(folder, as_of):
    out = {}
    for label in ("dual", "joint"):
        root = folder / label
        outcomes = read(root / as_of / "outcomes.json")
        answers = read(root / "answers.json")
        if not all(o["status"] == "resolved" for o in outcomes.values()):
            raise ValueError("post-hoc comparison requires the complete cohort")
        out[label] = {m: shuffle_check(answers, outcomes, m) for m in ARMS}
    annotated = [
        magnitude(c, outcomes[c.issuer], answers[c.issuer]["contrast"][CONDITIONS[c.issuer][0]]["paths"][0])
        for c in cases()
    ]
    write_csv(folder / "magnitude.csv", annotated)
    write_once(folder / "permutations.json", out)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--as-of", required=True)
    a = p.parse_args()
    print(diagnose(a.root, a.as_of))
