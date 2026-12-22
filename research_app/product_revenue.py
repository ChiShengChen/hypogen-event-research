"""Revenue by product and by segment, read from the XBRL tags of an issuer's latest SEC report.

A long brief can size an event only if it knows how much revenue the affected product carries.
Company Facts, which ``sec_quarters`` reads, leaves breakdowns out, so this module opens the
filing's own instance document. Only a ticker is sent to the SEC. It never searches, estimates
or adds up rows, and a missing breakdown is reported, not filled in.
"""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import json
import re
from urllib.error import HTTPError
import xml.etree.ElementTree as ET

from .schema import Document

LIMIT = 40_000_000  # large banks file instance documents of about 20 MB
MAX_ROWS = 12
FORMS = ("10-Q", "10-K", "20-F", "40-F")
# In order of preference. A company's total and its breakdown usually share one tag.
REVENUE = ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "RevenueFromContractWithCustomerIncludingAssessedTax",
           "SalesRevenueNet", "RevenuesNetOfInterestExpense", "Revenue", "RevenueFromContractsWithCustomers")
AXES = {"ProductOrServiceAxis": "product", "ProductsAndServicesAxis": "product",
        "StatementBusinessSegmentsAxis": "segment", "SegmentsAxis": "segment"}
# Segment tables often carry this marker, and then include sales between segments. Any other member on the
# axis is an elimination or a reconciling item.
CONSOLIDATION = {"ConsolidationItemsAxis", "SegmentConsolidationItemsAxis"}
OPERATING = "OperatingSegmentsMember"
GENERIC = {"ProductMember", "ServiceMember", "ServiceOtherMember"}  # says no more than "goods" and "services"
CURRENCIES = {"USD": "美元", "EUR": "歐元", "GBP": "英鎊", "JPY": "日圓", "TWD": "新台幣", "CAD": "加元", "HKD": "港元", "CNY": "人民幣"}
TITLES = {"product": "產品與服務", "segment": "部門"}
# The feed gives acceptance times as UTC. Should one be Eastern time, a past cutoff must not see it early.
STAMP_MARGIN = timedelta(hours=5)

REASONS = {
    "added": "已從最近一份財報加入產品或部門營收。",
    "no_ticker": "沒有股票代號，未查財報營收拆分。",
    "unconfigured": "未設定 SEC_USER_AGENT（機構名稱與聯絡信箱），未查財報營收拆分。",
    "not_listed": "SEC 名單沒有唯一對應的代號，未取得營收拆分。",
    "no_filing": "截止時間前找不到可讀的季報或年報。",
    "no_breakdown": "最近的財報沒有標記產品或部門營收。",
    "failed": "讀取 SEC 財報失敗，未取得營收拆分。這不代表公司沒有揭露。",
}


class Unavailable(Exception):
    """Carries one of the REASONS keys."""


def _local(name):
    return name.rsplit("}", 1)[-1].rsplit(":", 1)[-1]


def _day(value):
    return date.fromisoformat(value.strip()[:10])


def member_label(member, labels=None):
    """The company's own label, or the words of the tag: ``aapl:GreaterChinaSegmentMember`` -> ``Greater China``."""
    known = (labels or {}).get(member.replace(":", "_"))
    if known:
        return known
    name = re.sub(r"(Segment)?(Member|Domain)$", "", _local(member)) or _local(member)
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", name).strip()


def _tree(raw):
    if b"<!DOCTYPE" in raw[:4096] or b"<!ENTITY" in raw[:4096]:
        raise ValueError("unexpected document type declaration")
    return ET.fromstring(raw)


def read_labels(raw):
    """``{"aapl_IPhoneMember": "iPhone"}`` from a filing's label file; the short label wins over the standard one."""
    names, texts, arcs = {}, {}, []
    for node in _tree(raw).iter():
        kind, get = _local(node.tag), {_local(k): v for k, v in node.attrib.items()}
        if kind == "loc":
            names[get.get("label")] = get.get("href", "").rsplit("#", 1)[-1]
        elif kind == "labelArc":
            arcs.append((get.get("from"), get.get("to")))
        elif kind == "label" and get.get("lang", "en").startswith("en"):
            role, text = get.get("role", "").rsplit("/", 1)[-1], " ".join((node.text or "").split())
            if role in ("label", "terseLabel") and text:
                texts.setdefault(get.get("label"), {})[role] = re.sub(r"\s*\[(Member|Domain)\]$", "", text)
    out = {}
    for start, end in arcs:
        found = texts.get(end, {})
        if start in names and found:
            out[names[start]] = found.get("terseLabel") or found["label"]
    return out


