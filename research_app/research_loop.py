"""Evidence-aware hypothesis revision with a bounded autonomous research loop."""

import re
from collections import defaultdict
from copy import deepcopy
from dataclasses import dataclass
from datetime import date
from math import exp, isfinite, log, log1p

from .causal_research import CausalGraph, Shock, bridge, scenarios
from .mechanism_brief import CONTROLS, needs_context
from .mechanism_research import CAUSE, CAUTION, CHANNELS, FUTURE, fingerprint, has
from .research_archive import Reader, tokens

LEXICON = {k: v[0] for k, v in CHANNELS.items()}
LEXICON.update(
    {
        "units": r"volumes?|units?|shipments?|traffic|quantit(?:y|ies)|throughput",
        "cost": r"costs?|inputs?|freight|labor|tariffs?|fuel|materials?|wages?",
        "expense": r"expenses?|SG&A|R&D|overhead|advertising|spend(?:ing)?|marketing",
        "price": r"pric(?:e|es|ing)|rates?|ASP|discounts?|surcharges?",
        "demand": r"demand|orders?|bookings|backlog|customers?|subscribers?",
    }
)
UP = r"higher|stronger|rising|increas(?:e|ed|ing)|grew|growth|favorable|improved|expansion|more"
DOWN = r"lower|weaker|falling|decreas(?:e|ed|ing)|fell|declin(?:e|ed|ing)|unfavorable|less favorable|reduced|contraction|down"
ALIAS = {
    "expense": "operating expense excluding acquired entities and exceptional items"
}
TARGET = {"cost": "gross margin", "expense": "operating burden", "mix": "gross margin"}
INVERT = {"up": "down", "down": "up"}
SOURCE_WEIGHT = 3.0


def signals(text):
    """Lexical direction of an observable. Suppress distant, negated and mixed claims."""
    result = {}
    for channel, cue in LEXICON.items():
        hits = set()
        for m in re.finditer(r"\b(?:" + cue + r")\b", text, re.IGNORECASE):
            before = text[: m.start()].lower()
            after = text[m.end() :].lower()
            if channel == "price" and (
                "exchange " in before[-10:] or "tax " in before[-5:]
            ):
                continue
            if channel == "cost" and re.search(r"(?:selling|operating) $", before):
                continue
            result[channel] = None
            if has(r"\b(?:not|without|no|unchanged|never)\b", before[-36:]):
                continue
            pre = re.search(
                r"\b("
                + DOWN
                + "|"
                + UP
                + r")\s+(?:(?:average|net|sales|selling|unit|product|in|customer|foreign|currency|input|operating|manufacturing|labor|raw|material|impact of)\s+){0,3}$",
                before,
            )
            post = re.match(
                r"\s+(?:(?:was|were|have|has|are|had|is)\s+)?("
                + DOWN
                + "|"
                + UP
                + r")\b",
                after,
            )
            for match in (pre, post):
                if match:
                    hits.add("up" if re.fullmatch(UP, match[1]) else "down")
        if len(hits) == 1:
            result[channel] = next(iter(hits))
    return result


def boundary(r):
    text = r["quote"]
    if not r.get("matched", True):
        return "weak match"
    if has(FUTURE, text) or has(CAUTION, text):
        return "conditional"
    if needs_context(text):
        return "missing antecedent"
    if has(
        r"\b(segment|division|region|six months|nine months|full.year|constant currency|non.gaap|excluding|organic|adjusted)\b",
        text,
    ):
        return "restricted scope"
    return None


@dataclass(frozen=True)
class Finding:
    key: str
    group: str
    source: str
    sign: str
    likelihood: float = SOURCE_WEIGHT

    def __post_init__(self):
        if (
            not all(
                isinstance(s, str) and s.strip()
                for s in (self.key, self.group, self.source)
            )
            or self.sign not in INVERT
            or not isfinite(self.likelihood)
            or self.likelihood <= 1
        ):
            raise ValueError("invalid directional evidence")


