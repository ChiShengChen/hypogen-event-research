"""Interactive, outcome-blind front end for the two-measurement planner."""

from itertools import combinations
from math import isfinite

from .active_contrasts import evaluate, plan
from .source_shift import monitor


def enumerate_tests(settings, limit=1):
    """Generate within-traffic single-switch experiments on a feasible state list."""
    if type(limit) not in (int, float) or not isfinite(limit) or limit < 0:
        raise ValueError("invalid measurement bound")
    if any(
        not isinstance(s, str) or len(s) != 5 or set(s) - set("01") for s in settings
    ):
        raise ValueError("expected feasible ABCDZ strings")
    if len(set(settings)) != len(settings):
        raise ValueError("duplicate feasible setting")
    tests = [
        [a, b, limit]
        for a, b in combinations(sorted(settings), 2)
        if a[-1] == b[-1] and sum(i != j for i, j in zip(a, b, strict=True)) == 1
    ]
    if not 2 <= len(tests) <= 32:
        raise ValueError("need 2 to 32 feasible tests, narrow or expand the design")
    return tests


def step(case, readings=()):
    """After 0 or 1 measurements propose the next. At 2 return the final bounds."""
    if set(case) - {"deploy", "seen", "menu", "closed", "reports", "settings", "limit"}:
        raise ValueError("only pre-test fields allowed")
    if ("menu" in case) == ("settings" in case) or ("limit" in case and "menu" in case):
        raise ValueError("supply menu or settings with an optional limit")
    menu = (
        case["menu"]
        if "menu" in case
        else enumerate_tests(case["settings"], case.get("limit", 1))
    )
    if not 2 <= len(menu) <= 32 or len(readings) > 2:
        raise ValueError("invalid design or budget")
    if ("closed" in case) != ("reports" in case):
        raise ValueError("traffic audit requires both closed and reports")
    watch = monitor(case["closed"], case["reports"]) if "closed" in case else None
    p = watch["probability"] if watch else 0.5
    seen = list(case["seen"])
    used = []
    stages = []
    for t in range(len(readings) + 1):
        if t == 2:
            break
        decision = plan(seen, menu, case["deploy"], used=used, budget=2 - t, p_high=p)
        stages.append(decision)
        if t < len(readings):
            k, y = readings[t]
            if type(k) != int or not 1 <= k <= len(menu) or k in used:
                raise ValueError("repeated or unknown test")
            a, b, c = menu[k - 1]
            used.append(k)
            seen.append([a, b, y, c])
    pick = stages[-1]["pick"] if len(used) < 2 else None
    return {
        "menu": menu,
        "traffic": watch,
        "used": used,
        "remaining": 2 - len(used),
        "next": None if pick is None else {"test": pick, "measure": menu[pick - 1]},
        "stages": stages,
        "bounds": evaluate(seen, case["deploy"]),
    }
