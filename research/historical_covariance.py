"""Offline historical replay of issuer-specific uncertainty. All shifts are percentage points."""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from statistics import mean

import numpy as np
from scipy.special import ndtr, ndtri
from scipy.stats import qmc

from research import identification as sp, identification_audit as audit
from research import joint_forecast as jf, joint_transfer as jt
from research import joint_distribution as dist, joint_settlement as score
from research.joint_diagnostics import interval_score
from research.statement_evaluation import read, write_csv

HISTORY = Path("benchmarks/historical_segments.json")
ROOT = Path("docs/experiments/historical-covariance")
PANELS = {"transfer": jt, "development": jf}
FIXED_CORR = 0.65 * np.eye(3) + 0.35
Z = ndtri(0.9)


@dataclass
class Observation:
    issuer: str
    fy: int
    period: date
    filed: date
    regime: int
    # Consolidated, A, B in millions. Columns are Q2, prior Q2, H1, prior H1.
    reported: np.ndarray

    @property
    def key(self):
        return f"{self.issuer}-{self.fy}"

    @property
    def components(self):
        q, last, h, hlast = self.reported.T
        return np.array(
            [sp.split(v.round(6)) for v in (q, last, h - q, hlast - last)], float
        )

    @property
    def x(self):
        q, last, q1, prior = self.components
        return 100 * (q / last - q1 / prior)

    @property
    def weights(self):
        last = self.components[1]
        return last / last.sum()


def observations(records):
    seen, previous, result = set(), {}, []
    for r in sorted(records, key=lambda r: (r["issuer"], r["fy"])):
        s, y = r["issuer"], r["fy"]
        if (s, y) in seen:
            raise ValueError("duplicate issuer-year")
        seen.add((s, y))
        period, filed = map(date.fromisoformat, (r["period"], r["filed"]))
        if not period < filed or not all(
            r[f].startswith("https://www.sec.gov/Archives/") for f in ("url", "index")
        ):
            raise ValueError("filing provenance")
        if r.get("excluded"):
            if any(k in r for k in ("T", "A", "B")):
                raise ValueError("excluded row has figures")
            continue
        a = np.array([r[k] for k in ("T", "A", "B")], float)
        if a.shape != (3, 4) or not np.isfinite(a).all():
            raise ValueError("invalid disclosure")
        p = previous.get(s)
        regime = y
        if p and p.fy == y - 1:
            if p.filed >= filed:
                raise ValueError("invalid chronology")
            if np.max(abs(a[:, 1::2] - p.reported[:, ::2])) <= 1:
                regime = p.regime
        item = Observation(s, y, period, filed, regime, a)
        if np.min(item.components) <= 0:
            raise ValueError(f"nonpositive base {item.key}")
        result.append(item)
        previous[s] = item
    return result


def training(obs, s, year, cutoff, regime):
    eligible = [r for r in obs if r.fy < year and r.filed <= cutoff]
    own = [r for r in eligible if r.issuer == s and r.regime == regime]
    peers = [r for r in eligible if r.issuer != s]
    if not peers:
        raise ValueError("no eligible peers")
    return own, peers


def estimate(x, t, weight=2):
    """Regularized second moment about zero. No estimated historical intercept."""
    x = np.asarray(x, float).reshape(-1, 3)
    if (
        weight < 0
        or not np.isfinite([t, weight]).all()
        or t <= 0
        or not np.isfinite(x).all()
    ):
        raise ValueError("invalid covariance input")
    if len(x) == 0:
        return t**2 * np.eye(3)
    return (x.T @ x + weight * t**2 * np.eye(3)) / (len(x) + weight)