def update(prior, sign, findings):
    """Conditional odds sensitivity. One contribution per dependent source group."""
    if not 0 < prior < 1 or sign not in INVERT:
        raise ValueError("invalid belief")
    seen = {}
    groups = defaultdict(dict)
    keys = set()
    for f in findings:
        keys.add(f.key)
        if f.source in seen:
            if f != seen[f.source]:
                raise ValueError("source reused inconsistently")
            continue
        seen[f.source] = f
        group = groups[f.group]
        group[f.sign] = max(group.get(f.sign, 1), f.likelihood)
    if len(keys) > 1:
        raise ValueError("incompatible hypotheses")
    evidence = sum(
        (1 if sign in g else -1) * log(next(iter(g.values())))
        for g in groups.values()
        if len(g) == 1
    )
    odds = log(prior) - log1p(-prior) + evidence
    conflict = len({s for g in groups.values() for s in g}) > 1
    status = (
        "conflict"
        if conflict
        else "open"
        if not groups
        else "challenged"
        if evidence < 0
        else "supported"
    )
    return {
        "score": 1 / (1 + exp(max(-700, min(700, -odds)))),
        "groups": len(groups),
        "status": status,
        "review": conflict,
    }


def observations(records):
    out = defaultdict(list)
    for r in records:
        if not r:
            continue
        if fingerprint(r["quote"].encode()) != r["id"]:
            raise ValueError("quote changed")
        if boundary(r):
            continue
        for key, sign in signals(r["quote"]).items():
            if sign:
                out[key].append(
                    Finding(key, r["issuer"] + "/" + r["period"], r["id"], sign)
                )
    return out


def dated(r, case):
    if not r:
        return None
    end = case["history"]["2026Q1"]["end"]
    if (
        r["issuer"] != case["cik"]
        or not date.fromisoformat(end)
        <= date.fromisoformat(r["filed"])
        <= date(2026, 5, 31)
        or r.get("period", end) != end
    ):
        raise ValueError("out of scope")
    if fingerprint(r["quote"].encode()) != r["id"]:
        raise ValueError("invalid receipt")
    return dict(r, period=end)


def writer_note(case, answers, records):
    """Only use released information and the respondent's own proposals."""
    docs = [dated(r, case) for r in records]
    seen = observations(docs)
    notes = []
    for i, r in enumerate(docs, 1):
        if not r:
            continue
        limit = boundary(r)
        if limit:
            notes.append(f"E{i} {limit}: verify comparability before updating.")
        if r["role"] == "attribution":
            notes.append(f"E{i} issuer attribution, not independent identification.")
        if has(r"\boffset|headwind|partially|despite", r["quote"]):
            notes.append(f"E{i} contains offsetting effects.")
    if len(docs) > 1:
        notes.append("Treat both as one issuer-period.")
    if answers[0]:
        for label, claim in zip(("primary", "rival"), answers[0][:2], strict=True):
            for k, d in signals(claim).items():
                if d and k in seen:
                    status = update(0.5, d, seen[k])["status"]
                    notes.append(f"{label} {k} {d}: {status} at phrase level only.")
    return (
        " ".join(notes[:6])
        or "No unambiguous directional match yet. Seek a discriminating measurement."
    )


@dataclass(frozen=True)
class Idea:
    driver: str
    sign: str
    via: str
    question: str
    test: str
    origin: str = "proposal"

    def __post_init__(self):
        if self.sign not in INVERT or self.via not in {
            "sales",
            "gross margin",
            "operating burden",
        }:
            raise ValueError("invalid causal path")
        if any(
            not isinstance(s, str) or not s.strip() or len(s) > 600
            for s in (self.driver, self.question, self.test)
        ):
            raise ValueError("incomplete proposal")

    @property
    def key(self):
        return self.driver + "|" + self.sign + "|" + self.via


def make_idea(driver, sign, origin):
    via = TARGET.get(driver, "sales")
    observable = ALIAS.get(driver) or CHANNELS[driver][1]
    question = f"Which {driver} changes explain {via}? {observable} increased decreased year over year"
    control = CONTROLS.get(driver, "separate recurring charges from temporary effects")
    test = f"{control}. Reject {driver} {sign} if {observable} changes " + (
        "<= 0" if sign == "up" else ">= 0"
    )
    return Idea(driver, sign, via, question, test, origin)


