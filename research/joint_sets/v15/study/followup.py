"""C4 evaluation and two explicitly post hoc checks, kept separate from primary tests."""

import json
import numpy as np
from . import experiment as exp, policy as pol, design as d, learn as l
from .external import read, folds, evidence


def loaded(name, history):
    data = read(name)
    keys = {(int(r["id"]) - 8000, int(r["edge"]), int(r["swap"])): r for r in data}
    assert len(keys) == len(data) == 64 * 3 * 2
    logits = np.zeros((64, 3, 2))
    invalid = set()
    for (i, j, swap), r in keys.items():
        assert 0 <= i < 64 and 0 <= j < 3 and swap in (0, 1)
        counts = [int(r[k]) for k in ("n00", "n01", "n10", "n11")]
        assert np.array_equal(counts, history.tables[i, j])
        if r["failure"]:
            invalid.add(i)
            continue
        a, b = float(r["logit_A"]), float(r["logit_B"])
        assert np.isfinite(a + b) and r["answer"] == ("A" if a >= b else "B")
        logits[i, j, swap] = (a - b) * (1 - 2 * swap)
    return logits, invalid


def models(learner, e, true, world):
    e = e.subset(slice(0, 64))
    true, world = true[:64], world[:64]
    observed = l.raw_odds(e.tables)
    alpha, _ = learner.predict(e)
    reference = l.sign(true)
    rows = []
    decisions = []
    for model in ["nominal", "adaptive", *d.MODELS]:
        flip_rate = None
        failed = set()
        if model in d.MODELS:
            logits, failed = loaded(model, e)
            flip_rate = np.mean(l.sign(logits[:, :, 0]) != l.sign(logits[:, :, 1]))
            signs = l.sign(logits.mean(axis=2))
            w = signs * abs(observed)
            for i in failed:
                w[i] = 0
        else:
            w = observed * (alpha if model == "adaptive" else 1.0)
            signs = l.sign(observed)
        keep = np.array([i not in failed for i in range(64)])
        success = (signs == reference) & keep[:, None]
        values = pol.score(l.joint(e, w), world, d.PRICE)
        rows.append(
            dict(
                **exp.summary(model, values),
                invalid_graphs=len(failed),
                correct=int(success.sum()),
                edges=192,
                sign_accuracy=success.mean(),
                all_three=int(success.all(axis=1).sum()),
                swap_disagreement=flip_rate,
                calls=384 if model in d.MODELS else 0
            )
        )
        for i in range(64):

            def show(s):
                return "".join("+" if v > 0 else "-" for v in s)

            decisions.append(
                dict(
                    tree=i + 8000,
                    method=model,
                    reference=show(reference[i]),
                    estimate=show(signs[i]) if keep[i] else "invalid",
                    matches=int(success[i].sum()),
                    net=values[i, 0],
                )
            )
    exp.write("model_results", rows)
    exp.write("model_graphs", decisions)


def strongest(prior, target):
    # Optimize a separate fixed plan per tree. To match mean spending,
    # rank expected marginal gross benefits and mix only at a budget boundary.
    scores = []
    for fee in d.FEES:
        adaptive = pol.score(prior, target, fee)
        expected = adaptive[:, 1].mean()
        kmenus = [pol.choose(prior, fee, k) for k in range(3)]
        gross = np.stack([np.sum(pol.gross[z] * prior, axis=1) for z in kmenus], axis=1)
        realized = np.stack(
            [pol.value(pol.outcome(z, fee), target) for z in kmenus], axis=1
        )
        n = len(prior)
        # For each tree, upper concave envelope of k=0,1,2. A skipped middle
        # point is represented by a single step of length two.
        blocks = []
        for i, (u, v, w) in enumerate(gross):
            if v < (u + w) / 2:
                blocks.append(((w - u) / 2, i, 0, 2))
            else:
                blocks.extend([(v - u, i, 0, 1), (w - v, i, 1, 2)])
        blocks.sort(key=lambda t: (-t[0], t[1], t[2]))
        remaining = expected * n
        alloc = realized[:, 0].copy()
        for _, i, j, k in blocks:
            if remaining <= 1e-10:
                break
            fraction = min(1.0, remaining / (k - j))
            alloc[i] += fraction * (realized[i, k] - realized[i, j])
            remaining -= fraction * (k - j)
        assert abs(alloc[:, 1].mean() - expected) < 1e-9
        # Also compare the best cost-sensitive fixed choice (no matched average).
        best = np.argmax(np.round(gross - fee * np.arange(3), 12), axis=1)
        for name, values in [
            ("adaptive", adaptive),
            ("allocated_fixed", alloc),
            ("unconstrained_fixed", realized[np.arange(n), best]),
        ]:
            diff = adaptive[:, 0] - values[:, 0]
            scores.append(
                dict(
                    **exp.summary(name, values, fee=fee),
                    adaptive_minus=diff.mean(),
                    wins=int((diff > 1e-9).sum()),
                    losses=int((diff < -1e-9).sum())
                )
            )
    exp.write("allocation", scores)


def inspect_transfer(learner):
    rows = []
    for domain, group, train, test, _ in folds():
        h = evidence(train)
        w = l.raw_odds(h.tables)
        alpha, _ = learner.predict(h)
        a = pol.choose(l.joint(h, alpha * w), d.PRICE)[0]
        n = pol.choose(l.joint(h, w), d.PRICE)[0]
        z = test @ (1 << np.arange(4))
        action_eq = pol.action[n] == pol.action[a]
        rows.append(
            dict(
                dataset=domain,
                group=group,
                n=len(z),
                alpha_mean=alpha.mean(),
                nominal_plan=n,
                adaptive_plan=a,
                identical_plan=int(n == a),
                changed_terminal=int((~action_eq[z]).sum()),
                different_any_world=int(not action_eq.all()),
            )
        )
    exp.write("transfer_audit", rows)


if __name__ == "__main__":
    learner, _, history, true, worlds = exp.train()
    truth = worlds[:, 0]
    alpha, _ = learner.predict(history)
    strongest(l.joint(history, alpha * l.raw_odds(history.tables)), truth)
    inspect_transfer(learner)
    models(learner, history, true, truth)
