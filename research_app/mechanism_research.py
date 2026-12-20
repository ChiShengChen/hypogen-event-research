"""Read dated sources, propose competing tests and keep numerical risk separate."""

import json
import re
from datetime import UTC, date, datetime
from hashlib import sha256
from math import isfinite

from .filing_discovery import LIMIT, _Exhibits
from .research_selection import ALERT

CHANNELS = {
    "price": (
        r"pric(?:e|es|ing)|rate increases?|surcharges?",
        "realized price at constant mix",
    ),
    "units": (
        r"volumes?|units?|shipments?|traffic|quantit(?:y|ies)",
        "units delivered at fixed perimeter",
    ),
    "demand": (
        r"demand|orders?|bookings|backlog|customers?",
        "new orders net of cancellations",
    ),
    "mix": (r"mix|assortment", "sales share by product at prior prices"),
    "fx": (
        r"currency|currencies|exchange rates?|FX|translation",
        "reported less constant-currency growth",
    ),
    "scope": (
        r"acquisition[s]?|acquired|divest\w+|dispos\w+|merger",
        "consolidated less comparable-perimeter sales",
    ),
    "cost": (
        r"costs?|expenses?|inflation|freight|labor|tariffs?|fuel|energy|materials?",
        "unit input costs at constant mix",
    ),
    "timing": (
        r"timing|delay\w*|calendar|days|deferr\w*",
        "sales shifted into the adjacent period",
    ),
}
CAUSE = r"\b(?:due to|attribut\w+ to|driven by|reflect(?:s|ed|ing)|result(?:ed|ing) (?:from|in)|because of|caused by|offset by|contributed to|led to|as a result of|primarily from)\b"
FUTURE = r"\b(?:outlook|guidance|project(?:ed|s)?|forecast\w*|expects?|anticipat\w+|estimates?|targeting|will)\b"
FINANCE = r"\b(?:revenues?|sales|turnover|margins?|gross profit|operating (?:profit|income|loss)|EBITDA|earnings|EPS)\b"
CAUTION = r"\b(?:might|could|would|may (?!\d)|risk factors?|if|potentially|possible|uncertaint\w+|not due to|not driven|no impact|not attributable)\b"
HOST = "https://www.sec.gov"


def fingerprint(data):
    return sha256(data).hexdigest()


def collect(cik, start, cutoff, get, *, accession=None):
    """get(url) returns bytes or None. Read only the latest matching filing per form."""
    if (
        not re.fullmatch(r"[0-9]{10}", cik)
        or not int(cik)
        or date.fromisoformat(start) > date.fromisoformat(cutoff)
    ):
        raise ValueError("invalid issuer or window")
    trace = []
    docs = []

    def read(url):
        data = get(url)
        trace.append({"url": url, "sha256": fingerprint(data) if data else None})
        if data and len(data) > LIMIT:
            raise ValueError("oversized SEC response")
        return data

    sub = read(f"https://data.sec.gov/submissions/CIK{cik}.json")
    if not sub:
        return docs, trace
    info = json.loads(sub)
    if int(info["cik"]) != int(cik):
        raise ValueError("issuer mismatch")
    r = info["filings"]["recent"]
    for kind, form in (("report", "10-Q"), ("release", "8-K")):
        options = []
        for i, day in enumerate(r["filingDate"]):
            if r["form"][i] != form or not start <= day <= cutoff:
                continue
            if kind == "release" and "2.02" not in r["items"][i].split(","):
                continue
            if kind == "report" and accession and r["accessionNumber"][i] != accession:
                continue
            stamp = datetime.fromisoformat(r["acceptanceDateTime"][i])
            if stamp.tzinfo and stamp.astimezone(UTC).date() <= date.fromisoformat(
                cutoff
            ):
                options.append((stamp, i))
        if not options:
            continue
        stamp, i = max(options)
        a = r["accessionNumber"][i]
        if not re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}", a):
            raise ValueError("invalid accession")
        path = f"/Archives/edgar/data/{int(cik)}/{a.replace('-', '')}/"
        if kind == "report":
            url = path + r["primaryDocument"][i]
        else:
            index = read(HOST + path + a + "-index.html")
            if not index:
                continue
            parser = _Exhibits()
            parser.feed(index.decode("utf-8-sig", "replace"))
            if len(parser.urls) != 1:
                continue
            url = next(iter(parser.urls))
        if not re.fullmatch(re.escape(path) + r"[A-Za-z0-9_.-]+\.html?", url):
            continue
        raw = read(HOST + url)
        if raw:
            docs.append(
                dict(
                    trace[-1],
                    issuer=cik,
                    kind=kind,
                    filed=r["filingDate"][i],
                    accepted=stamp.isoformat(),
                    accession=a,
                    raw=raw,
                )
            )
    return docs, trace


