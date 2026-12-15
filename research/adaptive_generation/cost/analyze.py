"""Replay saved decisions with no network access or native inference dependency."""

import csv
import hashlib
import json
import statistics
import zipfile
from collections import Counter


import numpy as np

from .checks import archive_control, charge, diagnose, routes
from .design import ARMS, HERE, MODELS, REPO, V4, prices, prompt, seed, tasks
from .natural import save as save_natural
from ...objective_feedback.v4.decode_text import unpack

RESULTS = HERE / "results"
ARCHIVE = RESULTS / "tokens.zip"
NAMES = [f"{key}-{offset:03d}.json" for key in MODELS for offset in range(0, 180, 30)]


def write(name, obj):
    (RESULTS / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def csvfile(name, rows):
    with (RESULTS / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def archive():
    if ARCHIVE.exists():
        return
    logs = HERE / "logs"
    if sorted(p.name for p in logs.glob("*.json")) != sorted(NAMES):
        raise ValueError("wait for every complete batch")
    with zipfile.ZipFile(ARCHIVE, "x") as z:
        for name in NAMES:
            z.writestr(
                zipfile.ZipInfo(name),
                (logs / name).read_bytes(),
                compress_type=zipfile.ZIP_DEFLATED,
            )


def load():
    data, audit = {}, {}
    with zipfile.ZipFile(ARCHIVE) as zipped:
        assert zipped.namelist() == NAMES
        for name in NAMES:
            obj = json.loads(zipped.read(name))
            model, offset = name[:-5].split("-")
            assert len(obj["rows"]) == 30
            assert audit.setdefault(model, obj["isolation"]) == obj["isolation"]
            assert (
                obj["isolation"]["unchanged"] < 1e-4
                and obj["isolation"]["neighbor"] > 1e-3
            )
            for j, row in enumerate(obj["rows"], int(offset)):
                i, a = divmod(j, len(ARMS))
                key = model, i, ARMS[a]
                assert (
                    row["model"],
                    row["task"],
                    row["arm"],
                ) == key and key not in data
                assert (
                    len(row["input"]) == 192
                    and len(row["pieces"]) == len(row["output"]) == 24
                )
                assert 0 <= row["pad"] <= 192 and row["seed"] == seed(model, tasks()[i])
                assert all(row[k] == v for k, v in unpack(row).items())
                data[key] = row
    assert len(data) == 360
    for model in MODELS:
        for t in tasks():
            a, b = [data[model, t["id"], k] for k in ("G0", "G1")]
            assert a["pad"] == b["pad"]
            assert sum(i != j for i, j in zip(a["input"], b["input"])) == 2
    return data, audit


def decision(t, regime, text):
    fees = prices(t, regime)
    why = diagnose(text, t["target"])
    try:
        fee = charge(text, fees)
    except ValueError:
        fee = None
    return dict(
        formula=text,
        status=why,
        cost=fee,
        equivalent=int(why == "ok"),
        success=int(why == "ok" and fee <= t["budget"]),
    )


def score(data):
    rows = []
    for k in MODELS:
        for t in tasks():
            outputs = {arm: data[k, t["id"], arm]["answer"] for arm in ARMS}
            for r in (0, 1):
                fees = prices(t, r)
                best = min(routes(t), key=lambda x: charge(x, fees))
                assert decision(t, r, best)["success"]
                choices = dict(
                    draft=t["draft"],
                    N=outputs["N"],
                    G=outputs[f"G{r}"],
                    P=outputs[f"G{1-r}"],
                    H=outputs[f"H{r}"],
                    rewrite=best,
                )
                # This oracle checks both generated answers with the known identity.
                choices["oracle_G"] = max(
                    (choices["G"], choices["P"]),
                    key=lambda x: decision(t, r, x)["success"],
                )
                for arm, answer in choices.items():
                    rows.append(
                        dict(
                            model=k,
                            task=t["id"],
                            metric=t["measure"],
                            base=t["field"],
                            expanded=int(t["expanded"]),
                            regime=r,
                            costly=t["costly"][r],
                            budget=t["budget"],
                            arm=arm,
                            **decision(t, r, answer),
                        )
                    )
    return rows


def aggregate(rows):
    summary = {}
    for arm in ("draft", "N", "P", "G", "H", "oracle_G", "rewrite"):
        group = [r for r in rows if r["arm"] == arm]
        keyed = {(r["model"], r["task"], r["regime"]): r for r in group}
        assert len(group) == len(keyed)
        pairs = [(row, keyed[m, t, 1]) for (m, t, i), row in keyed.items() if i == 0]
        summary[arm] = dict(
            n=len(group),
            equivalent=sum(x["equivalent"] for x in group),
            success=sum(x["success"] for x in group),
            regime_hits=[
                sum(x["success"] for x in group if x["regime"] == i) for i in (0, 1)
            ],
            draft_type_hits=[
                sum(x["success"] for x in group if x["expanded"] == i) for i in (0, 1)
            ],
            must_rewrite=sum(x["expanded"] != x["regime"] for x in group),
            rewrite_hits=sum(
                x["success"] for x in group if x["expanded"] != x["regime"]
            ),
            pairs=len(pairs),
            both=sum(a["success"] * b["success"] for a, b in pairs),
            changed=sum(a["formula"] != b["formula"] for a, b in pairs),
            statuses=dict(Counter(x["status"] for x in group)),
        )
    return summary


def report(data, isolation):
    rows = score(data)
    summary = {k: aggregate([r for r in rows if r["model"] == k]) for k in MODELS}
    summary["pooled"] = aggregate(rows)
    summary["contrasts"] = {}
    rng = np.random.default_rng(161215)
    idx = rng.integers(0, 18, size=(50000, 18))
    diffs = []
    for other in ("P", "N"):
        d = []
        for i in range(18):

            def success(arm):
                values = [
                    r["success"] for r in rows if r["arm"] == arm and r["metric"] == i
                ]
                assert len(values) == 8
                return statistics.mean(values)

            delta = success("G") - success(other)
            d.append(delta)
            diffs.append(dict(contrast="G-" + other, metric=i, delta=delta))
        x = np.array(d)
        interval = np.quantile(x[idx].mean(1), [0.0125, 0.9875])
        summary["contrasts"][other] = dict(
            delta=float(x.mean()),
            interval=interval.tolist(),
            triangle={k: float(x[i::3].mean()) for i, k in enumerate("rco")},
        )
    summary["gate"] = all(c["interval"][0] > 0 for c in summary["contrasts"].values())
    summary["isolation"] = isolation
    summary["tokens"] = {}
    for model in MODELS:
        summary["tokens"][model] = {}
        for arm in ARMS:
            g = [r for (k, _, a), r in data.items() if k == model and a == arm]
            summary["tokens"][model][arm] = dict(
                calls=len(g),
                inputs=sum(len(r["input"]) for r in g),
                outputs=sum(len(r["output"]) for r in g),
                mean_used=statistics.mean(r["used"] for r in g),
                mean_padding=statistics.mean(r["pad"] for r in g),
            )
    return summary, rows, diffs


def main():
    RESULTS.mkdir(exist_ok=True)
    archive()
    data, audit = load()
    summary, rows, diffs = report(data, audit)
    write("summary.json", summary)
    csvfile("formula.csv", rows)
    csvfile("contrasts.csv", diffs)
    write("tasks.json", tasks())
    write(
        "prompts.json",
        [
            dict(model=m, id=t["id"], arm=a, parts=prompt(m, t, a))
            for m in MODELS
            for t in tasks()
            for a in ARMS
        ],
    )
    ctrl, raw = archive_control()
    write("controls.json", ctrl)
    csvfile("disclosures.csv", raw)
    save_natural()
    names = [REPO / f"benchmarks/airline_outcomes_{y}.json" for y in (2024, 2025)]
    names += [REPO / "benchmarks/airline_inputs_2025.json"]
    names += [
        REPO / f"docs/experiments/price-volume-profit/{y}/predictions.json"
        for y in (2024, 2025)
    ]
    names += [V4 / x for x in ("tasks.py", "generate.py", "fetch.py", "decode_text.py")]
    names += [HERE / "hypotheses.json", ARCHIVE]
    write(
        "sources.json",
        {
            p.relative_to(REPO).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in names
        },
    )


if __name__ == "__main__":
    main()
