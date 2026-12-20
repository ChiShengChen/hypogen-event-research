"""Fit a paired log-growth model and a price-only nonpositive EPS branch."""

import json
from datetime import datetime, time, timedelta
from math import fsum, log
from pprint import pformat
from statistics import fmean, pstdev

from research_app.desk import joint, repricing
from research_app.desk.transmission import MarketSnapshot


def snapshot(month, row):
    ts = datetime.fromisoformat(row["close"])
    if ts.utcoffset() != timedelta(hours=8) or ts.time() != time(13, 30):
        raise ValueError("invalid close timestamp")
    return MarketSnapshot(
        month=month,
        published=ts.date(),
        obtained=ts.date(),
        source="https://www.twse.com.tw/zh/trading/historical/mi-index.html",
        locator="Archived listed-share breadth and monthly absolute returns",
        breadth=row["breadth"],
        prior_breadth=row["priorBreadth"],
        n=row["n"],
        turbulence=row["turbulence"],
    )


def panel(folder):
    contexts = json.loads((folder / "market-regimes.json").read_bytes())["months"]
    return {m: snapshot(m, item) for m, item in contexts.items()}


def archive(folder, years):
    seen = set()
    for year in years:
        archive = json.loads((folder / f"revisions32-{year}.json").read_bytes())
        for entry in archive["rows"]:
            r = dict(zip(archive["columns"], entry, strict=True))
            k = (r["month"], r["code"])
            if k in seen:
                raise ValueError("duplicate origin")
            seen.add(k)
            yield r


def raw_features(r):
    p, pe = r["spot"], r["spotPE"]
    return repricing.features(r["eps"], p / pe, pe, p / r["threshold"])


def train_rows(folder, contexts):
    rows = []
    for r in archive(folder, (2022, 2023)):
        month = r["month"]
        if not "2022-03" <= month <= "2023-03":
            continue
        x = joint.inputs(raw_features(r), contexts[month])
        change = log(r["actual"] / r["spot"])
        eps = r["realized"]
        if eps is None:
            raise ValueError("missing mature earnings")
        growth = log(eps / (r["spot"] / r["spotPE"])) if eps > 0 else None
        rows.append((month, x, change, growth))
    return rows


def paired_ridge(rows):
    """Gauss-Jordan on a positive-definite ridge system with two responses."""
    width = len(rows[0]) - 2
    a = [
        [fsum(r[i] * r[j] for r in rows) + 10 * (i == j) for j in range(width + 2)]
        for i in range(width)
    ]
    for i in range(width):
        a[i] = [v / a[i][i] for v in a[i]]
        for j in range(width):
            if j != i:
                a[j] = [u - a[j][i] * v for u, v in zip(a[j], a[i], strict=True)]
    return tuple(r[-2] for r in a), tuple(r[-1] for r in a)


def fit(rows, columns=6):
    positive = [(*x[:columns], g, ret - g) for _, x, ret, g in rows if g is not None]
    loss = [ret for _, _, ret, g in rows if g is None]
    if not positive or len(loss) < 2:
        raise ValueError("incomplete mixture")
    eps, pe = paired_ridge(positive)
    residuals = [
        (row[-2] - joint.mean(row[:-2], eps), row[-1] - joint.mean(row[:-2], pe))
        for row in positive
    ]
    ve, cv, vp = (
        fmean(r[i] * r[j] for r in residuals) for i, j in ((0, 0), (0, 1), (1, 1))
    )
    if ve * vp <= cv * cv or pstdev(loss) <= 0:
        raise ValueError("degenerate fit")
    return {
        "eps": eps,
        "pe": pe,
        "cov": (ve, cv, vp),
        "loss": (len(loss) / len(rows), fmean(loss), pstdev(loss)),
    }


def train(data, contexts):
    rows = train_rows(data, contexts)
    months = sorted({m for m, *_ in rows})
    if len(months) != 8:
        raise ValueError("unexpected origin calendar")
    models = {
        "full": fit(rows),
        "folds": [fit([r for r in rows if r[0] != m]) for m in months],
    }
    market = fit([(m, x[3:], ret, g) for m, x, ret, g in rows], 3)
    return (
        models,
        fit(rows, 3),
        market,
        {
            "months": months,
            "n": len(rows),
            "positive": sum(g is not None for *_, g in rows),
        },
    )


def module(models):
    return (
        '"""Frozen by research.hypogen2.desk_v21.replay. Folds omit one month in chronological order."""\n\n'
        + "MODELS = "
        + pformat(models, sort_dicts=False, width=110)
        + "\n"
    )
