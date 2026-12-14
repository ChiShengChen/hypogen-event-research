from audit import solve
import numpy as np
import csv, gzip
from study import read, generate
import matplotlib.pyplot as plt
from pathlib import Path

for split, name in enumerate(["train", "test", "replication", "challenge"]):
    banks = dict(np.load(name + ".npz"))
    for n in ([3, 4, 5, 6] if split == 0 else [7, 8, 10]):
        for i in range(len(banks["x" + str(n)])):
            for label, a in zip(["x", "A", "centers"], generate(split, n, i)):
                assert np.array_equal(a, banks[label + str(n)][i])
    if split < 2:
        continue
    data = np.genfromtxt(name + ".csv.gz", delimiter=",", names=True)
    for row in data[::17]:
        n, i, h = map(lambda k: int(row[k]), ["n", "matrix", "obs"])
        x, A, z = [banks[k + str(n)][i].astype(int) for k in ("x", "A", "centers")]
        x = x[(abs(x @ A.T - z[h]) <= 3).all(1)]
        v = solve(x, row["flip"], row["rho"], row["price"])
        assert (
            np.max(
                abs(
                    np.array(v)
                    - [
                        row[k]
                        for k in "my_q deep_q my deep my_no my_yes deep_no deep_yes".split()
                    ]
                )
            )
            < 1e-10
        )
    D = (data["deep"] - data["my"] - 0.01).reshape(-1, 18)
    print(
        name,
        len(data),
        "contexts",
        D.shape[1],
        "perfect",
        np.maximum(D, 0).mean(),
        "context",
        np.maximum(D.mean(0), 0).mean(),
        "residual",
        np.maximum(D, 0).mean() - np.maximum(D.mean(0), 0).mean(),
    )
    assert np.all(data["deep"] - data["my"] <= data["boundgap"] + 1e-10)
    if split == 3:
        reg = np.loadtxt("regimes.csv", delimiter=",", skiprows=1)
        Z = data["rho"]
        assert np.allclose(Z.reshape(-1, 18), reg[:, 1])
        ids = reg[:, 3:9].argmax(1)
        assert set(ids) <= set(range(6))
        diffs = [
            float(r["leave_out_delta"]) for r in csv.DictReader(open("lookup.csv"))
        ]
        print("leave-one-regime-out", min(diffs), max(diffs))
for ds in ["digits", "wdbc"]:
    a = np.genfromtxt(ds + ".csv.gz", delimiter=",", names=True)
    assert len(np.unique(a["id"])) * 6 == len(a)
    for m in ["my", "deep"]:
        assert np.allclose(
            a[m + "_net"],
            a[m + "_hit"] + 0.6 * (1 - a[m + "_cover"]) - a["price"] * a[m + "_asks"],
        )
    print(
        ds,
        len(a),
        "gross predicted",
        np.mean(a["deep_expect"] - a["my_expect"]),
        "observed",
        np.mean(a["deep_net"] - a["my_net"]),
    )
a = np.loadtxt("regimes.csv", delimiter=",", skiprows=1)
fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.85), layout="constrained")
for ax, k, title in zip(axes, [3, 8], ["versus myopic", "versus compact tree"]):
    z = ((a[:, -2] - a[:, k]) * 1000).reshape(6, 3)
    v = abs(z).max()
    ax.imshow(z, aspect="auto", cmap="RdBu", vmin=-v, vmax=v)
    for i, j in np.ndindex(z.shape):
        ax.text(
            j,
            i,
            f"{z[i,j]:+.2f}" if abs(z[i, j]) > 0.005 else "≈0",
            ha="center",
            va="center",
            color="white" if abs(z[i, j]) > 0.62 * v else "#112744",
            fontsize=9,
        )
    ax.set_xticks(range(3), [".02", ".06", ".10"])
    ax.set_yticks(
        range(6), [".1 / 0", ".1 / .3", ".1 / .8", ".2 / 0", ".2 / .3", ".2 / .8"]
    )
    ax.set_xlabel("Ask price")
    ax.set_title(title)
axes[0].set_ylabel("Flip / correlation")
fig.savefig("paper/regimes.png", dpi=220)
