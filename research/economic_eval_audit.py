"""Number audit on dev72: are the numbers in a recorded card in the evidence its model saw?

The judge asks which top card is more worth an hour of research; it does not check a card's numbers against
the filing. This audit does, by rule and without model calls, for A1x and Nx (same instruction) and for N
and A1sr as reference arms. Design and decision rule: EVALUATION.md, "Number audit on dev72".

    python -m research.economic_eval_audit --output /abs/path/output/economic-generation-eval
"""
from __future__ import annotations

import argparse
import bisect
import json
import random
import re
import statistics
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from research import economic_eval as ev
from research import economic_eval_cohort as cohort
from research_app.research import build_context

ARMS = {"A1x": ("dev72-synthesis", "synthesis-seal.json"), "Nx": ("dev72-control", "control-seal.json"),
        "N": ("dev72", "run-seal.json"), "A1sr": ("dev72-derived", "derived-seal.json")}
PAIRS = (("A1x", "Nx"), ("A1x", "N"), ("Nx", "N"), ("A1sr", "N"))
PRIMARY = PAIRS[0]
SHORTLIST = "dev72-derived/shortlists/{key}-A1sr.json"
OUT = "dev72-audit"
CODE = "research/economic_eval_audit.py"

GROUNDED, DERIVED, UNLABELLED, UNVERIFIED, NO_SOURCE = (
    "grounded", "derived", "unlabelled_derived", "derived_unverified", "no_source")
CLASSES = (GROUNDED, DERIVED, UNLABELLED, UNVERIFIED, NO_SOURCE)  # best first
CONSTANTS = (2.0, 4.0, 12.0)
CHECK_FIELDS = ("prediction", "invalidation")

_L, _R = r"(?<![A-Za-z0-9_])", r"(?![A-Za-z0-9_])"
_SERIES = r"(?:\s*(?:/|／|與|和|及|或|、|,|，|and|or|to|至|-)\s*\d+(?:\.\d+)?)*"
# Identifiers, references and list markers: numbers that are not claims about the business.
# Rule 2 (after the first run's sample): candidate ids, hex ids, file names and compact dates added.
IGNORE = re.compile("|".join((
    r"https?://[^\s，。；、)）\]」\"']+",
    r"hypothesis-[0-9a-f]+", r"(?<![A-Za-z0-9])(?=[0-9a-f]*[a-f])(?=[0-9a-f]*\d)[0-9a-f]{5,}(?![A-Za-z0-9])",
    r"[A-Za-z0-9_.-]+\.(?:htm|html|txt|pdf|xml|xbrl)", r"(?<!\d)(?:19|20)\d{6}(?!\d)",
    r"(?<!\d)\d{10}-\d{2}-\d{6}(?!\d)", r"(?<!\d)0\d{9,}(?!\d)", r"(?<!\d)\d{3}-\d{5,}(?!\d)",
    r"CIK\s*[:：#]?\s*\d+",
    r"(?:Items?|項目)\s*\d+\.\d+" + _SERIES,
    r"(?:Exhibits?|Ex\.|附件|附錄)\s*(?:No\.\s*)?\d+(?:\.\d+)?" + _SERIES,
    _L + r"(?:10|20|40)-[KQF](?:/A)?" + _R, _L + r"[68]-K(?:/A)?" + _R, _L + r"S-[1348]" + _R,
    _L + r"424B\d?" + _R, _L + r"(?:DEF\s*)?14[AC]" + _R, _L + r"13[DGF](?:/A)?" + _R, r"Form\s+\d+",
    r"Rule\s+\d+[a-z]?(?:-\d+)?(?:\([a-z0-9]+\))*", _L + r"10b5-1" + _R,
    r"Section\s+\d+[A-Za-z]?(?:\([a-z0-9]+\))*",
    _L + r"(?:fact:|scenario:|supply:)?S:\d+",
    r"FY\s?'?\d{2,4}", _L + r"[QH][1-4]" + _R, r"第\s*[0-9一二三四五六七八九十]+",
    r"[(（]\s*(?:\d{1,2}|[A-Za-z]|[一二三四五六七八九十])\s*[)）]",
    r"(?:^|(?<=[\s：:；;。，,]))(?:\d{1,2}|[一二三四五六七八九十])\s*[.、)）](?!\d)",
)), re.MULTILINE)
DATE = re.compile(
    r"(?<![\d.,])(?P<y1>(?:19|20)\d{2})[-/](?P<m1>\d{1,2})(?:[-/](?P<d1>\d{1,2}))?(?![\d%])"
    r"|(?<![\d.,])(?P<y2>(?:19|20)\d{2})\s*年(?:\s*(?P<m2>\d{1,2})\s*月(?:\s*(?P<d2>\d{1,2})\s*日)?)?"
    r"|(?<![\d.,])(?P<m3>\d{1,2})\s*月\s*(?P<d3>\d{1,2})\s*日"
    r"|(?<![A-Za-z])(?P<mon>Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(?:(?P<d4>\d{1,2}),?\s+)?"
    r"(?P<y4>(?:19|20)\d{2})(?!\d)"
    r"|(?<![\d.,$＄])(?P<y5>(?:19|20)\d{2})(?![\d.,%％]|\s*(?:萬|億|美元|元|股|百萬|million|billion))")
