"""Exploratory price-only threshold with deterministic protection against PK losses."""

from research.decision_inputs import automotive
from research.decision_utility import save
from research.issuer_transfer import normalize, raw
from research.magnitude_control import fixed_pk
from research.magnitude_transfer import ROOT, SOURCE, ticks, KEYS
from research.revenue_identification import leaders
from research.revenue_panel import packet, panel
import csv


def alternative(x):
    """Return a sign and a lower bound on twice the signed price, or keep PK."""
    v, f = (x[k][0] for k in "VF")
    lo, hi = (s - v - f for s in x["sum"])
    b = max(abs(v), abs(f))
    if lo > 2 * b:
        return 1, lo
    if hi < -2 * b:
        return -1, -hi
    return None


def price_bit(x, p):
    rule = alternative(x)
    if rule is None:
        return abs(p) >= max(abs(x[k][0]) for k in "VF")
    sign, lower = rule
    return 2 * sign * p >= lower


def read_bit(x, answer):
    if alternative(x) is None:
        return fixed_pk(x, answer)
    return "P" if answer else "M"


def cohorts():
    for group, records in (("consumer", panel()), ("auto", automotive())):
        for r in records:
            yield group, r
    for i, r in normalize(raw())[0].items():
        yield "previous_transfer", dict(id=i, **r)
    with SOURCE.open() as f:
        for r in csv.DictReader(f):
            if not all(r[k] for k in KEYS):
                continue
            y = {k: ticks(r[k]) for k in KEYS}
            name = "tail" if max(abs(y[k]) for k in "PM") > 200 else "new"
            yield name, dict(id=r["id"], y=y, total=sum(y.values()), scale=10, eps=3)


def rows():
    for group, r in cohorts():
        y = r["y"]
        x = packet(
            r,
            "VF",
            bound=100 if group == "tail" else (8 if group == "consumer" else 20),
        )
        a = alternative(x)
        p = y["P"]
        b = max(abs(y["V"]), abs(y["F"]))
        base = fixed_pk(x, abs(p) >= b)
        ans = price_bit(x, p)
        new = read_bit(x, ans)
        h = leaders(y)
        if (base in h and new not in h) or not x["sum"][0] <= sum(y.values()) <= x[
            "sum"
        ][1]:
            raise ValueError(r)
        yield dict(
            cohort=group,
            id=r["id"],
            actual=h,
            changed_query=int(a is not None),
            query="abs(P)" if a is None else ("P" if a[0] == 1 else "-P"),
            min_pp=(b if a is None else a[1] / 2) / r["scale"],
            answer=int(ans),
            pk=base,
            decision=new,
            pk_hit=int(base in h),
            hit=int(new in h),
        )


if __name__ == "__main__":
    data = list(rows())
    save(ROOT / "bound.csv", data)
    for g in dict.fromkeys(r["cohort"] for r in data):
        t = [r for r in data if r["cohort"] == g]
        print(
            g,
            len(t),
            [sum(r[k] for r in t) for k in ("changed_query", "pk_hit", "hit")],
        )
