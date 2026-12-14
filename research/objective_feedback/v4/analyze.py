"""Score the frozen ledger, including failures and behaviorally equivalent programs."""

import csv, json, ast, re
import numpy as np
from tasks import INP, GRID, INNER, MODELS, OUT, ROOT, SLOTS, cases, values, feedback
from challenge import hard, challenges
from packets import build
from receipts import replay


def write(name, rows):
    with (OUT / (name + ".csv")).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def syntax(expr):
    try:
        tree = ast.parse(expr, mode="eval")
    except (SyntaxError, ValueError, RecursionError):
        return set()
    ops = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.operator, ast.unaryop, ast.cmpop, ast.IfExp)):
            ops.add(type(n).__name__)
        elif isinstance(n, ast.Call):
            ops.add(ast.unparse(n.func))
    return ops


def score(t, answer, s):
    y = values(t["expr"])
    h = values(t["anchor"])
    guess = values(answer)
    if s == "R":
        guess = guess + h
    good = np.isfinite(guess)
    train = t["tr"]
    inner = np.setdiff1d(np.arange(len(INNER)), train)
    test = np.r_[inner, len(INNER) : len(GRID)]
    ok = bool(good[train].all())
    match = (abs(guess - y) <= 1e-9) & ok
    opposite = (abs(guess - (2 * h - y)) <= 1e-9) & ok
    ops = syntax(answer)
    added = ops - syntax(t["anchor"])
    exact = bool(match[test].all())
    assert not (exact and opposite[test].all())
    return dict(
        task=t["idx"],
        pair=t["pair"],
        group=t["group"],
        slot=s,
        target=t["expr"],
        draft=t["anchor"],
        answer=answer,
        operators=" ".join(sorted(ops)),
        added=" ".join(sorted(added)),
        valid=int(ok),
        fit=int(match[train].all()),
        exact=int(exact),
        opposite=int(opposite[test].all()),
        exact_new=int(exact and bool(added)),
        point=match[test].mean(),
        interpolation=match[inner].mean(),
        extrapolation=match[81:].mean(),
        n_test=len(test),
    )


def hosted(packs, bank):
    out = []
    for p in packs:
        text = (ROOT / "hosted" / ("p%02d.txt" % p["n"])).read_text()
        lines = [s.strip() for s in text.splitlines() if s.strip()]
        assert len(lines) == len(p["keys"]) == 12
        for j, (line, (i, s)) in enumerate(zip(lines, p["keys"]), 1):
            m = re.fullmatch(r"(\d+)[.)]\s*(.*)", line)
            assert m and int(m.group(1)) == j
            ans = m.group(2).strip().strip(chr(96)).strip()
            out.append(dict(packet=p["n"], position=j, **score(bank[i], ans, s)))
    assert len({(r["slot"], r["task"]) for r in out}) == len(out) == 4 * len(bank)
    return out


def summarize(tag, rows):
    res = []
    for s in SLOTS:
        rs = [r for r in rows if r["slot"] == s]
        if not rs:
            continue
        stats = dict(source=tag, slot=s, n=len(rs))
        for f in ["valid", "fit", "exact", "opposite", "exact_new"]:
            stats[f] = sum(r[f] for r in rs)
        for f in ["point", "interpolation", "extrapolation"]:
            stats[f] = np.mean([r[f] for r in rs])
        res.append(stats)
    return res


def contrasts(rows):
    key = {(r["model"], r["task"], r["slot"]): r for r in rows}
    out = []
    rng = np.random.default_rng(412154)
    inds = np.column_stack(
        [rng.integers(6 * k, 6 * k + 6, (50000, 6)) for k in range(3)]
    )
    for left, right in [("G", "P"), ("G", "C"), ("G", "F"), ("R", "F"), ("R", "G")]:
        for metric in ("exact", "point"):
            diffs = np.array(
                [
                    [
                        key[m, i, left][metric] - key[m, i, right][metric]
                        for i in range(36)
                    ]
                    for m in MODELS
                ]
            )
            d = diffs.reshape(2, 18, 2).mean((0, 2))
            lo, hi = np.quantile(d[inds].mean(1), [0.0125, 0.9875])
            out.append(
                dict(
                    left=left,
                    right=right,
                    metric=metric,
                    primary=int(metric == "exact" and left == "G" and right in "PC"),
                    mean=d.mean(),
                    lo=lo,
                    hi=hi,
                    win=sum(d > 0),
                    tie=sum(d == 0),
                    loss=sum(d < 0),
                    qwen=diffs[0].mean(),
                    llama=diffs[1].mean(),
                    gain_cells=(diffs > 0).sum(),
                    lost_cells=(diffs < 0).sum(),
                )
            )
    return out


def changes(tag, rows):
    out = []
    for s in "FCP":
        a = {r["task"]: r["exact"] for r in rows if r["slot"] == "G"}
        b = {r["task"]: r["exact"] for r in rows if r["slot"] == s}
        assert a.keys() == b.keys()
        diff = [a[i] - b[i] for i in sorted(a)]
        out.append(
            dict(
                source=tag,
                contrast="G-" + s,
                wins=diff.count(1),
                ties=diff.count(0),
                losses=diff.count(-1),
                gain_ids=" ".join(map(str, sorted(i for i in a if a[i] > b[i]))),
                loss_ids=" ".join(map(str, sorted(i for i in a if a[i] < b[i]))),
            )
        )
    return out


def native():
    data = replay()
    out = []
    for (m, i, s), r in sorted(data.items()):
        t = cases()[i]
        if s == "G":
            assert r["pad"] == data[m, i, "P"]["pad"]
        out.append(
            dict(
                model=m,
                **score(t, r["answer"], s),
                unpadded=INP - r["pad"],
                first_line=r["used"],
                stop=r["stop"]
            )
        )
    return out


def main():
    rows = native()
    write("native", rows)
    write("contrasts", contrasts(rows))
    summary = summarize("native", rows)
    paired = []
    costs = []
    for m in MODELS:
        subset = [r for r in rows if r["model"] == m]
        summary.extend(summarize(m, subset))
        paired.extend(changes(m, subset))
        for s in SLOTS:
            ss = [r for r in subset if r["slot"] == s]
            costs.append(
                dict(
                    model=m,
                    slot=s,
                    mean_unpadded=np.mean([r["unpadded"] for r in ss]),
                    mean_first_line=np.mean([r["first_line"] for r in ss]),
                    at_cap=sum(r["stop"] == "limit" for r in ss),
                )
            )
    for name, pkts, ts in [
        ("hosted", build(), cases()),
        ("challenge", challenges(), hard()),
    ]:
        hs = hosted(pkts, ts)
        write(name, hs)
        paired.extend(changes(name, hs))
        summary.extend(summarize(name, hs))
    write("summary", summary)
    write("paired", paired)
    write("costs", costs)
    for r in summary:
        print(r["source"], r["slot"], r["exact"], r["n"], round(r["point"], 4))


if __name__ == "__main__":
    main()
