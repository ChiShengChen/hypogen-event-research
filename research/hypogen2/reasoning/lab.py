"""Bridge trusted local release proofs to a conditional hypothesis run."""

from decimal import Decimal
from pathlib import Path

from research_app.filing_search import search
from research_app.reasoning_lab import reason


def local_fetch(folder, meta):
    path = (Path(folder) / meta["file"]).resolve()
    if not path.is_relative_to(Path(folder).resolve()) or not path.is_file():
        raise ValueError("not an archive member")
    if path.stat().st_size > 8_000_000:
        raise ValueError("oversized release")
    return path.read_bytes()


def run(packet, folder):
    data = packet["levels"]
    costs = packet.get("costs", {})
    primary = reason(data, costs=costs)
    result = {"unconditional": primary, "conditional": None}
    if "filing" not in packet:
        return result
    case = packet["filing"]
    if (case["ticker"], case["target"]["period_end"], case["as_of"]) != (
        packet["ticker"],
        packet["period_end"],
        packet["as_of"],
    ) or packet["unit"] != "USD_millions":
        raise ValueError("forecast and filing metadata differ")
    audit = search(case, lambda m: local_fetch(folder, m), **packet.get("budget", {}))
    result["filing_search"] = audit
    if audit["proof"] is None:
        return result
    p = audit["proof"]
    center = Decimal(str(data["anchor"]["R"])) * 1_000_000
    width = Decimal(str(data["prior"]["R"])) * 10_000

    def category(value):
        x = Decimal(value)
        return (
            "below" if x < center - width else "above" if x > center + width else "near"
        )

    low, high = map(category, (p["new_low"], p["new_high"]))
    if low != high:
        result["condition"] = "straddles_boundary"
    else:
        result["condition"] = "if_revenue_guidance_holds"
        result["conditional"] = reason(data, observed={"R": low}, costs=costs)
    return result
