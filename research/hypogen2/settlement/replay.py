"""Post-hoc mechanism checks. No previous proposals, human ratings or keys in the generator."""

import argparse
import calendar
from hashlib import sha256
from pathlib import Path

from research.hypogen2.p4.design import digest, read, require, write
from research.hypogen2.quantities.replay import old_direct, old_focus
from research_app import settlement, settlement_math
from research_app.earnings import EarningsError

HERE = Path(__file__).resolve().parent
EVENTS_SHA = "dc74fb2cf2b1c7ca067681c410c24512ebe4410b054e28f881f9490a44ef8fd3"

# Synthetic arithmetic expectations, defined separately from the contract parser.
EXPECTED = {
    "36a": ("energy", "0.1"),
    "36b": ("peak", "-0.05"),
    "43a": ("brand", "4.4"),
    "43b": ("store", "-2.6"),
    "51a": ("monthly", "-30"),
    "51b": ("interval", "30"),
    "58a": ("individual", "40"),
    "58b": ("joint", "-20"),
}


def report(event):
    return {
        "event_text": event["event"],
        "target": event["issuer"],
        "horizon": event["period"],
    }


def synthetic(rule, now):
    if rule in ("energy", "peak"):
        # Calendar quarters with repeated billing profiles and constant prices.
        return [
            {
                "id": f"2026-{month:02d}",
                "good": "104" if now else "100",
                **(
                    {"peak": "101.4" if now else "100", "rate": "2"}
                    if rule == "peak"
                    else {"usage": "40 48" if now else "30 70", "rates": "4 1"}
                ),
            }
            for month in (range(4, 7) if now else range(1, 4))
        ]
    if rule in ("store", "brand"):
        return [
            {
                "id": side[0] + str(i),
                "group": side,
                "sales": "120" if now and side == "trial" else "100",
                "refund": "20",
                "closed": "yes",
                **(
                    {"paid": "7" if now and side == "trial" else "0", "settled": "yes"}
                    if rule == "store"
                    else {}
                ),
            }
            for side in ("trial", "control")
            for i in range(9)
        ]
    if rule in ("monthly", "interval"):
        # Keep the gross deficit constant. Fill every remaining 15-minute slot with zero.
        year = 2025 if now else 2024
        rows = []
        for month in range(7, 10):
            zeros = " 0" * (calendar.monthrange(year, month)[1] * 96 - 2)
            quantities = (
                {
                    "load": "60 40" + zeros,
                    "supply": ("30 70" if now else "30 40") + zeros,
                }
                if rule == "interval"
                else {"load": "100", "supply": "100" if now else "70"}
            )
            rows.append({"id": f"{year}-{month:02d}", **quantities})
        return rows
    # Same signed amounts. One unsubmitted account was blocked by the last building
    # only in the comparison period when whole-site approval is required.
    if rule == "joint":
        return [
            {"id": k, "amount": v, "released": "no" if k == "C" and not now else "yes"}
            for k, v in zip("ABC", ("80", "20", "25"), strict=True)
        ]
    return [
        {
            "id": "A",
            "age": "90",
            "amount": "80",
            "receipt": "61" if now else "60",
            "balance": "40",
        },
        {"id": "B", "age": "90", "amount": "20", "receipt": "70", "balance": "0"},
        {"id": "C", "age": "90", "amount": "25", "receipt": "未收件", "balance": "25"},
    ]


def one(event):
    source = report(event)
    p = settlement.generate(source)
    require(p["ready"] and p["calls"] == 0, "local selection failed")
    spec = p["settlement"]
    rule, expected = EXPECTED[event["id"]]
    require(spec["rule"] == rule, "wrong contract")
    settlement.verify(source, p)
    clause = spec["evidence"][-1]
    text = source["event_text"]
    for item in spec["evidence"]:
        require(text[item["start"] : item["end"]] == item["text"], "source binding")
    for invalid in (
        text[: clause["start"]] + text[clause["end"] :],
        "假設" + text,
        "並非" + text,
        text + text,
    ):
        require(
            not settlement.generate(source | {"event_text": invalid})["ready"],
            "unsafe selection",
        )
    sheet = settlement_math.Worksheet(
        formula_id=p["formula_id"],
        current=synthetic(rule, True),
        baseline=synthetic(rule, False),
        complete=True,
    )
    result = settlement_math.compute(source, sheet)
    require(result["delta"] == expected, "unexpected difference")
    try:
        settlement_math.compute(source, sheet.model_copy(update={"complete": False}))
    except EarningsError:
        pass
    else:
        raise ValueError("accepted unconfirmed rows")
    plan = p["candidates"][0]["plan"]
    return {
        "rule": rule,
        "clause": clause["text"],
        "terms": spec["terms"],
        "risk": spec["risk"],
        "metric": plan["metric"],
        "baseline": plan["baseline"],
        "ledger_sha256": digest(sheet.model_dump()),
        "synthetic": result,
    }


def run():
    examples = read(HERE / "examples.json")
    cases = {x["id"]: one(x) for x in examples}
    require(set(cases) == set(EXPECTED), "check event subset")
    for pair in ("36", "43", "51", "58"):
        a, b = (cases[pair + k] for k in "ab")
        require(a["metric"] != b["metric"], "unchanged formula")
        require(
            {a["synthetic"]["direction"], b["synthetic"]["direction"]}
            == {"upper", "lower"},
            "missing sign reversal",
        )
    return {
        "examples": cases,
        "invalid_variants_rejected": 4 * len(cases),
        "incomplete_rejected": len(cases),
    }


def coverage(retry):
    counts = {}
    for name, rows in (("adaptive", old_direct()), ("focus", old_focus())):
        data = [report(event) for _, event, *_ in rows]
        hits = sum(settlement.generate(e)["ready"] for e in data)
        counts[name] = [hits, len(data)]
    if retry:
        require(
            sha256(retry.read_bytes()).hexdigest() == EVENTS_SHA, "wrong source archive"
        )
        all_events = read(retry)
        hits = [row for row in all_events if settlement.generate(report(row))["ready"]]
        require(hits == read(HERE / "examples.json"), "unexpected selection")
        counts["retry"] = [len(hits), len(all_events)]
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--events",
        type=Path,
        help="optional archived events.json for 120-event coverage",
    )
    parser.add_argument(
        "--save",
        type=Path,
        help="write a new snapshot without replacing existing files",
    )
    args = parser.parse_args()
    result = run()
    if args.save:
        write(args.save, result)
    else:
        require(result == read(HERE / "results.json"), "snapshot changed")
    print("Synthetic contrast checks", len(result["examples"]))
    print("Rejected mutations", result["invalid_variants_rejected"])
    print("Local proposals / event count", coverage(args.events))