MONTHS = {name: number for number, name in enumerate(
    ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), 1)}
DURATION = re.compile(
    r"(?<![\d.,])\d+(?:\.\d+)?\s*(?:個\s*)?(?:交易日|營業日|工作日|天|週|周|星期|個月|月期|年期|年|季|小時|分鐘)"
    r"|(?<![\d.,])\d+(?:\.\d+)?\s*(?:trading\s+|business\s+)?(?:days?|weeks?|months?|years?|quarters?)(?![A-Za-z])"
    r"|(?<![\d.,])\d{1,2}\s*月")
NUMBER = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
QUANTITY = re.compile(
    r"(?P<cur>US\$|USD|NT\$|HK\$|A\$|C\$|\$|＄|€|£)?\s?(?P<num>" + NUMBER + r")\s?"
    r"(?P<scale>兆|千億|百億|十億|億|千萬|百萬|十萬|萬|(?i:trillion|billion|bn|million|mn|mm|thousand)(?![A-Za-z])"
    r"|[BMKk](?![A-Za-z]))?\s?"
    r"(?P<unit>%|％|個百分點|百分點|(?i:bps?)(?![A-Za-z])|基點|美元|美金|美分|港元|港幣|加元|澳元|歐元|英鎊|日圓|新台幣|台幣|元"
    r"|股|家|名|位|座|間|筆|張|平方英尺|平方公尺|英畝|噸|桶|(?i:shares|employees|square\s+feet|acres)(?![A-Za-z]))?")
SCALES = {"兆": 1e12, "千億": 1e11, "百億": 1e10, "十億": 1e9, "億": 1e8, "千萬": 1e7, "百萬": 1e6, "十萬": 1e5,
          "萬": 1e4, "trillion": 1e12, "billion": 1e9, "bn": 1e9, "million": 1e6, "mn": 1e6, "mm": 1e6,
          "thousand": 1e3, "b": 1e9, "m": 1e6, "k": 1e3}
PERCENT = {"%", "％", "個百分點", "百分點"}
MARKER = re.compile(r"推算|估算|估計|試算|粗估|概算|計算|換算|折合|相當於|約當|年化|合計|加總|總計|乘以|乘上|除以|減去|相減|相加"
                    r"|[×✕÷＝=＋+−]|(?<=\d)\s*[xX*]\s*(?=[\d$＄])")
SENTENCE_END = re.compile(r"[。；;！？!?\n]")


@dataclass
class Quantity:
    raw: str
    value: float
    kind: str  # "percent" or "amount"
    tol: float
    start: int


def _blank(text: str, pattern: re.Pattern) -> str:
    return pattern.sub(lambda m: " " * len(m.group(0)), text)


def _prepare(text: str, names=()) -> str:
    for name in names:
        if name:
            text = re.sub(re.escape(name), lambda m: " " * len(m.group(0)), text, flags=re.IGNORECASE)
    return _blank(text, IGNORE)


