"""An open structural scenario graph. Links are assumptions unless measured."""

from dataclasses import dataclass
from math import isclose, isfinite, prod

from .reasoning_lab import check


@dataclass(frozen=True)
class Shock:
    """One hypothesized driver can affect several intermediate variables."""

    sales_ratio: float = 1.0
    margin_delta: float = 0.0
    expense_delta: float = 0.0

    def __post_init__(self):
        if self.sales_ratio <= 0 or not all(
            isfinite(x)
            for x in (self.sales_ratio, self.margin_delta, self.expense_delta)
        ):
            raise ValueError("invalid scenario")


class CausalGraph:
    """Multiplicative sales drivers, additive gross margin and net operating burden.

    The residual closes the observed books. Interventions never refit it.
    """

    def __init__(self, old, current, drivers):
        self.base = dict(check(old))
        self.current = dict(check(current))
        self.drivers = dict(drivers)
        self.nodes = {
            "R": "sales",
            "M": "gross margin",
            "E": "net operating burden",
            "G": "gross profit",
            "O": "operating income",
        }
        self.edges = [("R", "G"), ("M", "G"), ("G", "O"), ("E", "O")]
        for name, s in self.drivers.items():
            if (
                not isinstance(name, str)
                or not name.strip()
                or name in self.nodes
                or name == "residual"
                or not isinstance(s, Shock)
            ):
                raise ValueError("invalid driver")
            self.nodes[name] = "assumed driver"
            self.edges.extend(
                (name, k)
                for k, active in (
                    ("R", s.sales_ratio != 1),
                    ("M", s.margin_delta != 0),
                    ("E", s.expense_delta != 0),
                )
                if active
            )
        self.nodes["residual"] = "unexplained change"
        self.edges.extend(("residual", k) for k in ("R", "M", "E"))
        self.start_margin = 1 - old["C"] / old["R"]
        self.residual = Shock(
            current["R"] / old["R"] / prod(x.sales_ratio for x in drivers.values()),
            1
            - current["C"] / current["R"]
            - self.start_margin
            - sum(x.margin_delta for x in drivers.values()),
            current["E"] - old["E"] - sum(x.expense_delta for x in drivers.values()),
        )
        actual = self.do()
        if not all(isclose(actual[k], current[k], abs_tol=1e-5) for k in "RCEO"):
            raise ValueError("does not reconcile")

    def do(self, *remove):
        if not set(remove) <= set(self.drivers):
            raise ValueError("unknown intervention")
        remaining = [self.residual] + [
            v for k, v in self.drivers.items() if k not in remove
        ]
        r = self.base["R"] * prod(x.sales_ratio for x in remaining)
        m = self.start_margin + sum(x.margin_delta for x in remaining)
        e = self.base["E"] + sum(x.expense_delta for x in remaining)
        g = r * m
        result = {"R": r, "M": m, "E": e, "G": g, "O": g - e, "C": r - g}
        if not all(map(isfinite, result.values())) or m > 1 + 1e-10 or r <= 0:
            raise ValueError("impossible accounting intervention")
        return result

    def interaction(self, left, right):
        if left == right:
            raise ValueError("need distinct drivers")
        return (
            self.do()["O"]
            - self.do(left)["O"]
            - self.do(right)["O"]
            + self.do(left, right)["O"]
        )

    def export(self):
        return {
            "nodes": self.nodes,
            "edges": [list(e) for e in self.edges],
            "residual": vars(self.residual),
            "drivers": {k: vars(v) for k, v in self.drivers.items()},
            "observed": self.do(),
            "without": {k: self.do(k) for k in self.drivers},
            "interactions": [
                [a, b, self.interaction(a, b)]
                for a in self.drivers
                for b in self.drivers
                if a < b
            ],
            "identified": False,
        }


def bridge(old, new):
    check(old)
    check(new)
    m = 1 - old["C"] / old["R"]
    dm = 1 - new["C"] / new["R"] - m
    dr = new["R"] - old["R"]
    terms = {
        "scale": dr * m,
        "margin": old["R"] * dm,
        "interaction": dr * dm,
        "burden": old["E"] - new["E"],
    }
    return {
        "growth_pct": 100 * dr / old["R"],
        "gross_margin_pp": 100 * dm,
        "operating_change": new["O"] - old["O"],
        "terms": terms,
    }


def scenarios(old, new, driver="sales movement"):
    """Illustrate one attribution and an observationally equivalent residual-only explanation."""
    if driver in {"gross margin movement", "expense movement"}:
        raise ValueError("ambiguous driver")
    b = bridge(old, new)
    model = CausalGraph(
        old,
        new,
        {
            driver: Shock(sales_ratio=new["R"] / old["R"]),
            "gross margin movement": Shock(margin_delta=b["gross_margin_pp"] / 100),
            "expense movement": Shock(expense_delta=-b["terms"]["burden"]),
        },
    )
    return {
        "bridge": b,
        "conditional": model.export(),
        "alternative_without_driver": CausalGraph(old, new, {}).do(),
        "assumption": "assign the entire sales movement to this driver for sensitivity only",
    }