def seeds(b):
    signs = {
        "sales": "up" if b["growth_pct"] >= 0 else "down",
        "gross margin": "up" if b["gross_margin_pp"] >= 0 else "down",
        "operating burden": "down" if b["terms"]["burden"] >= 0 else "up",
    }
    ordered = sorted(
        {
            "sales": ["units", "price"],
            "gross margin": ["cost", "mix"],
            "operating burden": ["expense"],
        }.items(),
        key=lambda item: -magnitude(b, item[0]),
    )
    return [
        make_idea(k, INVERT[signs[via]] if k == "cost" else signs[via], "accounts")
        for via, ks in ordered
        for k in ks
    ]


def magnitude(b, via):
    names = {"sales": "scale", "operating burden": "burden", "gross margin": "margin"}
    return abs(b["terms"][names[via]])


def split_cause(text):
    """Separate the cause from its consequence, including forward connectors."""
    m = re.search(CAUSE, text, re.IGNORECASE)
    if not m or has(r"\b(not|never|neither|without)\b", text[: m.start()][-24:]):
        return None
    a, b = text[: m.start()].strip(), text[m.end() :].strip()
    if has(r"result(?:ed|ing) in|led to|contributed to", m.group()):
        a, b = b, a
    return (a, b) if a and b else None


def clause(record):
    """Return a free text lead without labeling it a verified or signed driver."""
    s = record["quote"]
    parts = split_cause(s)
    if not parts:
        return None
    tail = re.split(
        r"[,;.] | (?:partially )?offset by ", parts[1], maxsplit=1, flags=re.IGNORECASE
    )[0].rstrip(".,; ")
    if not 2 <= len(tokens(tail)) <= 22:
        return None
    return {
        "phrase": tail,
        "source": record["id"],
        "question": f"Is {tail[:175]} recurring? comparable period amount adjustment reversal",
        "status": "unverified lead",
    }


def candidate_plan(ideas, beliefs, b, asked, leads, cost):
    """Rank checks by illustrative decision value, scaled by accounting exposure."""
    from .mechanism_research import value_of_evidence

    top = max([magnitude(b, x.via) for x in ideas] + [1e-12])
    options = []
    for idea in ideas:
        if idea.question in asked:
            continue
        p = beliefs[idea.key]["score"]
        value = value_of_evidence(
            [p, 1 - p],
            [1, -1],
            {"check": {"cost": 0, "prob": [0.75, 0.25]}},
            abstain=0.4,
        )
        gain = value["options"]["check"]["net_gain"]
        weight = 0.25 + 0.75 * magnitude(b, idea.via) / top
        options.append(
            {
                "idea": idea.key,
                "question": idea.question,
                "value": gain * weight - cost,
                "reason": "challenge assumed direction",
            }
        )
    for lead in leads:
        if lead["question"] not in asked:
            options.append(
                {
                    "idea": None,
                    "question": lead["question"],
                    "value": 0.11 - cost,
                    "reason": "test newly disclosed cause",
                }
            )
    return sorted(options, key=lambda item: -item["value"])


NONOPERATING = r"\b(?:other (?:income|expense)|interest (?:expense|income|rate)|financing|cash (?:provided|requirement|used|flow|equivalents)|net loss|working capital|income tax|tax rate|receivables?|payables?|fair value|performance obligations?|contract liabilities|expense recognition|issuance|debt|share price|stock options?|equity awards?|conversion rate|discount rate|withholding|net cash|historically|risk factors?|prior to adoption|effective rate)\b"
OPERATING = r"\b(?:revenues?|sales|gross (?:profit|margin)|operating (?:income|expenses?|loss)|profitability|cost of (?:revenues?|sales)|administrative|selling|marketing|research and development|SG&A)\b"


def scope_limit(r):
    s = r["quote"]
    if has(NONOPERATING, s):
        return "different accounting measure"
    if not has(OPERATING, s):
        return "unclear operating measure"
    if (
        has(
            r"(?:three months ended|quarter ended|first quarter of) [a-z ]*\d*,? ?2025",
            s,
        )
        and "2026" not in s
    ):
        return "earlier reporting period"
    if has(
        r"^(this|these|such) |(?:amounts?|costs?) (?:are|is) (?:recognized|recorded|classified)|revenue recognition",
        s,
    ):
        return "missing context"
    return boundary(r)


