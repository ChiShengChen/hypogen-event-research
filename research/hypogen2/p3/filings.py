"""Fixed one-check policies on the V33 archive's previously unused fiscal Q3 component targets."""

import json
from datetime import date
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from research.industry.forecast.v33.data import BLOCKS, screen_log
from research_app.enrichment import digest
from research_app.sec_quarters import TAGS

HERE = Path(__file__).resolve().parent
FIELDS = {
    "gp": "GrossProfit",
    "opex": "OperatingExpenses",
    "rd": "ResearchAndDevelopmentExpense",
    "sga": "SellingGeneralAndAdministrativeExpense",
}
EPS = "EarningsPerShareDiluted"
REVENUES = TAGS["revenue"][0]
POLICIES = (*FIELDS, "impact", "weighted")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def anchors(panel):
    # Retain every fiscal Q2 in calendar 2025, regardless of V33 eligibility or Q3 availability.
    log = screen_log(panel)
    chosen = {}
    for cik, row in log.items():
        for spec in row["events"]:
            end = spec["key"].split("@")[1]
            if spec["fp"] == "Q2" and end.startswith("2025-"):
                require(cik not in chosen, "ambiguous anchor")
                chosen[cik] = (end, spec["filed"], spec["accession"], "Q2")
    return log, chosen


def filings(facts, through):
    """SEC original, current-quarter metadata. Require a unique first EPS start date."""
    first = {}
    for row in facts.get(EPS, {}).get("units", {}).get("USD/shares", []):
        if (
            row["filed"] > through
            or row.get("form") != "10-Q"
            or row.get("fp") not in ("Q1", "Q2", "Q3")
            or "start" not in row
        ):
            continue
        end = date.fromisoformat(row["end"])
        if not 75 <= (end - date.fromisoformat(row["start"])).days <= 110:
            continue
        if not 0 <= (date.fromisoformat(row["filed"]) - end).days <= 70:
            continue
        ref = (row["end"], row["filed"], row["accn"], row["fp"])
        first.setdefault(ref, set()).add(row["start"])
    chosen = {}
    for ref in sorted(first):
        starts = first[ref]
        chosen.setdefault(
            ref[0], (ref, next(iter(starts)) if len(starts) == 1 else None)
        )
    return list(chosen.values())


def amount(facts, ref, start, tag, *, prior=False):
    """Read one exact USD tag. Missing, conflicting or period-ambiguous facts stay unknown."""
    if start is None:
        return None
    end, filed, accn, fp = ref
    values = set()
    for row in facts.get(tag, {}).get("units", {}).get("USD", []):
        if row.get("form") != "10-Q" or (
            row.get("filed"),
            row.get("accn"),
            row.get("fp"),
        ) != (filed, accn, fp):
            continue
        if "start" not in row:
            continue
        if prior:
            a, b = date.fromisoformat(row["start"]), date.fromisoformat(row["end"])
            if not (
                75 <= (b - a).days <= 110
                and 350 <= (date.fromisoformat(start) - a).days <= 380
                and 350 <= (date.fromisoformat(end) - b).days <= 380
            ):
                continue
        elif (row["start"], row["end"]) != (start, end):
            continue
        values.add((row["start"], row["end"], Decimal(row["val"])))
    return values.pop()[2] if len(values) == 1 else None


def delta(facts, ref, start, tag):
    before = amount(facts, ref, start, tag, prior=True)
    after = amount(facts, ref, start, tag)
    return None if before is None or after is None else str(after - before)


def history(facts, anchor):
    rows = filings(facts, anchor[1])
    end = date.fromisoformat(anchor[0])
    usable = [
        (ref, start)
        for ref, start in rows
        if 0 <= (end - date.fromisoformat(ref[0])).days <= 730
    ][-6:]
    require(usable and usable[-1][0] == anchor, "incorrect Q2 CIK or filing")
    attempts = []
    revenue = None
    for ref, start in usable:
        fields = [delta(facts, ref, start, tag) for tag in FIELDS.values()]
        if ref == anchor:
            attempts.append([*ref, fields])
        else:
            attempts.append([*ref, "".join("0" if x is None else "1" for x in fields)])
        # Fix the materiality denominator at decision time. No later restatement.
        if ref[3] == "Q3" and 252 <= (end - date.fromisoformat(ref[0])).days <= 294:
            require(revenue is None, "ambiguous prior-year Q3")
            for tag in REVENUES:
                value = amount(facts, ref, start, tag)
                if value is not None:
                    revenue = [ref[2], tag, str(value)]
                    break
    return {"attempts": attempts, "base": revenue}