def facts(raw):
    """Read the revenue facts of one instance document: ``(dei, [(tag, start, end, dims, currency, value, precision)])``."""
    root = _tree(raw)
    contexts, units, dei, rows = {}, {}, {}, []
    for node in root:
        kind = _local(node.tag)
        if kind == "context":
            parts = {_local(x.tag): (x.text or "").strip() for x in node.iter()}
            dims = {_local(x.get("dimension")): (x.text or "").strip() for x in node.iter() if _local(x.tag) == "explicitMember"}
            if "startDate" in parts and "endDate" in parts and "typedMember" not in parts:
                contexts[node.get("id")] = (_day(parts["startDate"]), _day(parts["endDate"]), dims)
        elif kind == "unit":
            measures = [(x.text or "").strip() for x in node.iter() if _local(x.tag) == "measure"]
            if len(measures) == 1 and "iso4217" in measures[0].lower():
                units[node.get("id")] = _local(measures[0])
        elif kind == "schemaRef":
            dei["schema"] = next((v for k, v in node.attrib.items() if _local(k) == "href"), "")
        elif kind in ("DocumentType", "DocumentPeriodEndDate", "EntityRegistrantName"):
            dei.setdefault(kind, " ".join((node.text or "").split()))
    for node in root:
        tag, context, unit = _local(node.tag), contexts.get(node.get("contextRef")), units.get(node.get("unitRef"))
        if tag not in REVENUE or not context or not unit or not (node.text or "").strip():
            continue
        try:
            value = Decimal(node.text.strip())
            precision = 99 if node.get("decimals") in (None, "INF") else int(node.get("decimals"))
        except (InvalidOperation, ValueError):
            continue
        rows.append((tag, *context, unit, value, precision))
    return dei, rows


def _split(dims):
    """``(marked, segment, product)`` for a context this module can use, else None."""
    found, marked = {"segment": None, "product": None}, False
    for axis, member in dims.items():
        if axis in AXES:
            found[AXES[axis]] = member
        elif axis in CONSOLIDATION and _local(member) == OPERATING:
            marked = True
        else:
            return None
    return marked, found["segment"], found["product"]


def _collect(rows, start, end, unit):
    """``{tag: {(marked, segment, product): value}}`` for one period; a figure stated twice with different values is dropped."""
    best, clash = {}, set()
    for tag, s, e, dims, u, value, precision in rows:
        key = _split(dims)
        if key is None or (s, e, u) != (start, end, unit):
            continue
        # The same figure may appear rounded in the text and exact in a table.
        old = best.setdefault(tag, {}).get(key)
        if old and abs(old[0] - value) > Decimal(10) ** -min(old[1], precision) / 2:
            clash.add((tag, key))
        if old is None or precision > old[1]:
            best[tag][key] = (value, precision)
    return {tag: {k: v for k, (v, _) in values.items() if (tag, k) not in clash} for tag, values in best.items()}


def _table(values, name):
    """The fullest set of rows for one table. Sales to customers win over figures that include other segments."""
    def pick(marked, segment, product):
        return {k: v for k, v in values.items() if (k[0], bool(k[1]), bool(k[2])) == (marked, segment, product)}

    def fuller(segment, product):
        plain, marked = pick(False, segment, product), pick(True, segment, product)
        return marked if len(marked) > len(plain) else plain

    if name == "segment":
        return fuller(True, False)
    alone, nested = fuller(False, True), fuller(True, True)
    named = {k[2] for k in nested if _local(k[2]) not in GENERIC}
    # Some companies name their products only inside a segment.
    if len(named) >= 2 and all(_local(k[2]) in GENERIC for k in alone):
        return nested
    return alone or nested


