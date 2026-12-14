"""Post-hoc diagnostics. Keep identifiability tests separate from outcome forecasting."""

from collections import Counter, defaultdict
from csv import DictReader
from statistics import mean

from research import (
    airline_twins as tw,
    airline_generation as gen,
    identification_audit,
)
from research.statement_evaluation import write_csv
from research.counterfactual_run import write_once


def no_cue(packet):
    return packet | {
        "current": {k: v for k, v in packet["current"].items() if k != "load_pct"}
    }


def assess(answer, truth):
    denom = abs(truth["first_m"] + truth["second_m"])
    errors = [abs(answer[k] - truth[k]) / denom for k in ("first_m", "second_m")]
    good = answer["winner"] == truth["winner"]
    return dict(
        correct=good,
        both=good and max(errors) <= 0.15,
        maximum_error=max(errors),
        inconsistent=(answer["winner"] == "first")
        != (abs(answer["first_m"]) > abs(answer["second_m"])),
    )


def twins(batches, answers):
    twins = defaultdict(list)
    rows = []
    for i, b in enumerate(batches):
        for j, row in enumerate(b):
            data, truth = row["data"], row["truth"]
            twins[row["pair"]].append((i, data, truth))
            available = {m: answers[f"batch{i}-{m}"][f"Q{j}"] for m in tw.PROMPTS}
            available["solver"] = tw.solve(data)
            for m, ans in available.items():
                metrics = assess(ans, truth)
                rows.append(
                    dict(
                        pair=row["pair"],
                        side=row["side"],
                        issuer=row["issuer"],
                        kind=row["kind"],
                        batch=i,
                        slot=j,
                        method=m,
                        **ans,
                        truth=truth["winner"],
                        target_first=truth["first_m"],
                        target_second=truth["second_m"],
                        **metrics,
                    )
                )
    for pair in twins.values():
        (i, x, a), (j, y, b) = pair
        if not (i != j and no_cue(x) == no_cue(y) and a["winner"] != b["winner"]):
            raise ValueError("invalid twin design")
    by = defaultdict(list)
    for r in rows:
        by[r["pair"], r["method"]].append(r)
    pairs = []
    for (key, m), (a, b) in by.items():
        pairs.append(
            dict(
                pair=key,
                method=m,
                issuer=a["issuer"],
                kind=a["kind"],
                sides=a["correct"] + b["correct"],
                pair_ok=a["correct"] and b["correct"],
                both=a["both"] and b["both"],
                reversed=not (a["correct"] or b["correct"]),
                same=a["winner"] == b["winner"],
            )
        )
    counts = {}
    for kind in ("all", "revenue", "cost"):
        counts[kind] = {}
        for m in (*tw.PROMPTS, "solver"):
            subset = [
                p for p in pairs if p["method"] == m and kind in (p["kind"], "all")
            ]
            counts[kind][m] = dict(
                n=len(subset),
                **{
                    k: sum(p[k] for p in subset)
                    for k in ("sides", "pair_ok", "both", "reversed", "same")
                },
            )
    for metric in ("pair_ok", "both"):
        values = [
            mean(
                float(p[metric])
                for p in pairs
                if p["issuer"] == s and p["method"] == "economic"
            )
            - mean(
                float(p[metric])
                for p in pairs
                if p["issuer"] == s and p["method"] == "direct"
            )
            for s in gen.ISSUERS
        ]
        counts[metric] = identification_audit.paired(values, "twins" + metric)
    return rows, pairs, counts


def directional(rows):
    audit = {}
    for k in ("total", "op"):
        sign = k + "_actual"
        truth = [r[sign] for r in rows if r["method"] == "economic"]
        out = [x for x in truth if x != "base"]
        entry = dict(classes=dict(Counter(truth)), outside=len(out))
        for m in ("direct", "economic", "carry", "prior", "always_bear", "always_bull"):
            data = [
                r
                for r in rows
                if r["method"] == ("economic" if m.startswith("always") else m)
                and r[sign] != "base"
            ]
            q = [
                (
                    float(m == "always_bull")
                    if m.startswith("always")
                    else float(r[k + "_q"])
                )
                for r in data
            ]
            y = [int(z[sign] == "bull") for z in data]
            if y != [int(z == "bull") for z in out]:
                raise ValueError("misaligned companies")
            credit = [
                0.5 if p == 0.5 else int((p > 0.5) == v)
                for p, v in zip(q, y, strict=True)
            ]
            entry[m] = dict(
                correct=sum(credit),
                brier=mean((p - v) ** 2 for p, v in zip(q, y, strict=True)),
                balanced=(
                    mean(mean(h for h, v in zip(credit, y) if v == j) for j in (0, 1))
                    if len(set(y)) == 2
                    else None
                ),
            )
        audit[k] = entry
    return audit


def main():
    batches, answers = tw.run(limit=0)
    rows, pairs, summary = twins(batches, answers)
    with (gen.ROOT / "scores.csv").open(encoding="utf-8") as fp:
        scores = directional(list(DictReader(fp)))
    print(summary["all"], scores)
    write_once(tw.ROOT / "worlds.json", dict(batches=batches))
    write_once(tw.ROOT / "results.json", summary)
    write_csv(tw.ROOT / "scores.csv", rows)
    write_csv(tw.ROOT / "pairs.csv", pairs)
    write_once(gen.ROOT / "direction_audit.json", scores)


if __name__ == "__main__":
    main()