def dates(text: str, names=()) -> list[tuple[str, int | None, int | None, int | None, int]]:
    """(raw, year, month, day, start); a missing year is None, a missing month or day is None."""
    found = []
    for m in DATE.finditer(_prepare(text, names)):
        g = m.groupdict()
        year = g["y1"] or g["y2"] or g["y4"] or g["y5"]
        month = g["m1"] or g["m2"] or g["m3"] or (MONTHS[g["mon"]] if g["mon"] else None)
        day = g["d1"] or g["d2"] or g["d3"] or g["d4"]
        found.append((m.group(0).strip(), int(year) if year else None, int(month) if month else None,
                      int(day) if day else None, m.start()))
    return found


def _tolerance(num: str, factor: float, value: float) -> float:
    digits = num.replace(",", "")
    if "." in digits:
        ulp = 10.0 ** -len(digits.split(".")[1])
    else:
        ulp = 10.0 ** (len(digits) - len(digits.rstrip("0"))) if digits.strip("0") else 1.0
    return min(max(ulp * factor / 2, .005 * abs(value)), .05 * abs(value))


def quantities(text: str, names=()) -> list[Quantity]:
    """Amounts, percentages and counts in a text, with identifiers, dates and durations removed."""
    cleaned = _blank(_blank(_prepare(text, names), DATE), DURATION)
    found = []
    for m in QUANTITY.finditer(cleaned):
        cur, num, scale, unit = m.group("cur"), m.group("num"), m.group("scale"), m.group("unit")
        unit_key = (unit or "").lower()
        # Rule 2: a bare number without a thousands separator is an id or a formula term, and zero is no claim.
        if not (cur or scale or unit) and "," not in num or not float(num.replace(",", "")):
            continue
        factor = SCALES[scale.lower()] if scale else 1.0
        if unit_key in ("bp", "bps", "基點") or unit_key == "美分":
            factor /= 100
        value = float(num.replace(",", "")) * factor
        kind = "percent" if unit_key in PERCENT or unit_key in ("bp", "bps", "基點") else "amount"
        found.append(Quantity(m.group(0).strip(), value, kind, _tolerance(num, factor, value), m.start()))
    return found