def target(facts, anchor):
    end = date.fromisoformat(anchor[0])
    for ref, start in filings(facts, "2026-12-18"):
        if (
            ref[3] == "Q3"
            and ref[1] > anchor[1]
            and 75 <= (date.fromisoformat(ref[0]) - end).days <= 110
        ):
            return [*ref, [delta(facts, ref, start, tag) for tag in FIELDS.values()]]
    return None


def save(path, data):
    if path.exists():
        require(
            json.loads(path.read_bytes()) == data,
            "refusing to replace a frozen archive",
        )
        return
    if "cases" in data:
        text = (
            '{"digest":"'
            + data["digest"]
            + '","cases":{\n'
            + ",\n".join(
                f'  "{k}":' + json.dumps(v, separators=(",", ":"))
                for k, v in data["cases"].items()
            )
            + "\n}}\n"
        )
    else:
        text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    path.write_text(text, encoding="utf8")


def rebuild(cache, phase):
    """Original raw files are not needed for replay. Require exact V33 digests on rebuild."""
    for panel in BLOCKS:
        log, selected = anchors(panel)
        cases = {}
        for cik, anchor in selected.items():
            raw = (cache / f"{cik}.json").read_bytes()
            require(
                sha256(raw).hexdigest() == log[cik]["raw_sha256"],
                "different Companyfacts snapshot",
            )
            source = json.loads(raw, parse_float=Decimal)
            require(str(source["cik"]).zfill(10) == cik, "issuer mismatch")
            fn = history if phase == "history" else target
            cases[cik] = fn(source["facts"]["us-gaap"], anchor)
        save(
            HERE / f"filings_{panel}_{phase}.json",
            {"digest": digest(cases), "cases": cases},
        )


def load(panel, phase, selected):
    data = json.loads((HERE / f"filings_{panel}_{phase}.json").read_bytes())
    cases = data["cases"]
    require(
        data["digest"] == digest(cases) and cases.keys() == selected.keys(),
        "changed archive or roster",
    )
    return cases


def choose(previous, anchor):
    """Policy reads only the pre-decision archive. Ties follow FIELDS order."""
    records = previous["attempts"]
    require(
        1 <= len(records) <= 6 and tuple(records[-1][:4]) == anchor,
        "wrong current observation",
    )
    ends = [r[0] for r in records]
    require(
        ends == sorted(set(ends)) and all(r[1] <= anchor[1] for r in records),
        "future or duplicate history",
    )
    base = previous["base"]
    if base:
        ref = next(r for r in records if r[2] == base[0])
        days = (date.fromisoformat(anchor[0]) - date.fromisoformat(ref[0])).days
        require(
            ref[3] == "Q3" and base[1] in REVENUES and 252 <= days <= 294,
            "wrong denominator",
        )
    scales = {}
    for i, field in enumerate(FIELDS):
        value = records[-1][-1][i]
        n = sum(row[-1][i] == "1" for row in records[:-1]) + int(value is not None)
        # Same smoothing as the product. Preserve exact ties in dollar-weighted scores.
        weight = Fraction(n + 1, len(records) + 2)
        impact = abs(Fraction(value)) if value is not None else -1
        scales[field] = (impact, impact * weight if value is not None else -1)
    return {
        **{k: k for k in FIELDS},
        "impact": max(FIELDS, key=lambda k: scales[k][0]),
        "weighted": max(FIELDS, key=lambda k: scales[k][1]),
    }


def lock():
    frozen = {}
    for panel in BLOCKS:
        _, selected = anchors(panel)
        inputs = load(panel, "history", selected)
        choices = {k: choose(inputs[k], a) for k, a in selected.items()}
        frozen[panel] = {
            "history": digest(inputs),
            "choices": digest(choices),
            "n": len(choices),
        }
    return frozen


