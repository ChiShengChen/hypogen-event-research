"""Build the pre-cutoff view separately from outcome adjudication."""

import json
from collections import defaultdict
from datetime import date
from hashlib import sha256
from pathlib import Path

from research_app.sec_quarters import TAGS

CUTOFF = "2026-05-31"
METRICS = ("revenue", "cogs", "gross", "operating_income")
PAST = ("2024Q1", "2024Q2", "2024Q3", "2025Q1", "2025Q2", "2025Q3", "2026Q1")
TARGET = "2026Q2"


def digest(data):
    return sha256(data).hexdigest()


def encode(obj):
    return json.dumps(
        obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def read(path):
    return json.loads(Path(path).read_bytes())


def put(path, value):
    with Path(path).open("xb") as file:
        file.write(encode(value))


def extract(raw, cik, until=CUTOFF, *, first_year=2024):
    """Ignore later records before reading values. No reference to current fiscal year or name."""
    if type(first_year) is not int or not 1900 <= first_year <= 2026:
        raise ValueError("invalid first filing year")
    body = json.loads(raw)
    if int(body.get("cik", -1)) != int(cik):
        raise ValueError("CIK mismatch")
    facts = body.get("facts", {}).get("us-gaap", {})
    filings = defaultdict(lambda: defaultdict(set))
    for metric in METRICS:
        for tag in TAGS[metric][0]:
            for x in facts.get(tag, {}).get("units", {}).get("USD", []):
                if (
                    not x.get("filed")
                    or x["filed"] > until
                    or x["filed"] < f"{first_year}-03-15"
                    or x.get("form") != "10-Q"
                    or x.get("fp") not in ("Q1", "Q2", "Q3")
                    or not x.get("start")
                ):
                    continue
                start, end, issued = (
                    date.fromisoformat(x[k]) for k in ("start", "end", "filed")
                )
                q = int(x["fp"][1])
                expected = date(end.year, 3 * q, 30 if q > 1 else 31)
                if not (
                    first_year <= end.year <= 2026
                    and abs((end - expected).days) <= 15
                    and 77 <= (end - start).days <= 105
                    and 0 < (issued - end).days <= 65
                ):
                    continue
                key = (
                    str(end.year) + x["fp"],
                    x["filed"],
                    x["accn"],
                    x["start"],
                    x["end"],
                )
                filings[key][tag].add(x["val"])
    periods = {}
    for (label, day, accession, start, end), tags in sorted(filings.items()):
        if label in periods:
            continue
        measures = {}
        refs = {}
        for metric in METRICS:
            for tag in TAGS[metric][0]:
                if tag in tags:
                    if len(tags[tag]) == 1:
                        measures[metric] = next(iter(tags[tag]))
                        refs[metric] = tag
                    break
        if not {"revenue", "operating_income"} <= measures.keys() or not (
            {"gross", "cogs"} & measures.keys()
        ):
            continue
        r, o = measures["revenue"], measures["operating_income"]
        if r <= 0 or o > r:
            continue
        c = r - measures["gross"] if "gross" in measures else measures["cogs"]
        if c <= 0 or (
            "cogs" in measures and abs(c - measures["cogs"]) > max(1000, 0.0001 * r)
        ):
            continue
        periods[label] = {
            "filed": day,
            "accession": accession,
            "start": start,
            "end": end,
            "tags": refs,
            "level": {"R": r / 1e6, "C": c / 1e6, "E": (r - c - o) / 1e6, "O": o / 1e6},
        }
    return periods


def raw_file(folder, cik):
    if (
        not isinstance(cik, str)
        or not cik.isascii()
        or not cik.isdigit()
        or len(cik) != 10
    ):
        raise ValueError("invalid issuer identifier")
    f = folder / f"{cik}.json"
    if f.is_symlink():
        raise ValueError("unexpected archive link")
    return f


def screen(folder, slate):
    eligible = {}
    audit = []
    for cik, ticker in slate:
        f = raw_file(folder, cik)
        if not f.exists():
            audit.append({"ticker": ticker, "cik": cik, "status": "unavailable"})
            continue
        raw = f.read_bytes()
        try:
            periods = extract(raw, cik)
        except ValueError:
            periods = {}
        enough = all(i in periods for i in PAST)
        audit.append(
            {
                "ticker": ticker,
                "cik": cik,
                "sha256": digest(raw),
                "status": "eligible" if enough else "incomplete",
            }
        )
        if enough:
            eligible[cik] = {i: periods[i] for i in PAST}
    return eligible, audit


def adjudicate(folder, audit):
    # Only opened once predictions are sealed. Missing targets stay in the denominator.
    outcomes = {}
    for entry in audit:
        if entry["status"] != "eligible":
            continue
        cik = entry["cik"]
        raw = raw_file(folder, cik).read_bytes()
        if digest(raw) != entry["sha256"]:
            raise ValueError("changed source")
        row = extract(raw, cik, until="2026-09-30").get(TARGET)
        if row and row["filed"] <= CUTOFF:
            raise ValueError("target disclosed before cutoff")
        outcomes[cik] = row
    return outcomes
