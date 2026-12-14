"""Finite historical tables -> regularized association. No outcomes at prediction time."""

from dataclasses import dataclass
import numpy as np
from scipy.special import ndtr
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from ...robust.core import BITS
from .design import draw, SEED


@dataclass
class Evidence:
    p: np.ndarray
    parents: np.ndarray
    tables: np.ndarray
    copies: np.ndarray

    def subset(self, index):
        return Evidence(
            *(getattr(self, k)[index] for k in ("p", "parents", "tables", "copies"))
        )


def sample():
    p, parents, w, worlds, tables, copies = map(
        np.array, zip(*(draw(i) for i in range(10000)))
    )
    return Evidence(p, parents, tables, copies), w, worlds


def margins(e):
    a = np.take_along_axis(e.p, e.parents, axis=1)
    b = e.p[:, 1:]
    return a, b, np.sqrt(a * (1 - a) * b * (1 - b))


def raw_odds(table):
    a, b, c, d = np.moveaxis(table + 0.5, -1, 0)
    return np.log((a * d) / (b * c))


def rho(e, w):
    """Solve P11 from the cross-product odds and fixed marginal constraints."""
    a, b, scale = margins(e)
    r = np.exp(w)
    t = 1 + (a + b) * (r - 1)
    disc = np.maximum(t * t - 4 * (r - 1) * r * a * b, 0.0)
    j = 2 * r * a * b / (t + np.sqrt(disc))
    return (j - a * b) / scale


def log_odds(e, corr):
    a, b, scale = margins(e)
    j = a * b + scale * corr
    return np.log((j * (1 - a - b + j)) / ((a - j) * (b - j)))


def joint(e, w):
    a, b, scale = margins(e)
    both = a * b + scale * rho(e, w)
    given1 = both / a
    given0 = (b - both) / (1 - a)
    out = np.where(BITS[None, :, 0], e.p[:, 0, None], 1 - e.p[:, 0, None])
    for i in range(3):
        success = np.where(
            BITS[:, e.parents[:, i]].T, given1[:, i, None], given0[:, i, None]
        )
        out *= np.where(BITS[:, i + 1], success, 1 - success)
    assert np.all(out > 0) and np.max(abs(out @ BITS - e.p)) < 1e-9
    return out


def sign(w):
    return np.where(w < 0, -1.0, 1.0)


def features(e):
    # Cluster resampling respects repeats of one original observation.
    # Seed depends only on this table, so changing a test fold cannot affect training.
    w = raw_odds(e.tables)
    unique = e.tables // e.copies[:, :, None]
    count = unique.sum(axis=2)
    se = np.sqrt((1 / (unique + 0.5)).sum(axis=2))
    a, b, _ = margins(e)

    # Derive a deterministic per-table generator, independent of row order.
    def stability(x):
        n = int(x.sum())
        local = np.random.default_rng([SEED + 3, *map(int, x)])
        boot = local.multinomial(n, x / n, size=32)
        return np.mean(sign(raw_odds(boot)) == sign(raw_odds(x)))

    stable = np.array([stability(x) for x in unique.reshape(-1, 4)]).reshape(w.shape)
    v = raw_odds(unique)
    z = np.stack(
        [
            np.log(count),
            np.log(e.copies),
            a,
            b,
            w,
            abs(w),
            v,
            abs(v),
            se,
            abs(v) / se,
            stable,
            abs(rho(e, w)),
            a * b,
            (1 - a) * (1 - b),
        ],
        axis=2,
    )
    return z.reshape(-1, z.shape[-1])


class Learner:
    def fit(self, history, true_w):
        x = features(history)
        raw = raw_odds(history.tables)
        y = sign(raw) * rho(history, true_w)
        self.strength = HistGradientBoostingRegressor(
            max_iter=100,
            max_leaf_nodes=15,
            learning_rate=0.08,
            l2_regularization=1,
            early_stopping=False,
            random_state=SEED,
        )
        self.strength.fit(x, y.ravel())
        self.calibrator = make_pipeline(
            StandardScaler(), LogisticRegression(C=1.0, max_iter=1000)
        )
        self.calibrator.fit(x, (sign(raw) == sign(true_w)).ravel())
        return self

    def predict(self, e):
        x = features(e)
        raw = raw_odds(e.tables)
        pred = self.strength.predict(x).reshape(raw.shape)
        projected = sign(raw) * np.clip(pred, 0.0, abs(rho(e, raw)))
        fitted = log_odds(e, projected)
        alpha = np.clip(
            np.divide(fitted, raw, out=np.zeros_like(raw), where=abs(raw) > 1e-10), 0, 1
        )
        probability = self.calibrator.predict_proba(x)[:, 1].reshape(raw.shape)
        return alpha, probability


def distributions(e, alpha, global_multiplier):
    w = raw_odds(e.tables)
    n = joint(e, w)
    independent = joint(e, np.zeros_like(w))
    eff = e.tables.sum(axis=2) / e.copies
    return dict(
        nominal=n,
        independent=independent,
        mixture=0.7 * n + 0.3 * independent,
        **{"global": joint(e, global_multiplier * w)},
        count=joint(e, w * eff / (eff + 32)),
        adaptive=joint(e, w * alpha)
    )


def scenarios(e):
    w = raw_odds(e.tables)
    n = joint(e, w)
    from ...robust.core import FLIPS

    return np.stack(
        [0.7 * n + 0.3 * joint(e, w * np.where(mask, -1.0, 1.0)) for mask in FLIPS],
        axis=1,
    )


def confidence(e):
    raw = raw_odds(e.tables)
    return ndtr(abs(raw) / np.sqrt((1 / (e.tables + 0.5)).sum(axis=2)))
