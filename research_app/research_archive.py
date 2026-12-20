"""A question-driven, bounded filing reader. The planner sees no unretrieved text."""

import math
import re
from collections import Counter
from datetime import date
from hashlib import sha256

from .mechanism_research import (
    CAUSE,
    CAUTION,
    FUTURE,
    blocks,
    channels,
    fingerprint,
    has,
)

FINANCIAL = r"\b(revenues?|sales|growth|gross (?:profit|margin)|operating (?:expenses?|margin|profit|income|loss)|prices?|pricing|volume|costs?|backlog|orders?|margins?|inventor(?:y|ies)|receivables?|subscriptions?|shipments?|customers?|expenses?)\b"
STOP = {
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "can",
    "did",
    "do",
    "does",
    "for",
    "from",
    "has",
    "have",
    "how",
    "if",
    "in",
    "increase",
    "increased",
    "into",
    "is",
    "it",
    "more",
    "of",
    "on",
    "or",
    "our",
    "other",
    "quarter",
    "than",
    "that",
    "the",
    "their",
    "these",
    "this",
    "to",
    "vs",
    "was",
    "we",
    "were",
    "what",
    "when",
    "whether",
    "which",
    "why",
    "with",
    "year",
    "yoy",
}


def tokens(s):
    return {w.rstrip("s") for w in re.findall(r"[a-z]{3,}", s.lower()) if w not in STOP}


def same(a, b):
    return bool(a and b and len(a & b) / len(a | b) >= 0.82)


def passages(docs, issuer, cutoff):
    """Keep complete sentences and exact normalized offsets in a visible block."""
    seen = []
    out = []
    for doc in docs:
        if (
            doc["issuer"] != issuer
            or date.fromisoformat(doc["filed"]) > date.fromisoformat(cutoff)
            or fingerprint(doc["raw"]) != doc["sha256"]
        ):
            raise ValueError("mixed, late or changed source")
        for i, line in enumerate(blocks(doc["raw"])):
            if not 65 <= len(line) <= 6000:
                continue
            for m in re.finditer(r".+?(?:[.!?](?=\s+[A-Z“•])|$)", line):
                s = m.group().strip()
                if not 65 <= len(s) <= 460 or not has(FINANCIAL, s) or s[0].islower():
                    continue
                if has(
                    r"non.gaap reconciliation|income taxes|derivative instrument|stock repurchase|disclaim|goodwill impairment test|market risk|forward.looking|table of contents|cash flows? (?:from|provided)|per share|may not|litigation|as defined|consolidated balance sheets?|unaudited|audit committee|\b202[0-3]\b",
                    s,
                ):
                    continue
                if not (
                    has(CAUSE, s)
                    or has(
                        r"increas|decreas|chang|improv|expand|impact|grew|declin|growth|higher|lower|fell|offset",
                        s,
                    )
                ):
                    continue
                if (
                    has(FUTURE, s)
                    or has(CAUTION, s)
                    or s.lower().endswith(
                        ("due to", "because of", "offset by", "of the following:")
                    )
                ):
                    continue
                words = tokens(s)
                if len(words) < 7 or any(same(words, z) for z in seen):
                    continue
                seen.append(words)
                start = line.index(s, m.start())
                entry = {
                    k: doc[k]
                    for k in ("issuer", "filed", "kind", "url", "accession", "sha256")
                }
                entry.update(
                    block=i,
                    start=start,
                    quote=s,
                    id=sha256(s.encode()).hexdigest(),
                    role="attribution" if has(CAUSE, s) else "observation",
                )
                out.append(entry)
    return out


class Reader:
    def __init__(self, entries):
        self.entries = list(entries)
        self.words = [tokens(x["quote"]) for x in self.entries]
        self.frequency = Counter(t for words in self.words for t in words)
        self.seen = set()

    def ask(self, question):
        """Use only the question and the dated index, never the outcome or method identity."""
        if not isinstance(question, str) or not question.strip() or len(question) > 600:
            raise ValueError("invalid query")
        terms = tokens(question)
        drivers = set(channels(question))

        def score(i):
            r = self.entries[i]
            overlap = sum(
                1 + math.log((1 + len(self.entries)) / (1 + self.frequency[t]))
                for t in terms & self.words[i]
            )
            shared = len(drivers & set(channels(r["quote"])))
            return (
                overlap / math.sqrt(1 + len(self.words[i]) / 25)
                + 2 * shared
                + 1.4 * (r["role"] == "attribution")
                + 0.5
                * has(
                    r"net sales|revenue|gross margin|operating (income|margin)",
                    r["quote"],
                )
                + 0.3 * has(r"\d", r["quote"])
            )

        live = [i for i, r in enumerate(self.entries) if r["id"] not in self.seen]
        if not live:
            return None
        i = max(live, key=score)
        r = self.entries[i]
        self.seen.add(r["id"])
        return dict(
            r,
            matched=bool(terms & self.words[i] or drivers & set(channels(r["quote"]))),
        )