def operating_reader(passages):
    """A secondary filter for the standalone loop, never used to re-grade writers."""
    return Reader(
        r
        for r in passages
        if has(OPERATING, r["quote"]) and not has(NONOPERATING, r["quote"])
    )


def new_terms(r):
    """Mine a specific changed noun phrase. Do not infer its direction from the outcome."""
    text = r["quote"]
    parts = split_cause(text)
    if not parts or scope_limit(r):
        return
    head, reason = parts
    for m in re.finditer(
        r"(?=\b(higher|lower|increased|reduced|increases? in|decreases? in)\s+([a-z][a-z -]{2,55}))",
        reason,
        re.IGNORECASE,
    ):
        idea = _term(r, head, m)
        if idea:
            yield idea


def _term(r, head, m):
    term = re.split(
        r"\s+(?:and|as|of|from|for|on|to|by|due|that|primarily|in|during|related|partially|compared|which|offset|with|mainly|at|resulting|reflecting|because|than)\s+",
        " ".join(m[2].lower().split()) + " ",
    )[0].strip(" -")
    if term in {
        "gross profit",
        "operating income",
        "net income",
        "sales revenue",
        "total revenue",
    }:
        return None
    if (
        not 2 <= len(term.split()) <= 5
        or term.startswith(("our ", "its ", "their ", "these ", "such ", "the "))
        or not tokens(term)
        or term.endswith((" the", " a", " an", " or"))
    ):
        return None
    if has(r"expenses?|administrative|SG&A", head):
        via = "operating burden"
    elif has(r"margin|gross profit|costs?", head):
        via = "gross margin"
    elif has("sales|revenue", head):
        via = "sales"
    else:
        return None
    sign = "up" if m[1].lower().startswith(("higher", "increas")) else "down"
    return Idea(
        term,
        sign,
        via,
        f"Comparable {term} change and impact on {via} versus prior year",
        f"Match product, perimeter and quarter. Reject if the change in {term} is "
        + ("nonpositive" if sign == "up" else "nonnegative"),
        r["id"],
    )


def assessment(ideas, records):
    usable = [r for r in records if not scope_limit(r)]
    seen = observations(usable)
    for k in {a.driver for a in ideas if a.driver not in LEXICON}:
        for r in usable:
            pattern = (
                r"\b(higher|increased|increases? in|lower|reduced|decreases? in)\s+"
                + re.escape(k)
                + r"\b"
            )
            signs = {
                "up" if word.lower().startswith(("higher", "increas")) else "down"
                for word in re.findall(pattern, r["quote"], re.IGNORECASE)
            }
            if len(signs) == 1 and not has(
                r"\b(?:not|neither|no|without)\b", r["quote"]
            ):
                seen[k].append(
                    Finding(k, r["issuer"] + "/" + r["period"], r["id"], signs.pop())
                )

    return {a.key: update(0.5, a.sign, seen[a.driver]) for a in ideas}


def sensitivities(old, new, live):
    """One lead per mediator for a standardized joint stress, with frozen residuals."""
    signed = {}
    paths = set()
    for idea in live:
        if idea.via in paths:
            continue
        paths.add(idea.via)
        delta = 0.01 if idea.sign == "up" else -0.01
        if idea.via == "sales":
            shock = Shock(sales_ratio=1 + delta)
        elif idea.via == "gross margin":
            change = (
                -delta
                if idea.driver == "cost" or has(r"\bcosts?\b", idea.driver)
                else delta
            )
            if change < 0 and new["C"] / new["R"] < abs(change):
                continue
            shock = Shock(margin_delta=change)
        else:
            shock = Shock(expense_delta=delta * old["R"])
        signed[idea.key] = shock
    return {
        "assumed_units": "1% sales, 1pp margin or 1% of prior sales in expenses, not estimated magnitudes",
        "model": CausalGraph(old, new, signed).export(),
    }


