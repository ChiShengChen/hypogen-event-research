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
