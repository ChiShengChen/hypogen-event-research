"""Post-run derivation: the constrained value has a prior-free representative."""

from collections import Counter
import numpy as np

from research.noisy_disclosure import View, Rule, K, A, D, RATES, fit, states, weights
from research.noisy_study import external, archive, examples, save, ROOT


def closed(x: View) -> Rule:
    """No-label, constant-time policy. Integer inequalities and tie cases matter."""
    b = x.b
    if b >= x.limit:
        return Rule("skip", 0, K, K)
    if x.lo == x.hi == 0:
        return Rule("skip", 0, A, A) if b == 0 else Rule("abs", b, K, A)
    if x.lo >= 2 * b:
        # A wins strictly at some feasible allocation iff 2 A > lo.
        return Rule("signed", x.lo // 2 + 1, D, A)
    if x.hi <= -2 * b:
        # A wins strictly at some feasible allocation iff 2 A < hi.
        return Rule("signed", (x.hi + 1) // 2, A, D)
    if b == 0:
        return Rule("abs", 1, D, A)
    return Rule("abs", b, K, A)


def credits(rule, a, h):
    if rule.kind == "skip":
        bit = np.zeros(len(a), dtype=int)
    else:
        bit = ((abs(a) if rule.kind == "abs" else a) >= rule.threshold).astype(int)
    i = np.arange(len(a))
    return (
        h[i, np.where(bit, rule.yes, rule.no)],
        h[i, np.where(bit, rule.no, rule.yes)],
    )


def verify(x, sigma=2, rates=RATES):
    plans = fit(x, sigma, rates)
    a, d, h = states(x)
    w = weights(x, a, d, sigma)
    rule = closed(x)
    p, q = credits(rule, a, h)
    f, g = credits(Rule("abs", x.b, K, A), a, h)
    if np.any(p < f) or np.any(p + q < f + g):
        raise AssertionError(("unsafe", x))
    clean, flip = (float(np.sum(w * v)) for v in (p, q))
    maxgap = max(
        abs((1 - e) * clean + e * flip - plan.objective["safe"])
        for e, plan in plans.items()
    )
    if maxgap > 1e-10:
        raise AssertionError((x, sigma, rule, maxgap))
    return maxgap, len(a)


def run():
    checks = []
    for name, source in (("external", external()), ("archive", archive())):
        cases = list(examples(source))
        views = Counter(x for *_, x in cases)
        for s in (2, 5, None) if name == "external" else (2,):
            gaps = [verify(x, s) for x in views]
            for e in RATES:
                vals = []
                for r, pair, i, j, x in cases:
                    a, d = r["y"][i], r["y"][j]
                    h = {
                        k
                        for k, v in enumerate((x.b, abs(a), abs(d)))
                        if v == max(x.b, abs(a), abs(d))
                    }
                    explicit = closed(x)
                    scan = fit(x, s)[e].rules["safe"]
                    v1 = explicit.credit(a, h, e)
                    v2 = scan.credit(a, h, e)
                    vals.append(
                        (v1, v2, int(abs(v1 - v2) > 1e-10), int(explicit != scan))
                    )
                u, v, diff, changed = map(sum, zip(*vals))
                checks.append(
                    dict(
                        dataset=name,
                        sigma=s or "uniform",
                        eta=e,
                        ordered=len(cases),
                        unique_views=len(views),
                        states=sum(n for _, n in gaps),
                        max_objective_gap=max(g for g, _ in gaps),
                        closed_score=round(u / len(cases), 9),
                        scan_score=round(v / len(cases), 9),
                        different_credits=diff,
                        different_rule=changed,
                    )
                )
            print(checks[-4], flush=True)
    save(ROOT / "closed.csv", checks)


if __name__ == "__main__":
    run()
