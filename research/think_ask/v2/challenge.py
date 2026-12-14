import csv, numpy as np
from replicate import main

a = np.loadtxt("regimes.csv", delimiter=",", skiprows=1)
choices = a[:, 3:9].argmax(1)
two = a[:, 3:5].argmax(1)
Z, s, names = main(3)
assert np.all(Z[:, [2, 3, 1]] == np.tile(a[:, :3], (360, 1)))
m = s.reshape(360, 18, 8).mean(0)
with open("lookup.csv", "w") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(
        "flip rho price six_policy two_policy proposed six two myopic leave_out_delta".split()
    )
    diff = m[:, 6] - m[np.arange(18), choices]
    for j in range(18):
        w.writerow(
            [
                *a[j, :3],
                names[choices[j]],
                names[two[j]],
                m[j, 6],
                m[j, choices[j]],
                m[j, two[j]],
                m[j, 0],
                (diff.sum() - diff[j]) / 17,
            ]
        )
out = np.column_stack(
    [
        s[:, 6],
        s[np.arange(len(s)), np.tile(choices, 360)],
        s[np.arange(len(s)), np.tile(two, 360)],
        s[:, 0],
    ]
)
rng = np.random.default_rng(804)
d = out[:, [0]] - out
boot = sum(
    b[rng.integers(60, size=(10000, 60))].mean(1) / 3
    for b in d.reshape(3, 60, 36, 4).mean(2)
)
np.savetxt(
    "challenge_summary.csv",
    np.column_stack(
        [out.mean(0), d.mean(0), *np.quantile(boot, [0.025, 0.975], axis=0)]
    ),
    delimiter=",",
    header="net,proposed_minus,lower,upper",
    comments="",
    fmt="%.12g",
)
