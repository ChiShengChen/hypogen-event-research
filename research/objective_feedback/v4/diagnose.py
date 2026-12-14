"""Post hoc controls. None contribute to the primary tests."""

from analyze import native, hosted, write
from tasks import GRID, cases, values, MODELS
from challenge import hard, challenges
import numpy as np


def changes():
    data = {(r["model"], r["task"], r["slot"]): r for r in native()}
    rows = []
    for m in MODELS:
        for i, t in enumerate(cases()):
            g, p = (data[m, i, s] for s in "GP")
            a, b = values(g["answer"]), values(p["answer"])
            valid = bool(g["valid"] and p["valid"])
            ix = np.setdiff1d(np.arange(len(GRID)), t["tr"])
            changed = (
                (~np.isclose(a[ix], b[ix], atol=1e-9, rtol=0, equal_nan=True))
                if valid
                else np.full(len(ix), g["valid"] != p["valid"])
            )
            agree = 1 - changed.mean()
            gap = g["point"] - p["point"]
            assert abs(gap) <= 1 - agree + 1e-9
            rows.append(
                dict(
                    model=m,
                    task=i,
                    g=g["answer"],
                    p=p["answer"],
                    same_text=int(g["answer"] == p["answer"]),
                    both_valid=int(valid),
                    changed=int(changed.any()),
                    changed_fraction=changed.mean(),
                    point_gap=gap,
                    exact_gap=g["exact"] - p["exact"],
                )
            )
    return rows


def baselines():
    # Deterministic interpolation controls. Use minimum norm if underdetermined.
    x, y = np.array(GRID, dtype=float).T
    basis = np.stack([np.ones(len(x)), x, y, x * x, x * y, y * y], axis=1)
    out = []
    for bank, ts in [("paired", cases()), ("stress", hard())]:
        for t in ts:
            v = values(t["expr"])
            a = values(t["anchor"])
            tr = t["tr"]
            test = np.setdiff1d(np.arange(len(x)), tr)
            for degree, n in [(1, 3), (2, 6)]:
                z = basis[:, :n]
                for residual in [0, 1]:
                    off = a * residual
                    beta, _, rank, _ = np.linalg.lstsq(z[tr], (v - off)[tr], rcond=None)
                    ok = abs(z @ beta + off - v) < 1e-9
                    out.append(
                        dict(
                            bank=bank,
                            task=t["idx"],
                            degree=degree,
                            residual=residual,
                            rank=rank,
                            fit=int(ok[tr].all()),
                            exact=int(ok[test].all()),
                            point=ok[test].mean(),
                        )
                    )
    return out


def witnesses():
    # Oracle diagnostic. Select a smallest distinguishing input for the observed
    # alternative and truth. Record one row for every perfectly fitting miss.
    rows = []
    for r in hosted(challenges(), hard()):
        if not r["fit"] or r["exact"]:
            continue
        t = hard()[r["task"]]
        a, b = values(r["answer"]), values(t["expr"])
        diff = np.flatnonzero(~np.isclose(a, b, rtol=0, atol=1e-9))
        assert set(diff).isdisjoint(t["tr"])
        j = min(diff, key=lambda j: (sum(map(abs, GRID[j])), GRID[j]))
        x, y = GRID[j]
        rows.append(
            dict(
                packet=r["packet"],
                slot=r["slot"],
                task=r["task"],
                alternative=r["answer"],
                target=r["target"],
                agree=277 - len(diff),
                disagree=len(diff),
                x=x,
                y=y,
                proposal=a[j],
                truth=b[j],
                uniform_detection=len(diff) / 277,
            )
        )
    return rows


if __name__ == "__main__":
    write("direction", changes())
    write("polynomial", baselines())
    write("witnesses", witnesses())
