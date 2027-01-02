"""Replay sealed answers only. Labels are used outside the forecaster."""
import json
import re
from math import isclose
from statistics import mean

from research_app.news_v11 import crps
from research_app.news_v14 import hybrid
from research_app.news_v15 import quality, route
from research.news_v14.score import integral
from .trial import ROOT, TERMS, build, digest, read


def predict(f, answers):
    h = f["歷史"]
    terms = TERMS[f["產業"]].split()
    native = hybrid(h, answers["native"])
    proposed = route(h, answers["proposal"], terms)
    masked = hybrid(h, answers["masked"])
    distributions = dict(native=native["native"], empirical=native["empirical"],
                         v14=native["hybrid"], statistical=proposed["statistical"],
                         proposal=proposed["proposed"], masked=masked["native"],
                         v15=proposed["v15"], guide=native["guide"])
    invalid = dict(native=native.get("error"), proposal=proposed["error"],
                   masked=masked.get("error"))
    return dict(distributions=distributions, invalid=invalid, regime=proposed["regime"],
                weight=proposed["ai_weight"], reason=proposed["reason"],
                quality=proposed["quality"])


def grams(s):
    text = re.sub(r"[^a-z\u3400-\u9fff]", "", s.lower())
    return {text[i:i+3] for i in range(len(text)-2)}


def diagnostics(cases, replies, arm):
    grounded = conditional = 0
    strings = []
    for r in cases:
        if r["invalid"][arm]:
            continue
        rows = json.loads(replies[r["keys"][arm]]["reply"])
        q = quality(rows, TERMS[r["sector"]].split())
        grounded += q["anchored"]
        conditional += q["testable"]
        strings.extend((r["cik"],grams(row[2])) for row in rows)
    overlap = [max((len(a & b)/max(1,len(a | b)) for d,b in strings if c!=d), default=0)
               for c,a in strings]
    return dict(grounded=grounded, conditional=conditional, total=len(cases)*3,
                valid=len(strings), overlap=mean(overlap) if overlap else None)


def summary(cases):
    if not cases:
        return None
    scores = [r["scores"] for r in cases]
    avg = {k:mean(s[k] for s in scores) for k in scores[0]}
    return dict(n=len(cases), mean_crps=avg,
                wins={k:sum(s["v15"] < s[k]-1e-10 for s in scores) for k in avg},
                ties={k:sum(abs(s["v15"]-s[k]) < 1e-10 for s in scores) for k in avg},
                ai_gain=avg["statistical"]-avg["v15"],
                evidence_gain=avg["masked"]-avg["proposal"],
                active=sum(r["weight"]>0 for r in cases),
                alerts=sum(r["regime"]["alert"] for r in cases))


def score():
    import tiktoken
    enc = tiktoken.get_encoding("o200k_base")
    m, replies = read("manifest.json"), read("seal.json")
    for f,h in m["files"].items():
        if digest((ROOT/f).read_text()) != h:
            raise ValueError("changed input "+f)
    prompts, labels = build(read("releases.json"))
    if prompts != read("prompts.json") or set(prompts) != set(replies):
        raise ValueError("case mismatch")
    cases = []
    for key,label in labels.items():
        answers = {}
        for arm,k in label["keys"].items():
            row = replies[k]
            if not digest(prompts[k]) == row["sha"] == m["hashes"][k]:
                raise ValueError("prompt mismatch")
            if len(enc.encode_ordinary(prompts[k])) != label["n"]:
                raise ValueError("input length mismatch")
            n = len(enc.encode_ordinary(row["reply"]))
            if n != row["tokens"] or (row["allowed"] and n>m["cap"]):
                raise ValueError("budget mismatch")
            answers[arm] = row["reply"] if row["allowed"] else ""
        f = json.loads(prompts[key].splitlines()[1])
        if f != json.loads(prompts[label["keys"]["proposal"]].splitlines()[1]):
            raise ValueError("unequal information")
        result = predict(f, answers)
        y = label["y"]
        scores = {}
        for k,d in result["distributions"].items():
            v = crps(d,y)
            if not isclose(v, integral(d,y), abs_tol=1e-10):
                raise ArithmeticError(k)
            scores[k] = v
        cases.append(dict(**label,sector=f["產業"],**result,scores=scores))
    sectors = sorted({r["sector"] for r in cases})
    arms = ("native","proposal","masked")
    return dict(seal=digest((ROOT/"seal.json").read_text()), all=summary(cases),
                by_sector={s:summary([r for r in cases if r["sector"]==s]) for s in sectors},
                exclusions={s:summary([r for r in cases if r["sector"]!=s])["ai_gain"] for s in sectors},
                by_alert={str(b):summary([r for r in cases if r["regime"]["alert"]==b])
                          for b in [False,True]},
                text={k:diagnostics(cases,replies,k) for k in arms},
                invalid={k:sum(bool(r["invalid"][k]) for r in cases) for k in arms},
                visible={k:sum(replies[r["keys"][k]]["tokens"] for r in cases) for k in arms},
                cases=cases)


if __name__ == "__main__":
    print(json.dumps(score(),ensure_ascii=False,allow_nan=False,indent=2))