def breakdown(raw, get_labels=None):
    """Tables for the report's own period, with the year-earlier figures the same document carries.

    ``get_labels`` receives the name of the label file; without it, or if it fails, the tags' own words are used.
    """
    dei, rows = facts(raw)
    end, annual = _day(dei["DocumentPeriodEndDate"]), not dei["DocumentType"].startswith("10-Q")
    low, high = (340, 385) if annual else (70, 125)  # a retail quarter can have 16 weeks
    periods = {(s, e, u) for _, s, e, _, u, _, _ in rows if low <= (e - s).days <= high and abs((e - end).days) <= 7}
    if not periods:
        return None
    # Convenience translations exist; the reporting currency carries more figures.
    start, end, unit = max(periods, key=lambda p: (sum((s, e, u) == p for _, s, e, _, u, _, _ in rows), p[1]))
    current = _collect(rows, start, end, unit)
    earlier = {(s, e) for _, s, e, _, u, _, _ in rows
               if u == unit and low <= (e - s).days <= high and 350 <= (end - e).days <= 380}
    prior = _collect(rows, *max(earlier, key=lambda p: p[1]), unit) if earlier else {}
    whole = (False, None, None)
    totals = {tag: values[whole] for tag, values in current.items() if whole in values}
    # "Revenues" may include leases and interest beside contracts; use the widest figure for the company total.
    total_tag = max(totals, key=lambda t: totals[t], default=None)
    out = {"company": dei.get("EntityRegistrantName", ""), "form": dei["DocumentType"], "start": start, "end": end, "unit": unit,
           "months": 12 if annual else 3, "total": totals.get(total_tag), "prior_total": prior.get(total_tag, {}).get(whole), "tables": {}}
    labels = {}
    if get_labels and dei.get("schema", "").endswith(".xsd"):
        try:
            labels = read_labels(get_labels(dei["schema"].removesuffix(".xsd") + "_lab.xml"))
        except (OSError, ValueError, KeyError, ET.ParseError):
            pass  # names are a convenience; the figures stand without them
    for name in TITLES:
        options = {tag: _table(values, name) for tag, values in current.items()}
        tag = max(options, key=lambda t: (len(options[t]), -REVENUE.index(t)), default=None)
        if tag is None or not options[tag]:
            continue
        before, table = prior.get(tag, {}), options[tag]
        lines = [{"label": " / ".join(member_label(m, labels) for m in key[1:] if m), "value": value, "prior": before.get(key),
                  "offset": value < 0 or any("elimination" in m.lower() for m in key[1:] if m)}
                 for key, value in sorted(table.items(), key=lambda kv: -kv[1])]
        if out["total"] and len(lines) > 1:
            lines = [r for r in lines if r["value"] != out["total"]]  # a row that restates the total
        if not lines or (out["total"] and len(lines) == 1 and lines[0]["value"] == out["total"]):
            continue  # a single segment says nothing beyond the total
        out["tables"][name] = lines
    return out


def _money(value, unit):
    millions = value / 1_000_000
    places = 0 if abs(millions) >= 1000 else 1 if abs(millions) >= 100 else 2
    return f"{millions:,.{places}f} 百萬{CURRENCIES.get(unit, unit)}"


def _change(value, prior):
    if not prior or prior < 0:
        return ""
    return f"，去年同期 {{}}，年增 {(value / prior - 1) * 100:+.1f}%"


def paragraphs(found):
    """One evidence paragraph per table, with the arithmetic already done."""
    unit, total = found["unit"], found["total"]
    span = "全年" if found["months"] == 12 else "單季"
    head = f"{found['company']} 至 {found['end']} 的{span}（{found['form']}，程式讀取財報 XBRL 標記）。"
    if total:
        head += f"公司總營收 {_money(total, unit)}" + _change(total, found["prior_total"]).format(_money(found["prior_total"] or 0, unit)) + "。"
    out = {}
    for name, rows in found["tables"].items():
        lines, offsets = [], [r for r in rows if r["offset"]]
        rows = [r for r in rows if not r["offset"]]
        for row in rows[:MAX_ROWS]:
            share = f"，占總營收 {row['value'] / total * 100:.1f}%" if total and total > 0 else ""
            lines.append(f"{row['label']} {_money(row['value'], unit)}{share}"
                         + _change(row["value"], row["prior"]).format(_money(row["prior"] or 0, unit)))
        note = f"另有 {len(rows) - MAX_ROWS} 項較小者未列。" if len(rows) > MAX_ROWS else ""
        if total and total > 0:
            covered = sum(r["value"] for r in rows) / total
            if covered > Decimal("1.005"):
                note += "各項相加大於總營收，表示有上下層或部門間銷售，不可相加。"
            elif covered < Decimal("0.995"):
                note += f"各項合計占總營收 {covered * 100:.1f}%，其餘未標記。"
        if offsets:
            note += "沖銷或負值項目未列。"
        if lines:
            out[name] = f"{head}依{TITLES[name]}：" + "；".join(lines) + "。" + note
    return out


def find_ticker(text):
    """A ticker written with its US exchange, as press releases do. Two different ones are ambiguous."""
    pattern = r"\b(?:NASDAQ|NYSE(?:\s+(?:American|Arca|MKT))?)(?:\s*(?:GS|GM|CM))?\s*[:：]\s*\"?([A-Z]{1,5}(?:[.\-][A-Z])?)\b"
    found = {m.upper().replace(".", "-") for m in re.findall(pattern, text, re.I)}
    return found.pop() if len(found) == 1 else None


