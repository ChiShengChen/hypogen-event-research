"""Exploratory paired channel and query interventions on V2 test supports."""

import numpy as np, csv
from study import read, scan, joint, backup

data, keys = read("test")
p = np.loadtxt("predictions.csv", delimiter=",", skiprows=1)[:, 1::2]
with np.load("test.npz") as f:
    banks = dict(f)
rows = []
for ix, row in enumerate(data):
    n, i, h = map(int, row[:3])
    c, e, r = row[5:8]
    x, A, y = [banks[name + str(n)][i].astype(int) for name in ("x", "A", "centers")]
    x = x[(abs(x @ A.T - y[h]) <= 3).all(1)]
    t, b, Q, L, Y = scan(x, e)
    mask = Q.min(0) != Q.max(0)
    for rho in (0.0, 0.3, 0.8):
        j = joint((t, b, Q, L, Y), e, rho)
        a = backup(t, b, j, c)
        if r == rho:
            assert abs(a[3] - a[2] - row[-1]) < 1e-10
        if mask.any():
            sub = backup(t, b[:, mask], j[:, :, mask][:, :, :, mask], c)
        else:
            sub = [-1, -1, t[:-1].max(), t[:-1].max()]
        rows.append(
            [
                n,
                i,
                h,
                e,
                rho,
                c,
                a[2],
                a[3],
                sub[2],
                sub[3],
                (~mask).sum(),
                a[1] >= 0 and not mask[a[1]],
                any(q >= 0 and not mask[q] for q in a[7:9]),
                (p[ix] > 0.01).mean(),
            ]
        )
rows = np.array(rows)
np.savetxt(
    "interventions.csv.gz",
    rows,
    delimiter=",",
    fmt="%.13g",
    comments="",
    header="n,matrix,obs,flip,rho,price,my,deep,no_const_my,no_const_deep,n_constant,constant_first,constant_second_any,original_gate",
)
with open("mechanism.csv", "w") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(
        "flip rho price headroom no_const_headroom deep_loss has_constant constant_first constant_second_any".split()
    )
    for e in (0.1, 0.2):
        for r in (0, 0.3, 0.8):
            for c in (0.02, 0.06, 0.1):
                z = rows[(rows[:, 3] == e) & (rows[:, 4] == r) & (rows[:, 5] == c)]
                w.writerow(
                    [
                        e,
                        r,
                        c,
                        np.maximum(z[:, 7] - z[:, 6] - 0.01, 0).mean(),
                        np.maximum(z[:, 9] - z[:, 8] - 0.01, 0).mean(),
                        (z[:, 7] - z[:, 9]).mean(),
                        (z[:, 10] > 0).mean(),
                        z[:, 11].mean(),
                        z[:, 12].mean(),
                    ]
                )