def fit(own, peers):
    t = float(np.median(np.abs([r.x for r in peers])) / 0.67448975)
    x = np.array([r.x for r in own])
    cov = estimate(x, t)
    sd = np.sqrt(cov.diagonal())
    outer = np.outer(sd, sd)
    rho = cov / outer
    choices = dict(
        fixed=25 * FIXED_CORR,
        scale=outer * FIXED_CORR,
        correlation=25 * rho,
        history=cov,
        raw=estimate(x, t, 0),
        strong=estimate(x, t, 5),
        clipped=estimate(np.clip(x, -3 * t, 3 * t), t),
    )
    detail = dict(
        own=[r.key for r in own],
        peers=[r.key for r in peers],
        t=t,
        n=len(x),
        sd=sd.tolist(),
        corr=rho.tolist(),
        matrix=cov.tolist(),
    )
    return choices, detail


@lru_cache(maxsize=1)
def noise():
    u = qmc.Sobol(3, scramble=True, seed=20261214).random_base2(15)
    z = ndtri(np.clip(u, 1e-12, 1 - 1e-12))
    return np.concatenate((z, -z))


def gaussian(w, mu, cov):
    center = float(w @ mu)
    sd = float(np.sqrt(max(0, w @ cov @ w)))
    band = float(sp.BAND)
    if sd == 0:
        lower, upper = float(center < -band), float(center > band)
    else:
        lower, upper = float(ndtr((-band - center) / sd)), float(
            ndtr((center - band) / sd)
        )
    # Separate tails keep directional ties exact.
    probs = [lower, max(0.0, 1 - (lower + upper)), upper]
    return dict(
        center=center,
        sd=sd,
        lo=float(center - Z * sd),
        hi=float(center + Z * sd),
        probs=probs,
    )


def physical(w, mu, cov, minimum):
    """Nonnegative line amounts. Singular matrices occur in the no-shrinkage check."""
    eig, rot = np.linalg.eigh(cov)
    if eig.min() < -1e-8:
        raise ValueError("non-PSD")
    root = (rot * np.sqrt(eig.clip(min=0))) @ rot.T
    shifts = mu + noise() @ root.T
    clipped = np.any(shifts < minimum, axis=1)
    pp = np.maximum(shifts, minimum) * w
    total = pp.sum(axis=1)
    zones = dist.buckets(total, float(sp.BAND))
    a, b = dist.buckets(pp[:, :2], float(sp.LINE_BAND)).T
    mass = np.bincount(9 * zones + 3 * a + b, minlength=27).reshape(3, 9) / len(total)
    return dict(
        table=mass.tolist(),
        bounded=mass.sum(axis=1).tolist(),
        clipped_mass=float(clipped.mean()),
        bounds=np.quantile(total, [0.1, 0.9]).tolist(),
    )


def predict(own, peers, w, minimum, mu=None, c=None, ans=None):
    choices, details = fit(own, peers)
    if mu is not None:
        choices.update(zero_fixed=choices["fixed"], zero_history=choices["history"])
    predictions = {}
    for name, cov in choices.items():
        m = np.zeros(3) if mu is None or name.startswith("zero_") else mu
        law = gaussian(w, m, cov) | physical(w, m, cov, minimum)
        if c is not None:
            states = {s: dist.candidates(c, ans["numeric"], s, law) for s in jf.S}
            for state in states.values():
                state["pick"] = state["rerank"]
            law.update(arm="numeric", states=states)
        predictions[name] = law
    return dict(
        fit=details,
        weights=w.tolist(),
        minimum=minimum.tolist(),
        mu=None if mu is None else mu.tolist(),
        predictions=predictions,
    )


