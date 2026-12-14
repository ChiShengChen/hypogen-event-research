"""Deterministic controls. Decoders receive only visible ranges and one true bit."""

from math import fsum
from collections import Counter
import csv

from research.decision_utility import mass, worlds, action, save
from research.magnitude_transfer import ROOT, SOURCE, PRICE, read_cases, ticks
from research.prior_probe import bit, KEYS
from research.revenue_identification import leaders
from research.revenue_panel import packet

SIGN = "P > 0"


def decode(x, q=None, a=None):
    """No cue, issuer or ground truth in the decoder. Include every tied action."""
    if (q is None) != (a is None):
        raise ValueError("both question and answer are required")
    b = max(abs(x[k][0]) for k in "VF")
    ws = [w for w in worlds(x) if q is None or bit(q, w["P"], w["M"], b) == a]
    if not ws:
        raise ValueError("infeasible answer")
    weights = mass(ws, 10, 2)
    _, opts = action(ws, weights)
    result = dict(top=opts[0], optimal=opts, states=len(ws))
    for k in "PM":
        pos = fsum(v for w, v in zip(ws, weights, strict=True) if w[k] > 0)
        result[k + "_positive"] = int(pos > 0.5)
        result[k + "_prob"] = round(pos, 9)
    return result


def fixed_pk(x, answer):
    return "P" if answer else max("VF", key=lambda k: abs(x[k][0]))


def controls(cases):
    for i, r in cases.items():
        y = r["y"]
        b = max(abs(y["V"]), abs(y["F"]))
        x = packet(r, "VF", bound=20)
        actual = leaders(y)
        pk = fixed_pk(x, abs(y["P"]) >= b)
        if (pk in actual) != (actual != "M"):
            raise ValueError(i)
        row = dict(
            id=i,
            issuer=r["issuer"],
            year=r["year"],
            actual=actual,
            B_pp=b / 10,
            P_positive=int(y["P"] > 0),
            M_positive=int(y["M"] > 0),
            pk=pk,
            pk_hit=int(pk in actual),
        )
        for label, q in (("none", None), ("sign", SIGN), ("magnitude", PRICE)):
            a = bit(q, y["P"], y["M"], b) if q else None
            d = decode(x, q, a)
            row[label + "_answer"] = int(a) if q else ""
            row[label + "_hit"] = int(d["top"] in actual)
            for k in "PM":
                row[label + "_" + k + "_hit"] = int(
                    d[k + "_positive"] == row[k + "_positive"]
                )
            row.update({label + "_" + k: v for k, v in d.items()})
        yield row


def tails():
    """Exploratory sensitivity. No model is asked to extrapolate beyond its grid."""
    _, audit = read_cases()
    with SOURCE.open() as f:
        for r, status in zip(csv.DictReader(f), audit, strict=True):
            if status["status"] == "missing":
                continue
            y = {k: ticks(r[k]) for k in KEYS}
            b = max(abs(y["V"]), abs(y["F"]))
            k = max("VF", key=lambda j: abs(y[j]))
            actual = leaders(y)
            out = dict(id=r["id"], status=status["status"], actual=actual)
            for pair in ("PK", "MK", "PM"):
                l, h = pair.replace("K", k)
                top = l if abs(y[l]) >= abs(y[h]) else h
                out[pair] = int(top in actual)
            # |P+M| > 2B implies a hidden leader, even with the +/- 3 tick uncertainty.
            out["forced_hidden"] = int(abs(y["P"] + y["M"]) - 3 > 2 * b)
            out["switch"] = out["PM" if out["forced_hidden"] else "PK"]
            if out["switch"] < out["PK"]:
                raise ValueError("coverage guarantee violated")
            yield out


def run_controls():
    a = list(controls(read_cases()[0]))
    b = list(tails())
    save(ROOT / "controls.csv", a)
    save(ROOT / "tails.csv", b)
    print(len(a), Counter(r["actual"] for r in a))
    for label in ("none", "sign", "magnitude"):
        print(
            label, [sum(r[label + s] for r in a) for s in ("_hit", "_P_hit", "_M_hit")]
        )
    for subset in (a, b):
        print(
            len(subset),
            Counter(r["issuer"] if "issuer" in r else r["status"] for r in subset),
        )
    for status in ("ok", "outside", "all"):
        t = [r for r in b if status == "all" or r["status"] == status]
        print(
            status,
            len(t),
            {
                k: sum(r[k] for r in t)
                for k in ("PK", "MK", "PM", "forced_hidden", "switch")
            },
        )


if __name__ == "__main__":
    run_controls()
