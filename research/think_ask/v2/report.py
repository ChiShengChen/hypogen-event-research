import numpy as np, csv
from study import read, SEEDS
import matplotlib.pyplot as plt

x, keys = read("test")
pred = np.loadtxt("predictions.csv", delimiter=",", skiprows=1)
n, i, h, size = x[:, :4].T
hit, c, e, rho = x[:, 4:8].T
my, full = x[:, -9], x[:, -8]
g = x[:, -1]
assert np.allclose(full - my, g)
b = x[:, 4 + keys.index("boundgap")]


def evaluate(price=0.01, fee=0.001):
    gates = np.column_stack(
        [
            np.zeros(len(g)),
            np.ones(len(g)),
            hit < 0.8,
            (pred[:, ::2] > price).mean(1),
            (pred[:, 1::2] > price).mean(1),
            g > price,
        ]
    )
    scores = (
        my[:, None] + gates * (g[:, None] - price) - fee * np.array([0, 0, 0, 1, 1, 0])
    )
    return gates, scores


names = ["myopic", "deep", "v1", "confidence", "proposed", "oracle"]
gate, s = evaluate()
d = s[:, [4]] - s[:, :4]


def bootstrap(d):
    rng = np.random.default_rng(802)
    out = 0.0
    for j in [7, 8, 10]:
        a = np.stack([d[(n == j) & (i == k)].mean(0) for k in range(80)])
        out += a[rng.integers(80, size=(10000, 80))].mean(1) / 3
    return out


boot = bootstrap(d)
lo, hi = np.quantile(boot, [0.00625, 0.99375], axis=0)
with open("contrasts.csv", "w") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["baseline", "difference", "relative_pct", "simul_low", "simul_high"])
    for k in range(4):
        w.writerow(
            [
                names[k],
                d[:, k].mean(),
                100 * d[:, k].mean() / s[:, k].mean(),
                lo[k],
                hi[k],
            ]
        )
    w.writerow(
        [
            "best",
            d.mean(0).min(),
            100 * d.mean(0).min() / s[:, :4].mean(0).max(),
            lo.min(),
            hi.min(),
        ]
    )
with open("scores.csv", "w") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["subgroup", "rows", "policy", "net", "plan_rate", "asks", "regret"])
    groups = {"all": n > 0}
    for k, a in [("n", n), ("price", c), ("error", e)]:
        for z in np.unique(a):
            groups[k + str(z)] = a == z
    for label, mask in groups.items():
        for j, name in enumerate(names):
            asks = x[:, -5] + gate[:, j] * (x[:, -2] - x[:, -5])
            w.writerow(
                [
                    label,
                    mask.sum(),
                    name,
                    s[mask, j].mean(),
                    gate[mask, j].mean(),
                    asks[mask].mean(),
                    (s[mask, -1] - s[mask, j]).mean(),
                ]
            )
with open("seeds.csv", "w") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["seed", "method", "mae", "net", "rate", "sensitivity", "precision"])
    for j, p in enumerate(pred.T):
        a = p > 0.01
        w.writerow(
            [
                SEEDS[j // 2],
                names[3 + j % 2],
                abs(g - p).mean(),
                (my + a * (g - 0.01) - 0.001).mean(),
                a.mean(),
                a[g > 0.01].mean(),
                (g[a] > 0.01).mean() if a.any() else "NA",
            ]
        )
with open("sensitivity.csv", "w") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["planning_price", "fee", *names])
    for price in [0.0025, 0.005, 0.01, 0.015, 0.02, 0.03, 0.04]:
        for fee in [0, 0.00025, 0.001, 0.002, 0.005]:
            w.writerow([price, fee, *evaluate(price, fee)[1].mean(0)])
print(
    "profitable",
    (g > 0.01).mean(),
    "safe screen",
    (b <= 0.01).mean(),
    "break-even vs myopic",
    d[:, 0].mean() + 0.001,
    "gmax",
    g.max(),
)
fig, (ax, ax2) = plt.subplots(1, 2, figsize=(9, 3.15), layout="constrained")
ax.axvline(0, color="grey", ls="--", lw=1)
ax.errorbar(
    d.mean(0) * 1000,
    np.arange(4),
    xerr=np.array([d.mean(0) - lo, hi - d.mean(0)]) * 1000,
    fmt="o",
    color="#106b60",
    capsize=4,
)
ax.set_yticks(range(4), ["Myopic", "Always deep", "V1 gate", "Confidence"])
ax.set_xlabel("Proposed minus baseline (× 1,000)")
ax.set_title("Simultaneous 95% intervals", fontsize=11)
for j in [3, 4, 5]:
    ys = [(s[(n == k), j] - my[n == k]).mean() * 1000 for k in [7, 8, 10]]
    ax2.plot(
        [7, 8, 10],
        ys,
        "o-",
        label=names[j],
        color=["#ac532a", "#106b60", "#344570"][j - 3],
    )
ax2.axhline(0, color="grey", ls="--", lw=1)
ax2.set_xticks([7, 8, 10])
ax2.set_xlabel("Held-out dimension")
ax2.set_title("Gain over myopic (× 1,000)", fontsize=11)
ax2.legend(fontsize=8, frameon=False)
fig.savefig("transfer.png", dpi=210)
