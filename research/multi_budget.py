"""Post-run control: same bit error, and raw-answer tails at full logical depth."""

import numpy as np
from research.multi_queries import channel
from research.multi_study import panel, protocol, score, ROOT, save


def boundary(h, eta):
    odds = (eta / (1 - eta)) ** h
    p = odds / (1 + odds)
    return p, h * (1 - 2 * p) / (1 - 2 * eta)


def match(error, eta):
    """Mix two adjacent vote-difference thresholds, redrawing for each bit."""
    if not 0 < error <= eta < 0.5:
        raise ValueError("need 0 < target <= error rate < 1/2")
    h = 1
    while boundary(h + 1, eta)[0] > error:
        h += 1
    p, c = boundary(h, eta)
    q, d = boundary(h + 1, eta)
    alpha = (error - q) / (p - q)
    return h, alpha, alpha * c + (1 - alpha) * d


def absorption(h, eta):
    """First-passage mass. Index equals raw answers. At most 1e-15 omitted."""
    if h < 1 or not 0 <= eta < 0.5:
        raise ValueError("invalid boundary")
    z = np.zeros(2 * h - 1)
    z[h - 1] = 1.0
    out = [0.0]
    while z.sum() > 1e-15:
        out.append(z[0] * eta + z[-1] * (1 - eta))
        nxt = np.zeros_like(z)
        nxt[1:] += z[:-1] * (1 - eta)
        nxt[:-1] += z[1:] * eta
        z = nxt
    return np.array(out)


def full_tail(h, d, eta, cap):
    dist = absorption(h, eta)
    total = np.array([1.0])
    for _ in range(d):
        total = np.convolve(total, dist)
    # Remaining mass, including any truncated probability, counts as over budget.
    qs = np.searchsorted(total.cumsum(), [0.95, 0.99])
    return int(qs[0]), int(qs[1]), max(0.0, 1 - total[: cap + 1].sum())


def run():
    rows = []
    for k in (2, 3, 4):
        for eta in (0.1, 0.2, 0.3):
            by = {}
            for key, mask, values, x in panel(k, 1):
                d = protocol(x)[1]
                hit, n, raw, *_ = score(x, values, eta, "majority")
                by.setdefault(d, []).append([hit, n, raw])
            for depth, data in sorted(by.items()):
                fixed = channel("majority", depth, eta)
                seq = channel("sequential", depth, eta)
                h, a, c = match(min(eta, fixed.error), eta)
                cap = depth * fixed.threshold
                q95, q99, tail = full_tail(seq.threshold, depth, eta, cap)
                hit, n, raw = np.mean(data, axis=0)
                y = n * c
                rows.append(
                    dict(
                        k=k,
                        eta=eta,
                        depth=depth,
                        masks=len(data),
                        majority_votes=fixed.threshold,
                        seq_boundary=seq.threshold,
                        matched_lower=h,
                        prob_lower=round(a, 12),
                        common_bit_error=round(fixed.error, 12),
                        common_hit=round(hit, 10),
                        majority_answers=round(raw, 8),
                        matched_answers=round(y, 8),
                        reduction=round(1 - y / raw, 9),
                        majority_cap=cap,
                        seq_full_q95=q95,
                        seq_full_q99=q99,
                        seq_over_cap=round(tail, 14),
                    )
                )
    save(ROOT / "budget.csv", rows)


if __name__ == "__main__":
    run()