def settle(selected, previous, anchor, later):
    """Return a distinct reason when the single requested measurement cannot be scored."""
    if later is None:
        return "no_q3"
    gap = (date.fromisoformat(later[0]) - date.fromisoformat(anchor[0])).days
    require(
        later[3] == "Q3" and 75 <= gap <= 110 and later[1] > anchor[1],
        "wrong target quarter",
    )
    value = later[-1][tuple(FIELDS).index(selected)]
    if value is None:
        return "no_pair"
    base = previous["base"]
    if not base or Fraction(base[2]) <= 0:
        return "no_base"
    end = next(r[0] for r in previous["attempts"] if r[2] == base[0])
    span = (date.fromisoformat(later[0]) - date.fromisoformat(end)).days
    if not 350 <= span <= 380:
        return "no_base"
    return "hit" if 100 * abs(Fraction(value)) >= Fraction(base[2]) else "small"


def summarize(rows):
    from collections import Counter
    from math import comb

    metrics = {}
    for policy in POLICIES:
        counts = Counter(r["result"][policy] for r in rows)
        metrics[policy] = {
            **{k: counts[k] for k in ("hit", "small", "no_base", "no_pair", "no_q3")},
            "obtained": len(rows) - counts["no_q3"] - counts["no_pair"],
            "picks": dict(Counter(r["choice"][policy] for r in rows)),
        }
    changes = [r for r in rows if r["choice"]["impact"] != r["choice"]["weighted"]]
    wins = sum(
        r["result"]["weighted"] == "hit" and r["result"]["impact"] != "hit"
        for r in rows
    )
    losses = sum(
        r["result"]["weighted"] != "hit" and r["result"]["impact"] == "hit"
        for r in rows
    )
    n = wins + losses
    exact = min(1, 2 * sum(comb(n, i) for i in range(min(wins, losses) + 1)) / 2**n)
    return {
        "n": len(rows),
        "policies": metrics,
        "different_choice": len(changes),
        "wins": wins,
        "losses": losses,
        "ties": len(rows) - n,
        "p_exact": exact,
        "no_q2_pairs": sum(r["no_q2_pairs"] for r in rows),
        "no_positive_base": sum(
            r["base"] is None or Fraction(r["base"]) <= 0 for r in rows
        ),
        "oracle": sum(any(r["result"][a] == "hit" for a in FIELDS) for r in rows),
    }


def run():
    require(
        lock() == json.loads((HERE / "filings_lock.json").read_bytes()),
        "changed eligibility or decisions",
    )
    rows = []
    targets = {}
    for panel in BLOCKS:
        log, selected = anchors(panel)
        prior = load(panel, "history", selected)
        plans = {k: choose(prior[k], a) for k, a in selected.items()}
        labels = load(panel, "target", selected)
        targets[panel] = digest(labels)
        for cik, anchor in selected.items():
            record = prior[cik]
            later = labels[cik]
            choices = plans[cik]
            results = {
                arm: settle(field, record, anchor, later)
                for arm, field in choices.items()
            }
            rows.append(
                {
                    "panel": panel,
                    "cik": cik,
                    "ticker": log[cik]["ticker"],
                    "choice": choices,
                    "result": results,
                    "base": record["base"][-1] if record["base"] else None,
                    "no_q2_pairs": not any(
                        x is not None for x in record["attempts"][-1][-1]
                    ),
                    "q2": record["attempts"][-1],
                    "q3": later,
                }
            )
    require(len({r["cik"] for r in rows}) == len(rows), "duplicate CIK")
    return {
        "targets": targets,
        "all": summarize(rows),
        "blocks": {p: summarize([r for r in rows if r["panel"] == p]) for p in BLOCKS},
        "changes": [
            r for r in rows if r["choice"]["impact"] != r["choice"]["weighted"]
        ],
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--cache", type=Path, help="Optional original V33 Companyfacts directory"
    )
    args = parser.parse_args()
    if args.cache:
        rebuild(args.cache, "history")
        save(HERE / "filings_lock.json", lock())
        rebuild(args.cache, "target")
    result = run()
    if args.cache:
        save(HERE / "filings_results.json", result)
    require(
        result == json.loads((HERE / "filings_results.json").read_bytes()),
        "changed filing study",
    )
    print(json.dumps(result["all"], indent=2))