def forecasts(obs):
    result = {}
    for panel, mod in PANELS.items():
        answers = read(mod.ROOT / "answers.json")
        for c in sp.cases(mod.INPUT):
            s = c.issuer
            prev = next(r for r in obs if r.issuer == s and r.fy == c.fiscal_year - 1)
            if not (
                prev.filed <= c.cutoff
                and np.array_equal(prev.reported[:, 0], c.q2_last)
                and np.allclose(
                    prev.reported[:, 2] - prev.reported[:, 0], c.q1_last, rtol=0, atol=1
                )
            ):
                raise ValueError(f"check FY25 bridge for {s}")
            own, peers = training(obs, s, c.fiscal_year, c.cutoff, prev.regime)
            ans = answers[s]
            shift = ans["numeric"]["shift"]
            if dist.params(shift)[1]:
                raise ValueError("growth quantiles invalid")
            mu = np.array([shift[k]["p50"] for k in jf.LINES], float)
            last = np.array(sp.split(c.q2_last), float)
            minimum = -100 * np.array(c.reference(), float) / last
            event = predict(own, peers, last / last.sum(), minimum, mu, c, ans)
            result[f"{s}-{c.fiscal_year}"] = event | dict(
                panel=panel, issuer=s, fy=c.fiscal_year, cutoff=str(c.cutoff)
            )
    for r in obs:
        if not 2023 <= r.fy <= 2025:
            continue
        cutoff = r.period - timedelta(days=90)
        own, peers = training(obs, r.issuer, r.fy, cutoff, r.regime)
        if len(own) < 2:
            continue
        prev = max(own, key=lambda v: v.fy)
        if prev.fy != r.fy - 1:
            continue
        last = prev.components[0]
        # Only the nonnegative sensitivity check needs the reconstructed Q1 ratio.
        _, _, q1, prior = r.components
        event = predict(own, peers, last / last.sum(), -100 * q1 / prior)
        result[r.key] = event | dict(
            panel="rolling", issuer=r.issuer, fy=r.fy, cutoff=str(cutoff)
        )
    return result


def scores(preds, obs):
    historical = {r.key: r for r in obs}
    saved = {}
    for mod in PANELS.values():
        outcomes = read(mod.ROOT / "outcomes.json")
        answers = read(mod.ROOT / "answers.json")
        direct = {
            r["issuer"]: r
            for r in read(mod.ROOT / "scores.json")["rows"]
            if r["method"] == "direct"
        }
        for c in sp.cases(mod.INPUT):
            s = c.issuer
            saved[s] = (c, outcomes[s], answers[s], direct[s])
    rows = []
    for key, run in preds.items():
        s = run["issuer"]
        meta = dict(key=key, issuer=s, fy=run["fy"], panel=run["panel"])
        if run["panel"] == "rolling":
            target = historical[key]
            y = float(target.weights @ target.x)
            stance = audit.DIRECTIONS[sp.zone(y, float(sp.BAND))]
        else:
            c, o, answer, direct = saved[s]
            stance, y = o["stance"], o["total_pp"]
            rows.append(
                meta
                | dict(method="direct", actual=stance, y=y)
                | {
                    k: direct[k]
                    for k in (
                        "rps",
                        "top_credit",
                        "below",
                        "within",
                        "above",
                        "first_hit",
                        "joint_credit",
                    )
                }
            )
        for name, law in run["predictions"].items():
            ev = (
                score.score_prob(law["probs"], stance)
                if run["panel"] == "rolling"
                else score.event(c, o, law, answer)
            )
            right = score.score_prob(law["bounded"], stance)
            lo, hi = law["lo"], law["hi"]
            blo, bhi = law["bounds"]
            rows.append(
                meta
                | dict(method=name, actual=stance, y=y)
                | ev
                | dict(
                    center=law["center"],
                    sd=law["sd"],
                    lo=lo,
                    hi=hi,
                    width=hi - lo,
                    covered=lo <= y <= hi,
                    interval=interval_score(lo, hi, y),
                    clip_mass=law["clipped_mass"],
                    bounded_rps=right["rps"],
                    bounded_interval=interval_score(blo, bhi, y),
                    bounded_covered=blo <= y <= bhi,
                )
            )
    return rows