def blocks(raw):
    """Visible normalized blocks, including exhibit table rows. No network or scripts."""
    from lxml import html

    root = html.fromstring(
        raw, parser=html.HTMLParser(no_network=True, encoding="utf-8")
    )
    for n in root.xpath("//*"):
        if (
            n.tag in {"style", "script", "noscript", "ix:hidden", "ix:header"}
            or "hidden" in n.attrib
            or re.search(
                r"(display:none|visibility:hidden)",
                re.sub(r"\s", "", n.get("style", "").lower()),
            )
        ) and n.getparent() is not None:
            n.drop_tree()
    out = []
    for n in root.xpath(
        "//tr[not(.//tr)] | //p[not(ancestor::tr or ancestor::li)] | //li[not(ancestor::tr)] | //div[not(ancestor::tr or ancestor::p or ancestor::li or .//tr or .//div or .//p or .//li)]"
    ):
        s = " ".join((" " if n.tag == "tr" else "").join(n.itertext()).split())
        if s:
            out.append(s)
    return out


def has(pattern, s):
    return bool(re.search(pattern, s, re.IGNORECASE))


def channels(s):
    return [k for k, (p, _) in CHANNELS.items() if has(r"\b(?:" + p + r")\b", s)]


def forward_metric(s):
    """Require forecast context AND a quantified outlook, not just a beat vs guidance."""
    if has(
        r"reports? (?:record |first |second |q[1-4])|exceed\w*|ahead of|above (?:our|the)|high(?:er)? end of|repurchase|stock buyback|delivered|compared (?:to|with)|safe harbor|forward.looking|NASDAQ|NYSE|reconciliation",
        s,
    ):
        return False
    return (
        has(FUTURE, s)
        and has(FINANCE, s)
        and has(r"\b(202[5-9]|Q[1-4]|quarter|year|fiscal)\b", s)
        and has(
            r"\d[\d.]*\s*(?:%|million|billion|[-–]|to\b)|\$\s*\d|digit (?:\w+ ){0,3}growth",
            s,
        )
        and has(
            r"range|between|expects?|anticipat\w+|projects?|to \$|to \d|[-–]\s*\$?\d|above \$|at least|approximately|digit|greater than",
            s,
        )
        and not has(CAUTION, s)
    )


def extract(doc, cutoff):
    if doc["filed"] > cutoff or fingerprint(doc["raw"]) != doc["sha256"]:
        raise ValueError("late or changed source")
    lines = blocks(doc["raw"])
    found = {"attribution": [], "guidance": [], "caution": []}
    seen = set()

    def add(i, quote, role, weight):
        if (quote, role) in seen or len(quote) > 800:
            return
        seen.add((quote, role))
        found[role].append(
            {
                "block": i,
                "quote": quote,
                "kind": doc["kind"],
                "role": role,
                "channels": channels(quote),
                "weight": weight,
                "quote_sha256": fingerprint(quote.encode()),
            }
        )

    for i, line in enumerate(lines):
        if len(line) > 6000:
            continue
        if (
            doc["kind"] == "release"
            and has(FUTURE, line)
            and len(line) < 260
            and not has(r"forward.looking|disclaim|prior year results", line)
        ):
            for j in range(i, min(i + 8, len(lines))):
                window = " ".join(lines[i : j + 1])
                if forward_metric(window):
                    if not has(CAUTION, window):
                        add(
                            i,
                            window,
                            "guidance",
                            4
                            + int(has(r"revenues?|sales", window))
                            + int(has(r"guidance|outlook", line)),
                        )
                    break
        for s in re.split(r"(?<=[.!?])\s+(?=[A-Z“•])", line):
            if (
                not 40 <= len(s) <= 800
                or not has(FINANCE, s)
                or s.lower().endswith(("offset by", "driven by"))
            ):
                continue
            if has(
                r"for purposes of|department of revenue|market risk|deferred revenue|cash flows? (?:from|provided)|net cash (?:from|provided)|as defined|the term |timing of customer invoices|(?:attributable|related) to (?:a |the )?(?:divestiture|disposition).{0,100}excluded",
                s,
            ):
                continue
            ch = channels(s)
            if has(CAUTION, s):
                if ch:
                    add(i, s, "caution", int(has(CAUSE, s)))
            elif has(FUTURE, s):
                if doc["kind"] == "release" and forward_metric(s):
                    add(i, s, "guidance", 3 + int(has("revenue|sales", s)))
            elif (
                has(CAUSE, s)
                and ch
                and has(
                    r"increas|decreas|declin|grew|growth|chang|higher|lower|improv|fell|rose|down |up |impact",
                    s,
                )
            ):
                weight = (
                    -3
                    * int(
                        has(
                            r"cost of (sales|revenues?)|sales and marketing|operating profit|exclud\w+ the impact",
                            s,
                        )
                    )
                    + 3 * int(has(r"\b(sales|revenues?)\b", s))
                    + 2 * int(has(r"\d", s))
                    + int(has("offset", s))
                    + min(3, len(ch))
                )
                add(i, s, "attribution", weight)
    return {
        k: sorted(v, key=lambda x: (-x["weight"], x["block"]))[:6]
        for k, v in found.items()
    }


