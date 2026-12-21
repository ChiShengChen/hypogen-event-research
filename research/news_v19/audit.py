"""Cross-check target facts against original inline XBRL, independent of CompanyFacts."""

from pathlib import Path
import gzip, hashlib, json, re, sys
from decimal import Decimal
from .trial import read
from .sources import days


def tag(s, key):
    match = re.search(r"<xbrli:" + key + r">([^<]+)<", s, re.I)
    return match[1] if match else None


def fields(raw, r):
    s = raw.decode("utf-8")
    periods = {}
    for name, body in re.findall(
        r'<xbrli:context\b[^>]*?\bid="([^"]+)"[^>]*>(.*?)</xbrli:context>',
        s,
        re.S | re.I,
    ):
        if re.search("explicitMember|typedMember", body, re.I):
            continue
        if tag(body, "instant") == r["end"]:
            periods[name] = "stock"
        if tag(body, "endDate") == r["end"]:
            span = days(tag(body, "startDate"), r["end"])
            if 350 <= span <= 379 if r["fp"] == "FY" else 75 <= span <= 105:
                periods[name] = "flow"
    names = {
        "us-gaap:inventorynet": "metric",
        "us-gaap:grossprofit": "gp",
        "us-gaap:revenuefromcontractwithcustomerexcludingassessedtax": "sales",
    }
    out = {}
    for attrs, body in re.findall(
        r"<ix:nonfraction\b([^>]*)>(.*?)</ix:nonfraction>", s, re.S | re.I
    ):
        if not any(t in attrs.lower() for t in names):
            continue
        a = dict((k.lower(), v) for k, v in re.findall(r'([\w:]+)="([^"]+)"', attrs))
        k = names.get(a.get("name", "").lower())
        if not k or periods.get(a.get("contextref")) != (
            "stock" if k == "metric" else "flow"
        ):
            continue
        v = Decimal(re.sub(r"<[^>]*>", "", body).replace(",", "").strip()) * 10 ** int(
            a.get("scale", 0)
        )
        if a.get("sign") == "-":
            v = -v
        precision = a.get("decimals", "INF").upper()
        step = Decimal(0) if precision == "INF" else Decimal(10) ** (-int(precision))
        out.setdefault(k, []).append((step, v))
    selected = {}
    for k, entries in out.items():
        step, value = min(entries)
        if any(
            (v != value and prec == step) or abs(v - value) > (prec + step) / 2
            for prec, v in entries
        ):
            raise ValueError("inconsistent duplicate " + k)
        selected[k] = int(value)
    return selected


def verify(cache):
    results = {}
    for t, firm in read("releases.json").items():
        for j, r in enumerate(firm["rows"][9:]):
            key = t + str(j)
            raw = gzip.decompress((cache / (key + ".htm.gz")).read_bytes())
            link = (cache / (key + ".txt")).read_text().splitlines()[0]
            if not link.startswith(r["url"].rsplit("/", 1)[0] + "/"):
                raise ValueError("wrong filing")
            values = fields(raw, r)
            target = {
                k: r["annual_" + k] if k != "metric" and r["fp"] == "FY" else r[k]
                for k in ("metric", "sales", "gp")
            }
            if values != target:
                raise ValueError((key, values, target))
            results[key] = dict(
                url=link, sha256=hashlib.sha256(raw).hexdigest(), facts=values
            )
    return results


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1])), indent=2))
