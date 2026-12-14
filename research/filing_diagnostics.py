"""Exploratory diagnostics using the sealed inputs and saved responses only."""

from itertools import permutations
import json

import numpy as np
from research.decision_utility import save
from research.filing_benchmark import ROOT, KEYS, sources
from research.filing_score import ARMS, allocations, main_rows, groups


def winners(worlds):
    a = np.abs(worlds)
    return a == a.max(axis=1, keepdims=True)


def names(mask):
    return "".join(k for k, yes in zip(KEYS, mask, strict=True) if yes)


def certify(worlds):
    """Find a common winner or exhibit disjoint winning sets if possible."""
    win = winners(worlds)
    sure = names(win.all(axis=0))
    if sure:
        return sure, [], []
    # Choose small, easy-to-check witnesses. Disjoint pairs need not
    # exist on arbitrary supports even when the full intersection is empty.
    peak = np.abs(worlds).max(axis=1)
    labels = win.astype(int) @ np.array([1, 2, 4, 8])
    best = {}
    for lab in np.unique(labels):
        idx = np.flatnonzero(labels == lab)
        best[lab] = idx[np.argmin(peak[idx])]
    pairs = [
        (i, j)
        for a, i in best.items()
        for b, j in best.items()
        if a < b and not (a & b)
    ]
    if not pairs:
        return sure, [], []
    i, j = min(pairs, key=lambda ij: (max(peak[list(ij)]), peak[list(ij)].sum()))
    return sure, worlds[i].tolist(), worlds[j].tolist()


def diagnostic_rows(rows):
    truth = {z["id"]: z for z in sources()}
    for r in rows:
        s = truth[r["id"]]
        visible, flags = r["ref"], r["flags"]
        worlds = allocations(s[visible], s["total"], visible, flags)
        assert len(worlds) == r["states"]
        sure, x, y = certify(worlds)
        actual = np.array([s[k] for k in KEYS])
        assert (worlds == actual).all(axis=1).any()
        detail = {}
        # Retain the same inputs and add either signs or signed bins.
        # This replay uses the actual filing for the extra information.
        for label, width in [("sign", None), ("bin6", 6), ("bin3", 3), ("bin2", 2)]:
            same = (
                (worlds >= 0) == (actual >= 0)
                if width is None
                else worlds // width == actual // width
            )
            sub = worlds[same.all(axis=1)]
            detail[label] = names(winners(sub).all(axis=0))
        yield dict(
            task="infer",
            id=r["id"],
            year=r["year"],
            ref=visible,
            value=s[visible],
            total=s["total"],
            flags=flags,
            possible=names(np.array(list(r["gold"])) == "1"),
            guaranteed=sure,
            witness1=json.dumps(x),
            witness2=json.dumps(y),
            **detail,
            actual=r["actual"],
            **{k: r["top_" + k] for k in ARMS}
        )


def priority(r, order):
    if "1" not in r["flags"]:
        return r["ref"]
    return next(k for k in order if k in r["possible"])


def top_stats(rows):
    for label, sub in list(groups(rows)) + [
        ("guaranteed", [r for r in rows if r["guaranteed"]]),
        ("unresolved", [r for r in rows if not r["guaranteed"]]),
    ]:
        hits = np.array([[r[a] in r["actual"] for a in ARMS] for r in sub])
        n = len(sub)
        guesses = [r["same1"] for r in sub]
        for j, a in enumerate(ARMS):
            yield dict(
                group=label,
                method=a,
                n=n,
                hits=int(hits[:, j].sum()),
                fixed=(~hits[:, 0] & hits[:, j]).sum(),
                lost=(hits[:, 0] & ~hits[:, j]).sum(),
                switched=sum(r[a] != g for r, g in zip(sub, guesses)),
                wrong_all_three=(~hits[:, :3]).all(axis=1).sum(),
                equal_difficulty_independent=round(
                    n * np.prod((~hits[:, :3]).mean(axis=0)), 6
                ),
            )


def main():
    rows = list(diagnostic_rows(main_rows()[1]))
    save(ROOT / "certificates.csv", rows)
    save(ROOT / "top.csv", list(top_stats(rows)))
    save(
        ROOT / "priority.csv",
        [
            dict(
                order="".join(order),
                hits=sum(priority(r, order) in r["actual"] for r in rows),
            )
            for order in permutations(KEYS)
        ],
    )
    for key in ["guaranteed", "sign", "bin6", "bin3", "bin2"]:
        print(key, sum(bool(r[key]) for r in rows))
    print("disjoint witnesses", sum(r["witness1"] != "[]" for r in rows))


if __name__ == "__main__":
    main()
