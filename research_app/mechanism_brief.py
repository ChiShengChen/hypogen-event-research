"""Turn competing, sourced attributions into reviewable tests, not causal estimates."""

import re
from collections import defaultdict

from .mechanism_research import CHANNELS, flags, has, route

CONTROLS = {
    "units": "hold mix, selling price and perimeter fixed",
    "price": "hold volume, mix and currency fixed",
    "cost": "hold volume, product mix and exchange rates fixed",
    "scope": "compare the same consolidated entities over both periods",
    "fx": "translate both periods at the same exchange rates",
    "timing": "sum adjacent periods and compare to the same prior-year window",
    "mix": "hold unit prices and costs fixed and reweight to prior shares",
    "demand": "separate new bookings from backlog conversion and price changes",
}
POS = r"higher|favorable|increased|improved|strong(?:er)?|rising|positive|growth in|increase in"
NEG = r"lower|unfavorable|decreased|weaker|weak|falling|negative|decline in|decrease in|reduced"


def direction(s, ch):
    """Direction of the observable, not the effect on profit. Abstain on ambiguous language."""
    if has(r"\b(not|without|neither|no|may|would|could|unchanged)\b", s):
        return None
    cue = CHANNELS[ch][0]
    hits = set()
    for sign, pattern in [("up", POS), ("down", NEG)]:
        if has(
            r"\b(?:"
            + pattern
            + r")\s+(?:(?:impact of|sales|selling|average|foreign|exchange|input|product|customer|sales volume|net|price/)\s*){0,3}(?:"
            + cue
            + r")\b",
            s,
        ):
            hits.add(sign)
    return next(iter(hits)) if len(hits) == 1 else None


def guidance_range(text, q):
    """Narrow candidate check, not a conversion of fiscal guidance to reported GAAP."""
    period = {2: r"second (?:fiscal )?quarter|Q2", 3: r"third (?:fiscal )?quarter|Q3"}[
        q
    ]
    for match in re.finditer(r"\b(?:" + period + r")\b", text, re.IGNORECASE):
        segment = text[match.start() : match.start() + 250]
        m = re.search(
            r"\brevenues?\b[^$]{0,45}\$\s*(\d+(?:\.\d+)?)\s*(?:million\s*)?(?:[-–]|to|and)\s*\$\s*(\d+(?:\.\d+)?)\s*million\b",
            segment,
            re.IGNORECASE,
        )
        if not m:
            continue
        if has(
            r"annual|year.end|full.year|subscriptions?|constant|segment|organic|recurring|non.gaap|prior|local currency|adjusted|first half|year.to.date",
            segment[: m.end()],
        ):
            continue
        lo, hi = map(float, m.groups())
        if 0 < lo <= hi:
            return [lo, hi]
    return None


