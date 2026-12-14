"""Frozen external folds, with no tuning on target labels."""

import csv, json
import numpy as np
from sklearn.datasets import load_digits
from . import learn as l, policy as pol, design as d
from .experiment import OUT, write, summary


def fit():
    h, w, _, _ = l.sample()
    return l.Learner().fit(h.subset(d.TRAIN), w[d.TRAIN])


def read(name):
    with (OUT / (name + ".csv")).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def flags(r):
    x, g, o, a, b, c = [
        int(r[k]) for k in ("R", "G", "O", "prev_R", "prev_G", "prev_O")
    ]
    return [x > a, o > c, o * a > c * x, g * a > b * x]


def folds():
    panel = read("panel")
    for firm in sorted({r["issuer"] for r in panel}):
        past = [
            r
            for r in panel
            if r["issuer"] != firm and r["filed"] < "2026" and r["end"] < "2026"
        ]
        test = [r for r in panel if r["issuer"] == firm and r["end"] >= "2026"]
        if not test:
            continue
        assert max(r["filed"] for r in past) < min(r["filed"] for r in test)
        yield "filing", firm, np.array([flags(r) for r in past], int), np.array(
            [flags(r) for r in test], int
        ), [r["accession"] for r in test]
    images, labels = load_digits(return_X_y=True)
    areas = images.reshape(-1, 2, 4, 2, 4).sum((2, 4)).reshape(-1, 4)
    for fold in range(5):
        keep = labels // 2 == fold
        train = np.random.default_rng(d.SEED + fold).choice(
            np.flatnonzero(~keep), 64, replace=False
        )
        binary = (areas > np.median(areas[train], axis=0)).astype(int)
        assert not set(labels[keep]) & set(labels[train])
        yield "digits", str(2 * fold) + str(2 * fold + 1), binary[train], binary[
            keep
        ], np.flatnonzero(keep)


def evidence(train):
    p = (train.sum(axis=0) + 1) / (len(train) + 2)
    tables = np.stack(
        [np.bincount(2 * train[:, i] + train[:, i + 1], minlength=4) for i in range(3)]
    )
    return l.Evidence(
        p[None, :], np.array([[0, 1, 2]]), tables[None, :, :], np.ones((1, 3), int)
    )


def evaluate(learner, coef):
    groups, raw, output = [], [], []
    for dataset, group, train, test, ids in folds():
        h = evidence(train)
        alpha, _ = learner.predict(h)
        models = l.distributions(h, alpha, coef)
        models["commit"] = l.scenarios(h)
        # Pick actions from historical data before computing held-out states.
        rules = {
            key: pol.outcome(pol.choose(prior, d.PRICE), d.PRICE)[0]
            for key, prior in models.items()
        }
        rules["rectangular"] = pol.rectangle(models["commit"], d.PRICE)[0]
        state = test @ (1 << np.arange(4))
        for key, m in rules.items():
            v = m[state]
            groups.append(
                summary(
                    key,
                    v,
                    dataset=dataset,
                    group=group,
                    ntrain=len(train),
                    alpha=" ".join(f"{x:.5f}" for x in alpha[0]),
                )
            )
        for index, z in zip(ids, state):
            raw.append(
                dict(
                    dataset=dataset,
                    group=group,
                    id=index,
                    world=z,
                    **{key: m[z, 0] for key, m in rules.items()},
                )
            )
    for data in ("filing", "digits"):
        for name in rules:
            block = [r for r in groups if r["dataset"] == data and r["method"] == name]
            output.append(
                dict(
                    dataset=data,
                    method=name,
                    groups=len(block),
                    cases=sum(r["n"] for r in block),
                    **{k: np.mean([r[k] for r in block]) for k in pol.KEYS},
                )
            )
    write("external_groups", groups)
    write("external_cases", raw)
    write("external", output)


if __name__ == "__main__":
    evaluate(fit(), json.loads((OUT / "primary.json").read_text())["multiplier"])
