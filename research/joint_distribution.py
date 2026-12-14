"""Pre-outcome probability and path ordering. Never loads a target-period financial result."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from hashlib import sha256
import math

import numpy as np
import scipy
from scipy.special import ndtri
from scipy.stats import qmc

from research import (
    identification as sp,
    identification_audit as audit,
    joint_forecast as jf,
)
from research.statement_generation import Forecast
from research.counterfactual_run import write_once
from research.counterfactual import digest
from research.statement_evaluation import read

CELLS = [(a, b) for a in sp.SIGNS for b in sp.SIGNS]
Z90 = float(ndtri(0.9))
PRIOR = [-5 * Z90, 0.0, 5 * Z90]
ZONES = ("below", "within", "above")
PRIMARY = "numeric_joint"
SPECS = {
    "direct": ("direct", None, False),
    "contrast": ("contrast", None, False),
    "contrast_rank": ("contrast", None, True),
    "numeric_native": ("numeric", None, False),
    "numeric_rank": ("numeric", None, True),
    "numeric_unranked": ("numeric", 0.35, False),
    PRIMARY: ("numeric", 0.35, True),
    "rho_zero": ("numeric", 0.0, True),
    "rho_high": ("numeric", 0.7, True),
    "prior": ("contrast", 0.35, True),
}


@lru_cache(maxsize=1)
def factors():
    u = qmc.Sobol(4, scramble=True, seed=jf.SEED).random_base2(16)
    return ndtri(np.clip(u, 1e-12, 1 - 1e-12))


def params(shifts):
    out = []
    fallback = []
    for k in jf.LINES:
        q = shifts[k] if shifts else {}
        vals = [q.get(t) for t in ("p10", "p50", "p90")]
        if (
            not all(isinstance(x, (float, int)) and math.isfinite(x) for x in vals)
            or not vals[0] < vals[1] < vals[2]
        ):
            if shifts is not None:
                fallback.append(k)
            vals = PRIOR
        out.append(vals)
    return np.array(out), fallback


def buckets(delta, band):
    return np.where(delta < -band, 0, np.where(delta > band, 2, 1))


def distribution(c, shifts=None, rho=0.35):
    """Estimate the full P(zone, A sign, B sign), including unwritten states."""
    if not 0 <= rho <= 1:
        raise ValueError("invalid rho")
    z = factors()
    z = math.sqrt(rho) * z[:, 0:1] + math.sqrt(1 - rho) * z[:, 1:]
    q, fallback = params(shifts)
    lo, center, hi = q.T
    shift = center + z * np.where(z < 0, center - lo, hi - center) / Z90
    # pp growth change * last year's business dollars / 100 = dollars vs its own reference.
    ref = np.array(c.reference(), float)
    unit = np.array(sp.split(c.q2_last), float)
    delta = np.maximum(shift * unit / 100.0, -ref)
    if not np.isfinite(delta).all():
        raise ValueError("non-finite scenario")
    pp = 100 * delta / float(c.denominator)
    zones = buckets(pp.sum(axis=1), float(sp.BAND))
    a, b = buckets(pp[:, :2], float(sp.LINE_BAND)).T
    probs = np.bincount(zones * 9 + 3 * a + b, minlength=27).reshape(3, 9) / len(z)
    # Avoid a directional winner driven solely by finite integration noise in the symmetric control.
    if shifts is None and (np.abs(delta) < ref).all():
        probs = (probs + probs[::-1, ::-1]) / 2
    return {
        "rho": rho,
        "fallback": fallback,
        "table": probs.tolist(),
        "total": probs.sum(axis=1).tolist(),
        "total_p10_p50_p90_m": np.quantile(
            delta.sum(axis=1) + ref.sum(), [0.1, 0.5, 0.9]
        ).tolist(),
    }


def valid_amount(p):
    bounds = p.get("amounts", {})
    return all(
        k in bounds
        and math.isfinite(bounds[k]["lo"])
        and math.isfinite(bounds[k]["hi"])
        and bounds[k]["lo"] < bounds[k]["hi"]
        for k in jf.LINES
    )


def candidates(c, answer, s, law):
    # A rank is always the original 1-based ordinal; unverified paths cannot be promoted.
    rows = []
    filtered = {
        "paths": [
            {k: v for k, v in p.items() if k != "amounts"} for p in answer[s]["paths"]
        ]
    }
    checks = audit.group(c, filtered)
    mass = law["table"][jf.S.index(s)]
    for rec, p in zip(checks["records"], answer[s]["paths"], strict=True):
        sig = tuple(rec["signature"])
        rows.append(
            {
                "rank": rec["rank"],
                "signature": list(sig),
                "valid": not rec["error"],
                "error": rec["error"],
                "mass": mass[CELLS.index(sig)] if sig in CELLS else 0.0,
                "amount_ordered": valid_amount(p) if "amounts" in p else None,
            }
        )
    # Deduplicate signatures for coverage. Unmodelled states retain their original mass.
    covered = sum(
        mass[CELLS.index(sig)]
        for sig in {tuple(r["signature"]) for r in rows if r["valid"]}
    )
    total = sum(mass)
    choices = [r for r in rows if r["valid"]]
    best = max(choices, key=lambda r: r["mass"]) if choices and total else None
    return dict(
        paths=rows,
        structural=checks["structural"],
        reason=checks["reason"],
        outside_conditional=1 - covered / total if total else None,
        first=rows[0]["rank"] if rows else None,
        rerank=best["rank"] if best else (1 if rows else None),
    )


def project(c, ans):
    laws = {"prior": distribution(c)}
    for rho in (0.0, 0.35, 0.7):
        laws[str(rho)] = distribution(c, ans["numeric"]["shift"], rho)
    out = {}
    for key, (m, rho, rerank) in SPECS.items():
        name = str(0.35 if rho is None else rho) if m == "numeric" else "prior"
        law = laws[name]
        fc = Forecast.model_validate(ans[m]["forecast"])
        probs = (
            law["total"] if rho is not None else [getattr(fc, k) / 100 for k in ZONES]
        )
        states = {s: candidates(c, ans[m], s, law) for s in jf.S}
        for info in states.values():
            info["pick"] = info["rerank" if rerank else "first"]
        out[key] = dict(arm=m, distribution=name, probs=probs, states=states)
    return dict(laws=laws, methods=out)


def freeze(root=jf.ROOT):
    raw = jf.generate(root, limit=0)
    cases = sp.cases(jf.INPUT)
    pred = {c.issuer: project(c, raw[c.issuer]) for c in cases}
    write_once(root / "predictions.json", pred)
    seal = dict(
        **read(root / "seal.json"),
        predictions=digest(pred),
        distribution_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
        numpy=np.__version__,
        scipy=scipy.__version__,
    )
    write_once(root / "forecast_seal.json", seal)
    print("Predictions", seal["predictions"])
    return pred, raw


if __name__ == "__main__":
    freeze()