def transitions(before, after):
    changes = {}
    for key, old in before.items():
        new = after[key]
        if old == new:
            continue
        if (new["status"] == "supported" and new["score"] <= 0.5) or (
            new["status"] == "challenged" and new["score"] >= 0.5
        ):
            raise ValueError("inconsistent evidence direction")
        action = {
            "challenged": "withdraw",
            "supported": "retain for testing",
            "conflict": "hold for scope review",
            "open": "unresolved",
        }[new["status"]]
        changes[key] = {"before": old, "after": new, "action": action}
    return changes


def investigate(case, *, budget=3, cost=0.02, propose=None, ask=None, adaptive=True):
    """Generate, query, challenge and revise. Callbacks never receive hidden passages.

    propose receives only the accounting bridge and already observed text. A caller
    can supply any new driver, route, question and falsifier. ask returns one
    document with the same provenance fields as Reader.ask, or None.
    """
    if type(budget) is not int or budget < 0 or not isfinite(cost) or cost < 0:
        raise ValueError("invalid research budget")
    old, new = [case["history"][k]["level"] for k in ("2025Q1", "2026Q1")]
    if any(
        date.fromisoformat(case["history"][k]["filed"]) > date(2026, 5, 31)
        for k in ("2025Q1", "2026Q1")
    ):
        raise ValueError("late history")
    b = bridge(old, new)
    if ask is None:
        ask = operating_reader(dated(r, case) for r in case["passages"]).ask
    ledger = {}
    leads = []
    steps = []
    observed = []
    asked = set()

    def add(idea):
        if not isinstance(idea, Idea):
            raise TypeError("invalid hypothesis")
        ledger.setdefault(idea.key, idea)

    for a in seeds(b):
        add(a)

    def brainstorm():
        if propose:
            for idea in propose(deepcopy(b), [o["quote"] for o in observed]):
                add(idea)

    brainstorm()
    beliefs = assessment(ledger.values(), observed)
    frozen = candidate_plan(ledger.values(), beliefs, b, asked, leads, cost)
    stop = "budget"
    for _ in range(budget):
        options = (
            candidate_plan(ledger.values(), beliefs, b, asked, leads, cost)
            if adaptive
            else [x for x in frozen if x["question"] not in asked]
        )
        if not options or options[0]["value"] <= 0:
            stop = "no positive modeled value"
            break
        choice = options[0]
        question = choice["question"]
        asked.add(question)
        found = dated(ask(question), case)
        if not found:
            steps.append({"choice": choice, "evidence": None, "changes": {}, "new": []})
            stop = "source exhausted"
            break
        if any(x["id"] == found["id"] for x in observed):
            steps.append({"choice": choice, "evidence": None, "changes": {}, "new": []})
            stop = "duplicate response"
            break
        observed.append(found)
        prior = set(ledger)
        if adaptive:
            lead = clause(found) if not scope_limit(found) else None
            if lead and not any(l["phrase"] == lead["phrase"] for l in leads):
                leads.append(lead)
            if not scope_limit(found):
                for proposal in new_terms(found):
                    add(proposal)
                for k, d in signals(found["quote"]).items():
                    if d:
                        add(make_idea(k, d, found["id"]))
            brainstorm()
        new_beliefs = assessment(ledger.values(), observed)
        changes = transitions(beliefs, new_beliefs)
        steps.append(
            {
                "choice": choice,
                "evidence": found,
                "limit": scope_limit(found),
                "changes": changes,
                "new": sorted(set(ledger) - prior),
            }
        )
        beliefs = new_beliefs
    live = [a for a in ledger.values() if beliefs[a.key]["status"] == "supported"]
    live.sort(key=lambda a: -magnitude(b, a.via))
    best = live[0] if live else None
    counter = scenarios(old, new, "unallocated sales")
    counter["sensitivity"] = sensitivities(old, new, live)
    return {
        "issuer": case["cik"],
        "graph": counter,
        "steps": steps,
        "leads": leads,
        "hypotheses": {k: {**vars(a), **beliefs[k]} for k, a in ledger.items()},
        "lead": best.key if best else None,
        "stop": stop,
        "cost": cost * len(steps),
        "causal_status": "unidentified",
        "disposition": "investigate" if best else "defer",
    }