def route(pred):
    if pred is None:
        return {
            "action": "defer",
            "pick": None,
            "shadow": None,
            "reason": "missing history",
        }
    a = pred["selected"]
    b = pred["menu"]["picks"]["error"]
    risk = pred["decision"]["scores"]
    pa, pb = risk[a]["tail"], risk[b]["tail"]
    if any(not isfinite(x) or not 0 <= x <= 1 for x in (pa, pb)):
        raise ValueError("invalid risk")
    action = "R5" if pa < ALERT else "R4" if pb < ALERT else "defer"
    shadow = a if action == "R5" else b
    return {
        "action": action,
        "pick": None if action == "defer" else shadow,
        "shadow": shadow,
        "r5_risk": pa,
        "r4_risk": pb,
        "threshold": ALERT,
    }


def intervention(base, x, y, beta, keep, fee):
    """Change in operating profit when only part of a channel remains.

    Its signed revenue is X and linked cost is Y + beta * X. Preserve
    dependence on the same X, even when pass-through is greater than one.
    """
    x0, x1 = x
    y0, y1 = y
    if (
        not all(isfinite(v) for v in (base, x0, x1, y0, y1, beta, keep, fee))
        or x0 > x1
        or y0 > y1
        or not 0 <= keep <= 1
    ):
        raise ValueError("invalid intervention")
    ends = [(1 - beta) * v for v in x]
    low, high = min(ends) - y1, max(ends) - y0
    return {
        "contribution": [low, high],
        "after": [base - (1 - keep) * v - fee for v in (high, low)],
    }


def flags(item):
    s = item["quote"]
    return [
        int(item["role"] == "attribution"),
        int(item["role"] == "guidance"),
        int(item["role"] == "context"),
        int(has(r"offset|less than|headwind|partially|more than", s)),
        int(
            has(
                r"segment|product line|division|organic|subscrip|constant|GAAP|adjusted",
                s,
            )
        ),
        int(has(r"full.year|fiscal year|annual", s)),
    ]


def value_of_evidence(weights, effects, tests, *, abstain=0.25):
    """Minimize posterior sign error plus measurement cost with a reject option.

    weights are joint evidence masses supplied by the caller. Multiple excerpts
    from one filing do not constitute independent likelihoods. Test sensitivities
    must be conditional on the same evidence. No issuer probabilities are fitted.
    """
    if not 0 <= abstain <= 1 or not weights or len(weights) != len(effects):
        raise ValueError("invalid state space")
    if any(not isfinite(v) or v < 0 for v in weights) or not all(
        map(isfinite, effects)
    ):
        raise ValueError("invalid evidence")
    total = sum(weights)
    if not isfinite(total) or total <= 0:
        raise ValueError("impossible evidence")

    def assess(mass):
        pos = sum(w for w, e in zip(mass, effects, strict=True) if e > 0)
        neg = sum(w for w, e in zip(mass, effects, strict=True) if e <= 0)
        options = {"D": abstain * (pos + neg), "P": neg, "N": pos}
        action = min(options, key=options.get) if pos + neg else None
        return {
            "positive": pos,
            "nonpositive": neg,
            "action": action,
            "loss": min(options.values()) / total,
        }

    base = assess(weights)
    winner = None
    best = base["loss"]
    search = {}
    for name, t in sorted(tests.items()):
        cost = t["cost"]
        prob = t["prob"]
        if (
            not name
            or not isfinite(cost)
            or cost < 0
            or len(prob) != len(weights)
            or any(not 0 <= p <= 1 for p in prob)
        ):
            raise ValueError("invalid test")
        yes = assess([w * p for w, p in zip(weights, prob, strict=True)])
        no = assess([w * (1 - p) for w, p in zip(weights, prob, strict=True)])
        risk = yes["loss"] + no["loss"] + cost
        search[name] = {
            "yes": yes,
            "no": no,
            "risk": risk,
            "net_gain": base["loss"] - risk,
        }
        if risk < best - 1e-12:
            winner, best = name, risk
    return {"stop": base, "query": winner, "expected_loss": best, "options": search}


def audit_policy(plan, query, yes, no):
    """Check a proposed action before applying it. Never silently replace a submitted answer."""
    if query is not None and query not in plan["options"]:
        raise ValueError("unknown probe")
    if query is None:
        answers = [plan["stop"]["action"]] * 2
    else:
        answers = [plan["options"][query][k]["action"] for k in ("yes", "no")]
    issues = []
    if query != plan["query"]:
        issues.append("query")
    for k, action, expected in zip(("yes", "no"), (yes, no), answers, strict=True):
        if action != expected:
            issues.append(k)
    return {"review": issues, "consistent": not issues}
