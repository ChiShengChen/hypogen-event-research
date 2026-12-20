"""Extract numeric outlooks from two explicitly supported layouts. Local files only."""

import argparse
import html
import json
import re
import subprocess
from collections import Counter
from datetime import date, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit

from research_app.analyst_followup import TZ
from research_app.analyst_numbers import Guidance
from research_app.tw_earnings import check_link

NUM = r"([0-9]{1,2}(?:\.[0-9]{1,2})?)%"
ORD = ("first", "second", "third", "fourth")


def one(pattern, text):
    found = list(re.finditer(pattern, text, re.IGNORECASE))
    if len(found) != 1:
        raise ValueError("missing or ambiguous field")
    return found[0]


def render(raw):
    if raw.startswith(b"%PDF"):

        def read(cmd):
            return subprocess.run(
                cmd, input=raw, capture_output=True, timeout=20, check=True
            ).stdout

        try:
            if b"copy:no" in read(["pdfinfo", "-"]):
                return ""
            text = read(["pdftotext", "-layout", "-", "-"]).decode()
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            return ""
    else:
        s = re.sub(
            r"<(style|script)\b[^>]*>.*?</\1>",
            " ",
            raw.decode("utf-8-sig"),
            flags=re.DOTALL | re.IGNORECASE,
        )
        text = html.unescape(re.sub(r"<[^>]+>", " ", s))
    s = "\f".join(" ".join(page.split()) for page in text.split("\f")).strip()
    return s if len(s) >= 100 else ""


def layout(code, url):
    check_link(url)
    u = urlsplit(url)
    if u.port not in (443, None):
        raise ValueError("unexpected port")
    if (
        code == "2330"
        and u.hostname == "www.sec.gov"
        and re.fullmatch(
            r"/Archives/edgar/data/1046179/\d{18}/[a-zA-Z0-9_-]+\.htm", u.path
        )
    ):
        return "sec"
    if (
        code == "2454"
        and u.hostname == "www.mediatek.com"
        and u.path.endswith("/Presentation.pdf")
    ):
        return "slides"
    return None


def extract(code, target, published, url, text):
    """Refuse to infer single values from approximate phrases or actual results."""
    y, q = int(target[:4]), int(target[-1])
    prev_y, prev_q = y - (q == 1), q - 1 or 4
    if (published.year, (published.month + 2) // 3) != (y, q):
        raise ValueError("wrong publication quarter")
    kind = layout(code, url)
    if kind == "sec":
        h = one(
            r"TSMC Reports (\w+) Quarter EPS .*?(\w{3})\. (\d{1,2}, \d{4})\s*--\s*TSMC \(TWSE: 2330,",
            text[:360],
        )
        if (
            h[1].lower() != ORD[prev_q - 1]
            or datetime.strptime(h[2] + " " + h[3], "%b %d, %Y").date() != published
        ):
            raise ValueError("issuer release mismatch")
        head = one(
            r"management expects the overall performance for (\w+) quarter (\d{4}) to be as follows:",
            text,
        )
        if (head[1].lower(), int(head[2])) != (ORD[q - 1], y):
            raise ValueError("wrong target")
        section = text[head.end() : head.end() + 570]
        pair = r" is expected to be between " + NUM + r" and " + NUM
        gross = one(r"Gross profit margin" + pair + r";", section)
        op = one(r"Operating profit margin" + pair + r"\.", section)
        if gross.end() > op.start() or re.search(
            r"\b(?:not|withdrawn|revised|except)\b", section[: op.end()], re.IGNORECASE
        ):
            raise ValueError("unclear outlook")
        return Guidance(
            gross_pct=tuple(map(float, gross.groups())),
            operating_pct=tuple(map(float, op.groups())),
            locator="SEC 6-K, earnings release, outlook",
        )
    if kind == "slides":
        pages = text.split("\f")
        title = one(
            r"MediaTek (\d{4})-Q(\d) Investor Conference (\w+ \d{1,2}, \d{4})", pages[0]
        )
        if (int(title[1]), int(title[2])) != (prev_y, prev_q) or datetime.strptime(
            title[3], "%B %d, %Y"
        ).date() != published:
            raise ValueError("conference mismatch")
        matches = [
            (i, p)
            for i, p in enumerate(pages, 1)
            if "Business Outlook" in p and "we currently expect:" in p
        ]
        if len(matches) != 1:
            raise ValueError("ambiguous slide")
        i, section = matches[0]
        one(rf"Business Outlook For {y}-Q{q}, we currently expect:", section)
        if re.search(r"\b(?:not|withdrawn|revised|except)\b", section, re.IGNORECASE):
            raise ValueError("unclear outlook")

        def band(label):
            pair = one(
                r"Consolidated " + label + r": " + NUM + r" ± " + NUM + r"(?!\d)",
                section,
            )
            a, b = map(float, pair.groups())
            return round(a - b, 6), round(a + b, 6)

        return Guidance(
            gross_pct=band("gross margin"),
            cost_pct=band("operating expense ratio"),
            locator=f"Investor conference, Business Outlook p.{i}",
        )
    raise ValueError("unsupported layout")


def challenge(code, target, day, url, text):
    other = "2330" if code == "2454" else "2454"
    wrong = str(int(target[:4]) - 1) + target[4:]
    cases = {
        "issuer": (other, target, day, url, text),
        "year": (code, wrong, day, url, text),
        "day": (code, target, day + timedelta(days=1), url, text),
        "host": (code, target, day, "https://example.org/Presentation.pdf", text),
        "duplicate": (code, target, day, url, text + "\f" + text),
    }
    for k, args in cases.items():
        try:
            extract(*args)
        except ValueError:
            continue
        raise ValueError("deliberate error accepted: " + k)
    return list(cases)


def derive(index):
    rows = []
    rejected = Counter()
    for meta in json.loads(index.read_text()):
        r = dict(meta)
        name = r.pop("file")
        if Path(name).name != name or (index.parent / name).is_symlink():
            raise ValueError("invalid file")
        raw = (index.parent / name).read_bytes()
        if sha256(raw).hexdigest() != r["sha256"]:
            raise ValueError("snapshot mismatch")
        text = render(raw)
        stamp = datetime.fromisoformat(r["retrieved"])
        day = date.fromisoformat(r["published"])
        if stamp.utcoffset() is None or stamp.astimezone(TZ).date() < day:
            raise ValueError("invalid timestamp")
        args = (r["code"], r["target"], day, r["source"], text)
        band = None
        if text and layout(r["code"], r["source"]):
            band = extract(*args).model_dump(mode="json")
            rejected.update(challenge(*args))
        rows.append(
            dict(
                **r,
                chars=len(text),
                text_hash=sha256(text.encode()).hexdigest(),
                band=band,
            )
        )
    return rows, dict(rejected)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("index", type=Path)
    ap.add_argument("folder", type=Path)
    args = ap.parse_args()
    receipts, checks = derive(args.index)
    args.folder.mkdir(parents=True, exist_ok=True)
    for name, data in (("receipts", receipts), ("challenges", checks)):
        (args.folder / (name + ".json")).write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        )