def _filings(feed, cutoff, live):
    recent = feed["filings"]["recent"]
    names = ("form", "accessionNumber", "acceptanceDateTime", "primaryDocument")
    for form, accession, stamp, document in zip(*(recent[n] for n in names), strict=True):
        accepted = datetime.fromisoformat(stamp)
        known = accepted if live else accepted + STAMP_MARGIN
        if (form in FORMS and known <= cutoff and re.fullmatch(r"\d{10}-\d{2}-\d{6}", accession)
                and re.fullmatch(r"[A-Za-z0-9_.\-]+\.html?", document or "")):
            yield form, accession, accepted, document


def lookup(ticker, cutoff, get, *, live):
    """Return ``[(Document, found)]``: the newest report, and the newest annual one if only that names products.

    Many companies break products out once a year and give segments every quarter.
    """
    listing = json.loads(get("https://www.sec.gov/files/company_tickers.json"))
    wanted = ticker.upper().replace(".", "-")
    ciks = {int(r["cik_str"]) for r in listing.values() if r["ticker"].upper() == wanted}
    if len(ciks) != 1:
        raise Unavailable("not_listed")
    cik = ciks.pop()
    feed = json.loads(get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json"))
    if int(feed["cik"]) != cik:
        raise ValueError("issuer mismatch")
    filings = sorted(_filings(feed, cutoff, live), key=lambda f: f[2], reverse=True)
    if not filings:
        raise Unavailable("no_filing")
    out, seen = [], set()
    for _, accession, accepted, document in filings[:1] + [f for f in filings[1:] if f[0] != "10-Q"][:1]:
        folder = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/"
        found = breakdown(get(folder + re.sub(r"\.html?$", "_htm.xml", document)), lambda name: get(folder + _file(name)))
        texts = {name: text for name, text in paragraphs(found).items() if name not in seen} if found else {}
        if texts:
            seen |= texts.keys()
            # SEC's acceptance, not our retrieval, is when the figures became public.
            out.append((Document(id=f"sec-revenue-{accession}", source=folder + document, kind="disclosure", text_format="summary",
                                 availability_basis="vendor_point_in_time", published_at=accepted, obtained_at=accepted,
                                 paragraphs=texts), found))
        if "product" in seen:
            break
    if not out:
        raise Unavailable("no_breakdown")
    return out


def _file(name):
    if not re.fullmatch(r"[A-Za-z0-9_.\-]+", name):
        raise ValueError("unexpected file name")
    return name


def problem(exc):
    """What stopped the download, in words an analyst can act on."""
    if isinstance(exc, HTTPError):
        cause = "SEC 拒絕連線，請確認 SEC_USER_AGENT 有機構名稱與信箱，或稍後再試" if exc.code in (403, 429) else "SEC 沒有回傳檔案"
        return f"{cause}（HTTP {exc.code}，{exc.url}）"
    if isinstance(exc, OSError):
        return f"連不到 SEC，可能被網路、防火牆或沙箱擋住（{getattr(exc, 'reason', None) or exc}）"
    return f"檔案內容無法解析（{type(exc).__name__}）"


def enrich(event, ticker, get, *, live):
    """Add the breakdown to an event. Any failure leaves the event as it was, with the reason."""
    def result(status, **extra):
        return {"status": status, "reason": REASONS[status], "ticker": ticker, **extra}

    if not ticker:
        return event, result("no_ticker")
    if get is None:
        return event, result("unconfigured")
    try:
        rows = lookup(ticker, event.as_of.astimezone(timezone.utc), get, live=live)
    except Unavailable as exc:
        return event, result(str(exc))
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError) as exc:
        return event, result("failed", problem=problem(exc))
    known = {d.id for d in event.documents}
    docs = [doc for doc, _ in rows if doc.id not in known]
    return event.model_copy(update={"documents": [*event.documents, *docs]}), result(
        "added", company=rows[0][1]["company"], reports=[
            {"form": found["form"], "period_end": found["end"].isoformat(), "source": doc.source, "tables": sorted(doc.paragraphs)}
            for doc, found in rows])


def reader():
    """The SEC asks callers to identify themselves; without SEC_USER_AGENT nothing is fetched."""
    from .filing_discovery import sec_reader

    try:
        return sec_reader(LIMIT)
    except ValueError:
        return None


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Print revenue by product and segment from the latest SEC report.")
    parser.add_argument("ticker")
    args, get = parser.parse_args(), reader()
    if get is None:
        raise SystemExit(REASONS["unconfigured"])
    try:
        rows = lookup(args.ticker, datetime.now(timezone.utc), get, live=True)
    except Unavailable as exc:
        raise SystemExit(REASONS[str(exc)])
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError) as exc:
        raise SystemExit(problem(exc))
    for doc, _ in rows:
        print(doc.source, *doc.paragraphs.values(), sep="\n\n", end="\n\n")


if __name__ == "__main__":
    main()
