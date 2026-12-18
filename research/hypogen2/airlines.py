"""Retrospective arithmetic on the first archived airline question per issuer-year.

Only settle candidate.metric against its own two thresholds. A branch is not a
prediction, a test of a secondary clause, or evidence for an upstream cause.
"""

import json
from datetime import date
from decimal import Decimal, localcontext
from fractions import Fraction
from zipfile import ZipFile

from research.quality_cost_v1 import design
from research_app.enrichment import digest

from .cases import AIRLINES, ROOT, cases

# SHA-256 of ordered [case row, raw candidate] pairs. The case-specific formulas
# below require re-review if any text, threshold, card projection or pointer changes.
QUESTIONS_SHA256 = "defe9d688133e8f752738f5e181f94da5f176d60eaffddd3e94abca2fb4d5f52"


def _questions():
    events = dict(design.events())
    records = []
    with ZipFile(ROOT / AIRLINES) as archive:
        for row in cases():
            key = row["id"]
            if key not in events:
                continue
            output = json.loads(archive.read(f"outputs/{key}-v6.json"))
            packet_hash = design.digest(design.packet(events[key]))
            if output["input_hash"] != packet_hash:
                raise ValueError(f"{key} input differs from the archived event")
            member = f"calls/{output['trace'][-1]}.json"
            candidate = json.loads(archive.read(member))["answer"]["candidates"][0]
            records.append((row, candidate, packet_hash))
    if digest([[row, candidate] for row, candidate, _ in records]) != QUESTIONS_SHA256:
        raise ValueError("Archived airline questions changed. Recheck the formulas.")
    return records


def _load(kind):
    rows = {}
    for year in (2024, 2025):
        path = ROOT / "benchmarks" / f"airline_{kind}_{year}.json"
        for row in json.loads(path.read_bytes()):
            key = f"{year}-{row['issuer']}"
            if row["year"] != year or key in rows:
                raise ValueError(f"Invalid or duplicate filing for {key}")
            rows[key] = row
    return rows


def _validate(base, outcome):
    year, ticker = base["year"], base["issuer"]
    prior, current = base["prior_source"], outcome["source"]
    if (year, ticker) != (outcome["year"], outcome["issuer"]):
        raise ValueError("Filing does not match the question")
    cutoff = date.fromisoformat(base["cutoff"])
    if not (
        date(year - 1, 6, 30)
        < date.fromisoformat(prior["reported"])
        < date(year - 1, 10, 1)
        and date(year, 3, 31) < cutoff < date(year, 6, 30)
        and base["q1_source"]["reported"] == base["cutoff"]
        and date(year, 6, 30)
        < date.fromisoformat(current["reported"])
        < date(year, 10, 1)
    ):
        raise ValueError("Filing outside its expected disclosure window")
    for source, y in ((prior, year - 1), (current, year)):
        url = source["url"]
        if not (
            url.startswith("https://www.sec.gov/Archives/")
            and url.endswith(f"/{ticker.lower()}-{y}0630.htm")
        ):
            raise ValueError("Unexpected Q2 filing URL")
    for data in (base["q2_prior"], outcome["actual"]):
        if not all(
            type(data.get(k)) is int for k in ("passenger", "rpm", "asm", "total")
        ) or not (
            0 < data["rpm"] <= data["asm"] and 0 < data["passenger"] <= data["total"]
        ):
            raise ValueError("Invalid Q2 financial or traffic data")


def _metric(key, prior, observed):
    """Return the archived primary statistic and its exact required operands.

    P = passenger revenue in USD millions, R = RPM and S = ASM in millions.
    Subscript 0 denotes prior Q2. Compute the sign before any formatting.
    """
    both = ("passenger", "rpm")
    miles, money = "百萬英里", "百萬美元"
    r = observed["rpm"]
    if key == "2025-AAL":
        return Fraction(r - prior["rpm"]), "R − R₀", miles, ("rpm",), ("rpm",)
    p0 = prior["passenger"]
    if key == "2025-DAL":
        gap = r - Fraction(p0 * r, observed["passenger"])
        return gap, "R − P₀/(P/R)", miles, ("passenger",), both
    r0 = prior["rpm"]
    y0 = Fraction(p0, r0)
    if key == "2025-UAL":
        load = (r - observed["asm"] * Fraction(r0, prior["asm"])) * y0
        return load, "(R − S×R₀/S₀)×P₀/R₀", money, (*both, "asm"), ("rpm", "asm")
    volume = (r - r0) * y0
    if key == "2025-ALK":
        return volume, "(R−R₀)×P₀/R₀", money, both, ("rpm",)
    contribution = observed["passenger"] - r * y0
    if key == "2024-DAL":
        return contribution / r, "P/R − P₀/R₀", "美元/RPM", both, both
    if key == "2024-LUV":
        return contribution - volume, "P − R×P₀/R₀ − (R−R₀)×P₀/R₀", money, both, both
    return contribution, "P − R×P₀/R₀", money, both, both


def replay():
    """Check the frozen questions before loading any Q2 outcomes."""
    questions = _questions()
    inputs, outcomes = _load("inputs"), _load("outcomes")
    results = []
    for row, candidate, packet_hash in questions:
        key, card = row["id"], row["card"]
        base, outcome = inputs[key], outcomes[key]
        _validate(base, outcome)
        prior, observed = base["q2_prior"], outcome["actual"]
        value, formula, unit, before, after = _metric(key, prior, observed)
        with localcontext() as ctx:
            ctx.prec = 30
            display = format(
                Decimal(value.numerator) / Decimal(value.denominator), ".10f"
            )
        expected = candidate["expected"]
        results.append(
            {
                "id": key,
                "card_id": card["id"],
                "question": card["question"],
                "card_sha256": digest(card),
                "candidate_source": row["source"],
                "candidate_sha256": digest(candidate),
                "input_sha256": packet_hash,
                "metric": candidate["metric"],
                "formula": formula,
                "expected": expected,
                "alternative": candidate["alternative"],
                "actual": display.rstrip("0").rstrip("."),
                "exact": str(value),
                "unit": unit,
                "met": {"<0": value < 0, ">0": value > 0}[expected],
                "prior": {k: prior[k] for k in before},
                "observed": {k: observed[k] for k in after},
                "prior_source": base["prior_source"]["url"],
                "prior_reported": base["prior_source"]["reported"],
                "cutoff": base["cutoff"],
                "source": outcome["source"]["url"],
                "reported": outcome["source"]["reported"],
                "confounder": candidate["test"]["confounder"],
            }
        )
    return results