def paired(rows, left, right, field="rps"):
    right_rows = {r["key"]: r[field] for r in rows if r["method"] == right}
    blocks = defaultdict(list)
    for r in rows:
        if r["method"] == left:
            blocks[r["issuer"]].append(r[field] - right_rows.pop(r["key"]))
    if right_rows or not blocks:
        raise ValueError("mismatched comparison")
    effects = [mean(x) for x in blocks.values()]
    all_cases = [x for values in blocks.values() for x in values]
    # Inference and CI weight each issuer equally. Also expose case-weighted means.
    return audit.paired(effects, f"history-{left}-{right}-{field}") | dict(
        issuers=len(blocks),
        events=len(all_cases),
        case_delta=mean(all_cases),
        wins=sum(x < 0 for x in all_cases),
        losses=sum(x > 0 for x in all_cases),
        leave_one_out=(
            [mean(effects[:i] + effects[i + 1 :]) for i in range(len(effects))]
            if len(effects) > 1
            else []
        ),
    )


def aggregate(rows):
    tables = {}
    for panel in (*PANELS, "rolling", "inside", "outside"):
        if panel in ("inside", "outside"):
            data = [
                r
                for r in rows
                if r["panel"] == "rolling"
                and (r["actual"] == "base") == (panel == "inside")
            ]
        else:
            data = [r for r in rows if r["panel"] == panel]
        if not data:
            continue
        table = {}
        for method in dict.fromkeys(r["method"] for r in data):
            group = [r for r in data if r["method"] == method]
            entry = dict(n=len(group), base=sum(r["actual"] == "base" for r in group))
            for k in (
                "rps",
                "top_credit",
                "within",
                "first_hit",
                "joint_credit",
                "both_amount",
                "all_amount",
                "width",
                "interval",
                "covered",
                "bounded_rps",
                "bounded_interval",
                "bounded_covered",
            ):
                if k in group[0]:
                    entry[k] = mean(float(r[k]) for r in group)
            table[method] = entry
        contrasts = {
            k: paired(data, "history", "fixed", k)
            for k in ("rps", "interval", "bounded_rps")
        }
        if panel in PANELS:
            contrasts.update(
                versus_direct=paired(data, "history", "direct"),
                versus_zero=paired(data, "history", "zero_history"),
            )
        tables[panel] = dict(methods=table, contrasts=contrasts)
    return tables


def save(path, data):
    path.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
            default=lambda x: x.item(),
        )
        + "\n"
    )


def main():
    obs = observations(read(HISTORY))
    forecasts_by_key = forecasts(obs)
    save(ROOT / "forecasts.json", forecasts_by_key)
    write_csv(
        ROOT / "changes.csv",
        [
            dict(
                key=r.key,
                regime=r.regime,
                period=r.period,
                filed=r.filed,
                A=r.x[0],
                B=r.x[1],
                other=r.x[2],
                total=r.weights @ r.x,
            )
            for r in obs
        ],
    )
    write_csv(
        ROOT / "estimates.csv",
        [
            dict(
                key=k,
                cutoff=e["cutoff"],
                n=e["fit"]["n"],
                t=e["fit"]["t"],
                sd_A=e["fit"]["sd"][0],
                sd_B=e["fit"]["sd"][1],
                sd_other=e["fit"]["sd"][2],
                AB=e["fit"]["corr"][0][1],
                AR=e["fit"]["corr"][0][2],
                BR=e["fit"]["corr"][1][2],
                total_sd=e["predictions"]["history"]["sd"],
            )
            for k, e in forecasts_by_key.items()
        ],
    )
    rows = scores(forecasts_by_key, obs)
    write_csv(ROOT / "scores.csv", rows)
    comparison = aggregate(rows)
    save(ROOT / "summary.json", comparison)
    for name, summary in comparison.items():
        c = summary["contrasts"]["rps"]
        print(
            name,
            c["events"],
            c["issuers"],
            c["case_delta"],
            c["delta"],
            c["two_sided_flip"],
        )


if __name__ == "__main__":
    main()
