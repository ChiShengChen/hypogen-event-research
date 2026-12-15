"""Post hoc A/B diagnostic. The results are read from the two saved logits only."""

from statistics import mean
import json
from math import isfinite
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo

from design import HERE, MODELS
from recognition import trials


def summarize(rows):
    base = list(trials())
    assert len(rows) == len(base) == 108
    for r, expected in zip(rows, base, strict=True):
        assert all(r[k] == v for k, v in expected.items())
        assert len(r["ids"]) == 192 and isfinite(r["A"]) and isfinite(r["B"])
        assert len(set(r["labels"])) == 2
    converted = []
    for i in range(0, 108, 3):
        n, a, b = rows[i : i + 3]
        assert (
            a["pad"] == b["pad"]
            and sum(x != y for x, y in zip(a["ids"], b["ids"])) == 2
        )
        compact = [int(r["A"] < r["B"]) == r["flip"] for r in (n, a, b)]
        delta = (1 - 2 * a["flip"]) * ((a["A"] - a["B"]) - (b["A"] - b["B"]))
        converted.append(
            dict(
                metric=a["measure"],
                flip=a["flip"],
                delta=delta,
                neutral_compact=compact[0],
                g0_compact=compact[1],
                g1_compact=compact[2],
                switch=compact[1] and not compact[2],
                wrong_switch=compact[2] and not compact[1],
                correct=int(compact[1]) + int(not compact[2]),
            )
        )
    both = [
        converted[i]["switch"] and converted[i + 1]["switch"] for i in range(0, 36, 2)
    ]
    movements = [
        mean([converted[i]["delta"], converted[i + 1]["delta"]])
        for i in range(0, 36, 2)
    ]
    right = sum(c["correct"] for c in converted)
    return dict(
        accuracy_count=right,
        swapped_count=72 - right,
        flat_count=36,
        n=72,
        choose_A=sum(r["A"] >= r["B"] for r in rows if r["arm"] != "N"),
        switches=sum(x["switch"] for x in converted),
        switch_denominator=36,
        reversed_switches=sum(x["wrong_switch"] for x in converted),
        robust=sum(both),
        measures=18,
        positive_margin=sum(m > 0 for m in movements),
        avg_margin=mean(movements),
        by_order=converted,
    )


def collect():
    path = HERE / "results/choice.zip"
    if not path.exists():
        files = [HERE / f"logs/choice-{m}.txt" for m in MODELS]
        for p in files:
            summarize(json.loads(p.read_text()))
        with ZipFile(path, "x") as z:
            for p in files:
                z.writestr(
                    ZipInfo(p.stem + ".json"),
                    p.read_bytes(),
                    compress_type=ZIP_DEFLATED,
                )
    with ZipFile(path) as z:
        data = {m: summarize(json.loads(z.read(f"choice-{m}.json"))) for m in MODELS}
    (HERE / "results/choice.json").write_text(json.dumps(data, indent=2) + "\n")
    for k, row in data.items():
        print(k, {key: value for key, value in row.items() if key != "by_order"})


if __name__ == "__main__":
    collect()
