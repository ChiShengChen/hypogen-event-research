"""Verify frozen inputs, then replay shared answers against host-only labels."""
import json
from math import isclose
from statistics import mean

from research_app.news_v11 import crps
from research_app.news_v14 import hybrid
from research_app.news_v14_audit import arithmetic
from .trial import ROOT, build, digest, read

ARMS = ("native", "calibrated", "hybrid", "empirical", "guide")


def integral(dist, y):
    # Independent CDF integral, including ties and observations beyond support.
    grid = sorted({y, *(x for p, x in dist)})
    return sum((b-a) * (sum(p for p,x in dist if x <= a) - int(y <= a))**2
               for a,b in zip(grid,grid[1:]))


def summary(cases):
    deltas = [r["scores"]["hybrid"] - r["scores"]["native"] for r in cases]
    return dict(n=len(cases), invalid=sum("error" in r["forecast"] for r in cases),
                mean_crps={k:mean(r["scores"][k] for r in cases) for k in ARMS},
                delta=mean(deltas), wins=sum(x < 0 for x in deltas),
                losses=sum(x > 0 for x in deltas))


def score():
    import tiktoken
    enc = tiktoken.get_encoding("o200k_base")
    manifest, replies = read("manifest.json"), read("seal.json")
    for f,h in manifest["files"].items():
        if digest((ROOT/f).read_text()) != h:
            raise ValueError("changed input "+f)
    prompts, labels = build(read("releases.json"))
    if prompts != read("prompts.json") or set(prompts) != set(replies):
        raise ValueError("case mismatch")
    cases = []
    for key, prompt in prompts.items():
        row = replies[key]
        if not digest(prompt) == row["sha"] == manifest["hashes"][key]:
            raise ValueError("answer mismatch")
        n = len(enc.encode_ordinary(row["reply"]))
        if n != row["tokens"] or (row["allowed"] and n > manifest["cap"]):
            raise ValueError("budget mismatch")
        history = json.loads(prompt.splitlines()[-1])
        f = hybrid(history, row["reply"] if row["allowed"] else "")
        if "error" not in f:
            f["arithmetic"] = arithmetic(history, json.loads(row["reply"]))
        y = labels[key]["y"]
        scores = {k:crps(f[k],y) for k in ARMS}
        for k,v in scores.items():
            if not isclose(v,integral(f[k],y),abs_tol=1e-10):
                raise ArithmeticError(k)
        cases.append(dict(key=key, **labels[key], forecast=f, scores=scores))
    return dict(seal=digest((ROOT/"seal.json").read_text()),
                all=summary(cases),
                by_cik={c:summary([r for r in cases if r["cik"]==c])
                        for c in sorted({r["cik"] for r in cases})}, cases=cases)


if __name__ == "__main__":
    print(json.dumps(score(), ensure_ascii=False, allow_nan=False, indent=2))
