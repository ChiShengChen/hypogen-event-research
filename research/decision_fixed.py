"""One fixed question selected on the neutral control; descriptive transfer to both cues."""

from pathlib import Path
import csv, json
from research.decision_reveal import cache, prepare
from research.decision_inputs import (
    ROOT,
    receipt,
    fingerprint,
    panel,
    automotive,
    inputs,
)
from research.prior_probe import bit, digest, write_once
from research.revenue_identification import leaders
from research.decision_utility import save, proposals
from research.prior_score import read, assess

Q = "abs(P) >= B"


def transfer(limit=0, workers=1, plan=False):
    items = inputs()
    cases = {c["id"]: c for c in [*panel(), *automotive()]}
    refs = cache()
    main = json.loads((ROOT / "answers.json").read_text())
    for k, r in main.items():
        refs[tuple(k.split("-"))] = ("main", k)
    with (ROOT / "matrix.csv").open() as f:
        prior = {r["id"]: r for r in csv.DictReader(f) if r["question"] == Q}
    required = [
        dict(
            id=i, cue=c, letter=next(l for l, q in r["task"]["menu"].items() if q == Q)
        )
        for (i, c), r in items.items()
        if c != "none"
    ]
    jobs, ptr = prepare(items, required, cases, refs)
    jobs = {"fixed-" + k: v for k, v in jobs.items()}
    write_once(
        ROOT / "fixed_plan.json",
        dict(
            selected_after_neutral=Q,
            requests=digest(jobs),
            batches=len(jobs),
            code=fingerprint(Path(__file__)),
            missing=sum(len(t) for _, t in jobs.values()),
        ),
    )
    print("batches:", len(jobs), flush=True)
    if plan:
        return
    obs = receipt(jobs, "fixed", limit, workers)
    result = []
    for (i, c), it in items.items():
        l = next(l for l, q in it["task"]["menu"].items() if q == Q)
        if c == "none":
            b = prior[i]
            name, item = b["receipt"], b["item"]
            p = dict(
                top=b["top"],
                feasible="".join(str(int(k in b["mask"])) for k in "PVMF"),
                Confidence=round(100 * float(b["confidence"])),
            )
        else:
            source, name, item = ptr[i, c, l]
            if source == "new":
                name = "fixed-" + name
                p = obs[name][item]
            elif name == "main":
                p = main[item]
                name, item = p["receipt"], p["item"]
            else:
                p = read("calls/" + name + ".json")["result"][item]
        t = cases[i]
        y = t["y"]
        a = bit(Q, y["P"], y["M"], max(abs(y["V"]), abs(y["F"])))
        possible = proposals(it["task"], t["scale"])[l]["yes" if a else "no"][
            "examples"
        ]
        result.append(
            dict(
                id=i,
                source=it["source"],
                cue=c,
                quarter=t["quarter"],
                receipt=name,
                item=item,
                answer=int(a),
                actual=leaders(y),
                **assess(p, leaders(y), "".join(possible))
            )
        )
    save(ROOT / "fixed.csv", result)


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--plan", action="store_true")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--workers", type=int, default=1)
    transfer(**vars(p.parse_args()))
