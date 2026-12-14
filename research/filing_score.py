"""Score frozen Astra calls, without new inference or access to network."""

from collections import Counter
from itertools import combinations
import json
import numpy as np
from research.filing_benchmark import (
    ROOT,
    KEYS,
    YEARS,
    MODEL,
    REPS,
    design,
    digest,
    inputs,
    sources,
    true_bits,
)
from research.filing_pairs import build, GROUPS
from research.noisy_study import save

ARMS = REPS + ("vote",)


def verified(packets, filename):
    out = {}
    for raw in (ROOT / filename).read_text().splitlines():
        z = json.loads(raw)
        key, rep = z["key"].rsplit("-", 1)
        req = packets[key + "-" + ("same" if rep.startswith("same") else rep)]
        assert z["model"] == MODEL and z["packet"] == digest(req)
        assert z["key"] not in out and rep in REPS
        assert set(z["result"]) == set(req["schema"]["required"])
        out[z["key"]] = z["result"]
    expected = {k.rsplit("-", 1)[0] + "-" + rep for k in packets for rep in REPS}
    assert set(out) == expected
    return out


def allocations(v, total, visible, flags):
    # Enumerate all first and second coordinates and each possible signed sum.
    b = abs(v)
    values = np.arange(-100, 101)
    sets = [values[(np.abs(values) > b) == (f == "1")] for f in flags]
    a, d = np.meshgrid(sets[0], sets[1], indexing="ij")
    parts = []
    for t in (total - 1, total, total + 1):
        e = t - v - a - d
        select = (abs(e) <= 100) & ((abs(e) > b) == (flags[-1] == "1"))
        z = np.column_stack([a[select], d[select], e[select]])
        parts.append(np.insert(z, KEYS.index(visible), v, axis=1))
    worlds = np.vstack(parts)
    if not len(worlds):
        raise ValueError("empty support")
    return worlds


def exhaustive(v, total, visible, flags):
    z = np.abs(allocations(v, total, visible, flags))
    allowed = (z == z.max(axis=1, keepdims=True)).any(axis=0)
    return "".join(str(int(y)) for y in allowed), len(z)


def shortcut(visible, flags):
    if "1" not in flags:
        return "1111"
    j = KEYS.index(visible)
    return flags[:j] + "0" + flags[j:]


def votes(z):
    assert len(z) == 3 and len(set(map(len, z))) == 1
    return "".join(Counter(col).most_common(1)[0][0] for col in zip(*z))


def predictions(book, task, q):
    return [book[task + "-" + rep][q] for rep in REPS]


def record(task, id, yr, gold, vals, **more):
    assert len(vals) == 4 and all(
        len(z) == len(gold) and set(z) <= {"0", "1"} for z in vals
    )
    return dict(
        task=task,
        id=id,
        year=yr,
        gold=gold,
        **dict(zip(ARMS, vals + [votes(vals[:3])])),
        **more
    )


def main_rows():
    book = verified(inputs(), "responses.jsonl")
    src = {z["id"]: z for z in sources()}
    read = []
    infer = []
    for yr, items in design().items():
        for item in items:
            key = item["key"]
            r = src[item["id"]]
            v = item["visible"]
            truth = true_bits(r, v)
            vals = predictions(book, "read-" + yr, key)
            parsed = vals[-1]
            assert set(parsed) == set(KEYS) and all(
                type(x) == int for x in parsed.values()
            )
            read.append(
                record(
                    "read",
                    r["id"],
                    yr,
                    truth,
                    vals[:3] + [true_bits(parsed, v)],
                    ref=v,
                    order=KEYS.replace(v, ""),
                    correct_values=sum(r[k] == parsed[k] for k in KEYS),
                )
            )
            possible, num = exhaustive(r[v], r["total"], v, truth)
            assert possible == shortcut(v, truth)
            peak = max(abs(r[k]) for k in KEYS)
            lead = "".join(k for k in KEYS if abs(r[k]) == peak)
            ans = predictions(book, "infer-" + yr, key)
            top = [s["top"] for s in ans]
            assert all(t in tuple(KEYS) for t in top)
            extra = {"top_" + a: t for a, t in zip(ARMS, top + [votes(top[:3])])}
            infer.append(
                record(
                    "infer",
                    r["id"],
                    yr,
                    possible,
                    [q["possible"] for q in ans],
                    ref=v,
                    flags=truth,
                    states=num,
                    actual=lead,
                    **extra
                )
            )
    return read, infer


