"""Post-hoc share denominator sensitivity across every arm. Do not replace the primary analysis."""

import argparse
from decimal import Decimal as D
from statistics import mean

from research_app.economic_forecast import share_review

from .study import HERE, OLD, PANELS24, fmt, read, save, v


def audit(panel):
    root = (HERE if panel == "transfer" else OLD) / panel
    inputs = read(root / "inputs.json")["cases"]
    forecasts = read(HERE / panel / "locked.json")["cases"]
    actual = read(root / "outcomes.json")
    checks, errors = {}, {}
    for t, r in forecasts.items():
        book = v.Snapshot.model_validate(inputs[t])
        event, _, base, _ = v.context(book.quarters, book.quarters[-1].published, None)
        check = share_review(event.shares, base.shares, D(r["models"]["v24"]["eps"]) * base.shares)
        if check["review"]:
            checks[t] = check
        for k, p in r["models"].items():
            y = D(p["eps"])
            candidate = y * base.shares / event.shares if check["review"] else y
            errors.setdefault(k, []).append(abs(candidate - D(actual[t]["eps"])))
    return dict(n=len(inputs), flagged=checks, post_hoc_mae={k: fmt(mean(err)) for k, err in errors.items()})


def run():
    return {panel: audit(panel) for panel in PANELS24}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["save", "verify"])
    output = run()
    if parser.parse_args().action == "save":
        save(HERE / "share_audit.json", output)
    elif read(HERE / "share_audit.json") != output:
        raise ValueError("Share audit changed")
    print(output["transfer"])