def brief(bundle, pred, q):
    decision = route(pred)
    result = {
        "route": decision,
        "causal_status": "unresolved",
        "tests": [],
        "review": [],
        "guidance": None,
        "quotes": {},
        "events": [],
    }
    if not bundle:
        result["review"].append("no dated documents")
        return result
    sources = bundle["sources"]
    refs = defaultdict(list)
    signs = defaultdict(set)
    proposals = {}
    if len({d["meta"]["issuer"] for d in sources.values()}) > 1:
        raise ValueError("mixed issuer panel")
    for kind in ("report", "release"):
        doc = sources.get(kind)
        if not doc:
            result["review"].append(f"missing {kind}")
            continue
        marked = any(
            has(
                r"guidance on a non.gaap basis only|constant .{0,35}exchange rates",
                x["quote"],
            )
            for x in doc["guidance"]
        )
        for role in ("attribution", "guidance", "caution"):
            for i, item in enumerate(doc[role]):
                text = item["quote"]
                if text[0].islower() or has(
                    r"\bwebcast\b|replay of|conference call|safe harbor", text
                ):
                    continue
                key = f"{kind}/{role}/{i}"
                result["quotes"][key] = {
                    **item,
                    "flags": flags(item),
                    "document_sha256": doc["meta"]["sha256"],
                    "url": doc["meta"]["url"],
                    "filed": doc["meta"]["filed"],
                }
                if role == "guidance":
                    r = guidance_range(text, q)
                    if r and not marked:
                        proposals[tuple(r)] = key
                if role != "attribution":
                    continue
                for ch in item["channels"]:
                    d = direction(text, ch)
                    if d:
                        signs[ch].add(d)
                    refs[ch].append({"key": key, "direction": d})
    if not refs:
        result["review"].append("no stated driver found")
    # More references do not increase confidence. Use explicit direction, then retrieval order.
    for ch in sorted(refs, key=lambda k: not signs[k]):
        discordant = len(signs[ch]) > 1
        if discordant:
            result["review"].append(
                f"{ch}: reconcile scope, metric and period before choosing a direction"
            )
        d = next(iter(signs[ch])) if len(signs[ch]) == 1 else None
        other = next((k for k in refs if k != ch), None)
        result["tests"].append(
            {
                "channel": ch,
                "competing": other,
                "direction": d,
                "scope_check": discordant,
                "refs": refs[ch],
                "observable": CHANNELS[ch][1],
                "control": CONTROLS[ch],
                "falsifier": {
                    "up": "comparable change <= 0",
                    "down": "comparable change >= 0",
                    None: "establish signed exposure first",
                }[d],
            }
        )
    if bundle.get("event") and ("price" in refs or "cost" in refs):
        result["events"].append(
            dict(
                bundle["event"],
                use="context only, verify exposure, repricing lag and pass-through",
            )
        )
    if len(proposals) > 1:
        result["review"].append("conflicting quarterly ranges")
    elif proposals:
        (lo, hi), src = next(iter(proposals.items()))
        g = {
            "source": src,
            "range_usd_millions": [lo, hi],
            "status": "management expectation, confirm period and perimeter",
        }
        if pred:
            g["inside"] = [
                n
                for n, c in sorted(pred["menu"]["candidates"].items())
                if lo <= c["forecast"]["R"] <= hi
            ]
            if decision["shadow"] not in g["inside"]:
                result["review"].append(
                    "forecast outside management range, check comparability"
                )
        result["guidance"] = g
    if pred:
        card = pred["menu"]["candidates"][decision["shadow"]]
        result["numeric_check"] = {
            "shadow_only": decision["pick"] is None,
            "bridge": card["bridge"],
            "discriminator": card["test"],
        }
    return result


def contextualize(report, events):
    """An industry observation is never an extra vote on issuer causality."""
    body = " ".join(
        i["quote"] for i in report["quotes"].values() if i["role"] != "guidance"
    )
    for name, item in events.items():
        if has(r"\b" + name + r"s?\b", body):
            report["events"].append(
                dict(item, use="context only, check matching basket, date and exposure")
            )
    return report


def needs_context(quote):
    """A fragment with an unstated subject needs the source paragraph before use."""
    return bool(
        re.match(
            r"(?:[a-z]|(?:This|The) (?:increase|decrease) (?:is|was|of )|This is|•a \$)",
            quote,
        )
    )


def expand_context(report, get):
    from .mechanism_research import blocks, fingerprint

    cache = {}
    for row in report["quotes"].values():
        if row["role"] != "attribution" or not needs_context(row["quote"]):
            continue
        url = row["url"]
        if url not in cache:
            raw = get(url)
            if not raw or fingerprint(raw) != row["document_sha256"]:
                raise ValueError("unverifiable document")
            cache[url] = blocks(raw)
        text = cache[url]
        i = row["block"]
        if i < 0 or i >= len(text) or row["quote"] not in text[i]:
            raise ValueError("source excerpt not found")
        row["context"] = {
            "first_block": max(0, i - 2),
            "blocks": text[max(0, i - 2) : i + 1],
            "status": "review antecedent before use",
        }
    return report