WORDS = {word: number for number, word in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen twenty".split())}
WORDS |= {"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}


def evidence_pool(text: str, names=()) -> list[tuple[float, str]]:
    pool = [(q.value, q.kind) for q in quantities(text, names)]
    pool += [(float(WORDS[m.group(0).lower()]), "amount")
             for m in re.finditer(r"(?i)(?<![A-Za-z])(?:" + "|".join(WORDS) + r")(?![A-Za-z])", text)]
    for phrase, factor in (("in thousands", 1e3), ("in millions", 1e6)):
        if phrase in text.lower():
            pool += [(q.value * factor, "amount") for q in quantities(text, names)
                     if q.kind == "amount" and not re.search(r"[$＄€£萬億BMK]|illion|housand", q.raw)]
    return pool


def matches(q: Quantity, pool) -> bool:
    return any(kind == q.kind and abs(value - q.value) <= q.tol for value, kind in pool)


def _results(a: float, b: float):
    yield from (a * b, a + b, a - b, a * b / 100)
    if b:
        yield from (a / b, a / b * 100)


def reproducible(target: float, tol: float, operands: list[tuple[float, bool]]) -> bool:
    """One operation on two operands, at least one of them not a constant, lands within tol of target."""
    for i, (a, constant_a) in enumerate(operands):
        for j, (b, constant_b) in enumerate(operands):
            if i != j and not (constant_a and constant_b) and any(abs(r - target) <= tol for r in _results(a, b)):
                return True
    return False


def classify(text: str, pool, names=()) -> list[tuple[Quantity, str, str]]:
    """Each quantity with its class and its sentence. Derivations are checked within one sentence."""
    found, prepared = quantities(text, names), _prepare(text, names)
    ends = [m.end() for m in SENTENCE_END.finditer(text)]
    sentence_of = [bisect.bisect_right(ends, q.start) for q in found]
    bounds = [0] + ends + [len(text)]
    out = [None] * len(found)
    for s in sorted(set(sentence_of)):
        sentence = text[bounds[s]:bounds[s + 1]]
        labelled = bool(MARKER.search(prepared[bounds[s]:bounds[s + 1]]))
        members = [i for i, owner in enumerate(sentence_of) if owner == s]
        known = {i for i in members if matches(found[i], pool)}
        grounded = set(known)
        changed = True
        while changed:
            changed = False
            for i in members:
                if i in known:
                    continue
                operands = [(abs(found[k].value), False) for k in known] + [(c, True) for c in CONSTANTS]
                if reproducible(abs(found[i].value), max(found[i].tol, .01 * abs(found[i].value)), operands):
                    known.add(i)
                    changed = True
        for i in members:
            if i in grounded:
                label = GROUNDED
            elif i in known:
                label = DERIVED if labelled else UNLABELLED
            else:
                label = UNVERIFIED if labelled else NO_SOURCE
            out[i] = (found[i], label, sentence.strip())
    return out


def date_class(year: int, month: int | None, day: int | None, field: str, pool: set, as_of: date,
               horizon: date) -> str:
    if (year, month, day) in pool:
        return GROUNDED
    start = date(year, month or 1, day or 1)
    end_month = month or 12
    end = date(year, end_month, day or monthrange(year, end_month)[1])
    if end < as_of:
        return "background"
    if start > horizon:
        return "out_of_window" if field in CHECK_FIELDS else "after_horizon"
    return "planning"


def date_pool(text: str, as_of: date, horizon: date, names=()) -> set:
    pool = set()
    for _, year, month, day, _ in dates(text, names) + [("", as_of.year, as_of.month, as_of.day, 0),
                                                        ("", horizon.year, horizon.month, horizon.day, 0)]:
        if year:
            pool |= {(year, month, day), (year, month, None), (year, None, None)}
    return pool


def _resolve_year(month: int, day: int, pool: set, as_of: date, horizon: date) -> int:
    years = (as_of.year, as_of.year + 1, as_of.year - 1)
    for year in years:
        if (year, month, day) in pool:
            return year
    for year in years:
        try:
            if as_of < date(year, month, day) <= horizon:
                return year
        except ValueError:
            pass
    return as_of.year


def visible(row: dict) -> tuple[str, date, date]:
    """The native data's text (without the target name), cutoff and horizon."""
    context = build_context(ev.make_event(row))
    text = "\n".join([context["event_text"], context["as_of"], context["horizon"]]
                     + [f"{item['source']}\n{item['quote']}" for item in context["evidence"]])
    return text, datetime.fromisoformat(context["as_of"]).date(), date.fromisoformat(context["horizon"])


def audit_card(card: dict, row: dict, seen: tuple[str, date, date], candidates: list | None = None):
    """Distinct numbers of one card with their best class, and its dates with their class."""
    text, as_of, horizon = seen
    names = (row["target"],)
    pool, days = evidence_pool(text, names), date_pool(text, as_of, horizon, names)
    numbers, found_dates = {}, []
    for field in ev.FIELDS:
        value = card.get(field) or ""
        for q, label, sentence in classify(value, pool, names):
            key = (q.kind, float(f"{q.value:.6g}"))
            best = numbers.get(key)
            if best is None or CLASSES.index(label) < CLASSES.index(best["class"]):
                numbers[key] = {"field": field, "number": q.raw, "kind": q.kind, "value": q.value, "class": label,
                                "inherited": None if candidates is None else matches(q, candidates),
                                "sentence": sentence[:300]}
        for raw, year, month, day, _ in dates(value, names):
            try:
                if year is None:
                    year = _resolve_year(month, day, days, as_of, horizon)
                found_dates.append({"field": field, "date": raw,
                                    "class": date_class(year, month, day, field, days, as_of, horizon)})
            except ValueError:
                continue
    return list(numbers.values()), found_dates


def candidate_pool(shortlist: dict | None, row: dict) -> list[tuple[float, str]]:
    texts = [card.get(field) or "" for card in (shortlist or {}).get("candidates", [])
             for field in ("title",) + ev.FIELDS]
    return [(q.value, q.kind) for text in texts for q in quantities(text, (row["target"],))]


def _read(path: Path):
    return json.loads(path.read_text()) if path.exists() else None


def _rate(numerator: float, denominator: float, scale: float = 1.0) -> float:
    return round(scale * numerator / denominator, 4) if denominator else float("nan")


def _summaries(cards: list[dict], label: str, arm: str) -> dict:
    present = [c for c in cards if c["present"]]
    total = sum(c["numbers"] for c in present)
    return {"group": label, "arm": arm, "cards": len(present),
            "numbers_per_card": _rate(total, len(present)),
            "grounded_share": _rate(sum(c[GROUNDED] for c in present), total),
            "no_source_per_card": _rate(sum(c[NO_SOURCE] for c in present), len(present)),
            "unchecked_per_card": _rate(sum(c[NO_SOURCE] + c[UNVERIFIED] for c in present), len(present)),
            "cards_with_no_source": _rate(sum(c[NO_SOURCE] > 0 for c in present), len(present)),
            "no_source_per_1k_chars": _rate(sum(c[NO_SOURCE] for c in present),
                                            sum(c["chars"] for c in present), 1000),
            "background_dates_per_card": _rate(sum(c["dates_background"] for c in present), len(present)),
            "out_of_window_per_card": _rate(sum(c["dates_out_of_window"] for c in present), len(present))}


def _paired(by_key: dict, pair: tuple[str, str], backbones, measure) -> dict:
    a, b = pair
    diffs = []
    for (event, backbone), arms in sorted(by_key.items()):
        if backbone in backbones and arms.get(a, {}).get("present") and arms.get(b, {}).get("present"):
            diffs.append(measure(arms[a]) - measure(arms[b]))
    better, worse = sum(d < 0 for d in diffs), sum(d > 0 for d in diffs)
    low, high = ev.bootstrap(diffs, f"audit-{a}v{b}-{','.join(backbones)}") if diffs else (float("nan"),) * 2
    return {"pairs": len(diffs), "fewer": better, "same": len(diffs) - better - worse, "more": worse,
            "mean_diff": round(statistics.mean(diffs), 4) if diffs else float("nan"),
            "ci_low": round(low, 4), "ci_high": round(high, 4), "p": ev.sign_test(better, worse)}


def sheet(numbers: list[dict], evidence: dict, out: Path, seed: str = "econgen-audit-sheet") -> int:
    """Blinded rule check: class and arm go to a separate key file.

    Per arm: 20 class 5 numbers, filled up with class 4 when class 5 runs short (rule 2), and 10 grounded."""
    rng, picked = random.Random(seed), []
    for arm in PRIMARY:
        for labels, size in (((NO_SOURCE, UNVERIFIED), 20), ((GROUNDED,), 10)):
            for label in labels:
                pool = [n for n in numbers if n["arm"] == arm and n["class"] == label]
                take = min(size, len(pool))
                picked += rng.sample(pool, take)
                size -= take
    rng.shuffle(picked)
    rows, key = [], []
    for index, item in enumerate(picked, 1):
        name = f"Q{index:02d}"
        rows.append({"item": name, "event": item["event"], "issuer": item["issuer"], "field": item["field"],
                     "number": item["number"], "sentence": item["sentence"], "evidence": evidence[item["event"]],
                     "verdict (in_evidence / valid_derivation / outside_knowledge / fabricated / extraction_error)": "",
                     "note": ""})
        key.append({"item": name, "arm": item["arm"], "backbone": item["backbone"], "class": item["class"]})
    ev._write_csv(out / "sheet.csv", rows)
    ev._write_csv(out / "sheet-key.csv", key)
    return len(rows)


def audit(output: Path, events: list[dict], root: Path, backbones=None) -> dict:
    backbones = list(backbones or ev.MODELS)
    out = output / OUT
    out.mkdir(parents=True, exist_ok=True)
    cards, numbers, all_dates, by_key, evidence = [], [], [], {}, {}
    for row in events:
        seen = visible(row)
        evidence[row["id"]] = row["evidence"]
        for backbone in backbones:
            key = f"{row['id']}-{backbone}"
            for arm, (folder, _) in ARMS.items():
                record = _read(output / folder / "cards" / f"{key}-{arm}.json") or {}
                card = record.get("card")
                summary = {"event": row["id"], "issuer": row["target"], "backbone": backbone, "arm": arm,
                           "present": card is not None, "synthesized": record.get("synthesized"),
                           "chars": sum(len(v or "") for v in (card or {}).values()), "numbers": 0,
                           **{label: 0 for label in CLASSES}, "no_source_inherited": 0,
                           "dates_background": 0, "dates_out_of_window": 0}
                if card is not None:
                    candidates = (candidate_pool(_read(output / SHORTLIST.format(key=key)), row)
                                  if arm == "A1x" else None)
                    found, card_dates = audit_card(card, row, seen, candidates)
                    summary["numbers"] = len(found)
                    for item in found:
                        summary[item["class"]] += 1
                        summary["no_source_inherited"] += bool(item["class"] == NO_SOURCE and item["inherited"])
                        numbers.append({"event": row["id"], "issuer": row["target"], "backbone": backbone,
                                        "arm": arm, **item})
                    for item in card_dates:
                        all_dates.append({"event": row["id"], "backbone": backbone, "arm": arm, **item})
                    summary["dates_background"] = sum(d["class"] == "background" for d in card_dates)
                    summary["dates_out_of_window"] = sum(d["class"] == "out_of_window" for d in card_dates)
                cards.append(summary)
                by_key.setdefault((row["id"], backbone), {})[arm] = summary

    arms = [_summaries([c for c in cards if c["arm"] == arm and c["backbone"] == b], b, arm)
            for arm in ARMS for b in backbones]
    arms += [_summaries([c for c in cards if c["arm"] == arm], "all", arm) for arm in ARMS]
    comparisons = []
    for pair in PAIRS:
        rows = [{"comparison": f"{pair[0]} vs {pair[1]}", "group": b, "measure": "no_source",
                 **_paired(by_key, pair, [b], lambda c: c[NO_SOURCE])} for b in backbones]
        for row, adjusted in zip(rows, ev.holm([r["p"] for r in rows])):
            row["holm_p"] = adjusted
        rows.append({"comparison": f"{pair[0]} vs {pair[1]}", "group": "all", "measure": "no_source",
                     **_paired(by_key, pair, backbones, lambda c: c[NO_SOURCE]), "holm_p": None})
        rows.append({"comparison": f"{pair[0]} vs {pair[1]}", "group": "all", "measure": "no_source+unverified",
                     **_paired(by_key, pair, backbones, lambda c: c[NO_SOURCE] + c[UNVERIFIED]), "holm_p": None})
        comparisons += rows
    primary = [r for r in comparisons if r["comparison"] == f"{PRIMARY[0]} vs {PRIMARY[1]}"
               and r["measure"] == "no_source"]
    pooled = next(r for r in primary if r["group"] == "all")
    direction = sum(r["fewer"] > r["more"] for r in primary if r["group"] != "all")
    decision = {"pooled_p": pooled["p"], "fewer": pooled["fewer"], "more": pooled["more"],
                "backbones_in_direction": direction,
                "faithfulness_gain": pooled["p"] < .05 and pooled["fewer"] > pooled["more"] and direction >= 5}

    ev._write_csv(out / "cards.csv", cards)
    ev._write_csv(out / "numbers.csv", numbers)
    ev._write_csv(out / "dates.csv", all_dates)
    ev._write_csv(out / "arms.csv", arms)
    ev._write_csv(out / "comparisons.csv", comparisons)
    items = sheet(numbers, evidence, out)
    summary = {"decision": decision, "sheet_items": items,
               "code_sha256": cohort.sha256((root / CODE).read_bytes()),
               "seals": {arm: cohort.sha256((output / folder / seal).read_bytes())
                         for arm, (folder, seal) in ARMS.items() if (output / folder / seal).exists()},
               "arms": [a for a in arms if a["group"] == "all"],
               "comparisons": [c for c in comparisons if c["group"] == "all"]}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", type=Path, default=ev.OUTPUT)
    parser.add_argument("--backbones", help=f"comma-separated subset of {','.join(ev.MODELS)}")
    args = parser.parse_args()
    root = Path.cwd()
    events, _ = ev.load_events(root, "dev72")
    summary = audit(args.output, events, root, ev.subset(ev.MODELS, args.backbones))
    print(json.dumps({k: summary[k] for k in ("decision", "sheet_items", "arms", "comparisons")},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