def pair_rows():
    meta, req = build()
    book = verified(req, "pair_responses.jsonl")
    out = []
    for group, items in meta.items():
        for key, r in items.items():
            yr = group.split("-")[1]
            values = predictions(book, group, key)
            out.append(
                record(
                    "contrast",
                    r["id"],
                    yr,
                    r["gold"],
                    values,
                    synthetic=int(r["hypothetical"]),
                    gold_flip=int(r["changed"]),
                    center=r["center"],
                    ranges=str(r["ranges"]),
                    batch=group,
                    question=key,
                )
            )
    return sorted(out, key=lambda r: (r["id"], r["synthetic"]))


def groups(rows):
    yield "all", rows
    for yr in YEARS:
        yield str(yr), [r for r in rows if r["year"] == str(yr)]
    if rows[0]["task"] == "contrast":
        for value in (0, 1):
            yield ("change" if value else "stable"), [
                r for r in rows if r["gold_flip"] == value
            ]
            yield ("shift" if value else "actual"), [
                r for r in rows if r["synthetic"] == value
            ]


def table(data):
    for name, rows in groups(data):
        for a in ARMS:
            n = len(rows)
            full = sum(r[a] == r["gold"] for r in rows)
            correct = sum(u == v for r in rows for u, v in zip(r[a], r["gold"]))
            total = sum(len(r["gold"]) for r in rows)
            top = (
                sum(r["top_" + a] in r["actual"] for r in rows)
                if "actual" in rows[0]
                else ""
            )
            inconsistent = (
                sum(r[a][KEYS.index(r["top_" + a])] == "0" for r in rows)
                if top != ""
                else ""
            )
            recovered = sum(r["same1"] != r["gold"] and r[a] == r["gold"] for r in rows)
            broken = sum(r["same1"] == r["gold"] and r[a] != r["gold"] for r in rows)
            yield dict(
                task=rows[0]["task"],
                group=name,
                method=a,
                rows=n,
                exact=full,
                bits=total,
                correct=correct,
                top_hits=top,
                inconsistent=inconsistent,
                recovered=recovered,
                broken=broken,
            )


def dependence(data):
    for name, rows in groups(data):
        for unit in ["bit", "row"]:
            arr = np.array(
                [
                    (
                        [r[k] != r["gold"] for k in REPS[:3]]
                        if unit == "row"
                        else [r[k][j] != r["gold"][j] for k in REPS[:3]]
                    )
                    for r in rows
                    for j in range(1 if unit == "row" else len(r["gold"]))
                ]
            )
            e = arr.mean(axis=0)
            pred = sum(e[i] * e[j] for i, j in combinations(range(3), 2)) - 2 * np.prod(
                e
            )
            joint = (arr.sum(axis=1) == 3).sum()
            # A majority of whole-set failures need not be a bitwise vote failure.
            yield dict(
                task=data[0]["task"],
                group=name,
                unit=unit,
                n=len(arr),
                errors1=arr[:, 0].sum(),
                errors2=arr[:, 1].sum(),
                errors3=arr[:, 2].sum(),
                three_wrong=joint,
                expected_three_wrong=round(len(arr) * np.prod(e), 6),
                any_wrong=arr.any(axis=1).sum(),
                at_least_two_wrong=(arr.sum(axis=1) >= 2).sum(),
                independent_prediction=round(len(arr) * pred, 6),
            )


def paired(data):
    for a in ARMS:
        for name, rows in groups(data):
            if name in ("actual", "shift"):
                continue
            pairs = [rows[i : i + 2] for i in range(0, len(rows), 2)]
            for u, v in pairs:
                assert (
                    u["id"] == v["id"] and u["synthetic"] == 0 and v["synthetic"] == 1
                )
                assert u["ranges"] == v["ranges"] and u["center"] != v["center"]
                assert (u["gold"] != v["gold"]) == bool(u["gold_flip"])
            yield dict(
                group=name,
                method=a,
                pairs=len(pairs),
                both=sum(x[a] == x["gold"] and y[a] == y["gold"] for x, y in pairs),
                real=sum(x[a] == x["gold"] for x, y in pairs),
                shift=sum(y[a] == y["gold"] for x, y in pairs),
                necessary=sum(x["gold_flip"] for x, y in pairs),
                flipped=sum(x[a] != y[a] and x["gold_flip"] for x, y in pairs),
                false_flips=sum(x[a] != y[a] and not x["gold_flip"] for x, y in pairs),
            )


def run(data):
    for z in data:
        save(ROOT / (z[0]["task"] + ".csv"), z)
    save(ROOT / "metrics.csv", [row for z in data for row in table(z)])
    save(ROOT / "overlap.csv", [row for z in data for row in dependence(z)])
    if len(data) == 3:
        save(ROOT / "paired.csv", list(paired(data[-1])))


if __name__ == "__main__":
    run([*main_rows(), pair_rows()])
