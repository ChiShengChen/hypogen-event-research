"""Opt-in discovery development scorer; ratings are external, not generated here."""
from fractions import Fraction

Q = ("novelty", "mechanism", "falsifiability", "alignment", "utility", "grounding")
D = ("focus", "discrimination", "feasibility", "update")
ARMS = ("direct", "reflection", "diverse", "hypogen")

def score(rows, case_ids):
    """Two blinded reviews, fixed case denominator, no missing-value imputation."""
    if not 1 <= len(case_ids) <= 6 or len(set(case_ids)) != len(case_ids):
        raise ValueError("invalid frozen cases")
    expected = {(c, a, r) for c in case_ids for a in ARMS for r in (1, 2)}
    indexed = {}
    for row in rows:
        key = (row["case"], row["arm"], row["review"])
        if key not in expected or key in indexed:
            raise ValueError("unexpected or duplicate rating")
        for axis in Q + D:
            v = row[axis]
            if type(v) is not int or not 0 <= v <= 2:
                raise ValueError("invalid axis")
        for flag in ("major_error", "delivered"):
            if type(row[flag]) is not bool:
                raise ValueError("invalid flag")
        indexed[key] = row
    if set(indexed) != expected:
        return {"complete": False, "pilot_gate": False, "comparisons": None}
    comparisons = []
    for arm in ARMS[:-1]:
        for review in (1, 2):
            pairs = [(indexed[c, "hypogen", review], indexed[c, arm, review]) for c in case_ids]
            delta = lambda axes: Fraction(sum(sum(h[x]-a[x] for x in axes) for h,a in pairs), len(pairs))
            q, d = delta(Q), delta(D)
            guards = all(h["delivered"] and not h["major_error"] and a["delivered"] for h,a in pairs)
            guards = guards and all(delta((x,)) >= 0 for x in ("grounding","falsifiability","utility","alignment"))
            comparisons.append({"control": arm, "review": review, "delta_q": str(q), "delta_d": str(d),
                                "guard": guards, "gate": guards and q >= Fraction(1,2) and d >= Fraction(1,2)})
    return {"complete": True, "pilot_gate": all(x["gate"] for x in comparisons), "comparisons": comparisons,
            "formal_success": False}
