"""Budgeted retrieval for retained operating margin, using only dated Q1 evidence."""

import re

from .research_loop import LEXICON

TEMP = re.compile(
    r"one[- ]time|temporar|non[- ]recurring|impairment|restructur|timing|unusual|settlement",
    re.IGNORECASE,
)
STICKY = re.compile(
    r"continue|long[- ]term|ongoing|permanent|contractual|sustain", re.IGNORECASE
)
METRICS = ("price", "units", "cost", "demand", "mix", "expense", "scope")


def tags(text):
    out = [
        k
        for k in METRICS
        if k in LEXICON
        and re.search(r"\b(?:" + LEXICON[k] + r")\b", text, re.IGNORECASE)
    ]
    if TEMP.search(text):
        out.append("timing")
    if re.search(r"percent|%|\$|million", text, re.IGNORECASE):
        out.append("number")
    return out or ["general"]


def margin(level):
    return 100 * level["O"] / level["R"]


def bridge(history):
    a, b = (history[q]["level"] for q in ("2025Q1", "2026Q1"))
    gross = 100 * (a["C"] / a["R"] - b["C"] / b["R"])
    burden = 100 * (a["E"] / a["R"] - b["E"] / b["R"])
    return {"gross": gross, "burden": burden, "change": margin(b) - margin(a)}


def catalog(passages, n=6):
    available = [(i, set(tags(p["quote"]))) for i, p in enumerate(passages)]
    picked = []
    covered = set()
    for _ in range(n):
        i, t = max(
            (x for x in available if x[0] not in picked),
            key=lambda x: (
                len((x[1] - covered) - {"general", "number"}),
                len(x[1] - {"general"}),
                int("number" in x[1]),
                -x[0],
            ),
        )
        picked.append(i)
        covered.update(t)
    return [passages[i] for i in sorted(picked)]


def choose(history, index, observations):
    m = bridge(history)
    used = set(observations)
    remaining = [i for i in range(1, len(index) + 1) if i not in used]
    if not remaining:
        raise ValueError("exhausted")
    covered = {z for t in observations.values() for z in tags(t)}
    large = abs(m["gross"]) >= abs(m["burden"])
    focus = {"cost", "price", "mix"} if large else {"expense", "timing"}
    if covered & focus:
        focus = {"expense", "timing"} if large else {"cost", "price", "mix"}

    def gain(i):
        s = set(index[i - 1])
        return (
            3 * len(s & focus)
            + len(s - covered - {"general"})
            + 0.25 * int("number" in s)
        )

    return max(remaining, key=lambda i: (gain(i), -i))


def forecast(history, observations):
    """Untrained persistence sensitivity. Shrink toward zero, report carry alongside."""
    carry = bridge(history)["change"]
    quotes = " ".join(observations.values())
    weight = 0.25 if TEMP.search(quotes) else 0.75 if STICKY.search(quotes) else 0.5
    return {"carry": carry, "weight": weight, "estimate": weight * carry}
