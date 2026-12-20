"""Research entry point. The second question depends on the first reading only."""

from .cross_source import _valid, compare_context, outside, scope_review
from .mechanism_tests import recommend, rivals
from .research_archive import Reader

OPENING = "Why did net sales or gross margin change compared to the prior year? volume pricing demand higher lower"
FIXED = "What explains the change in operating expenses and operating income?"


def begin(c):
    old, new = (c["history"][q]["level"] for q in ("2025Q1", "2026Q1"))
    pair = rivals(old, new)
    reader = Reader(c["passages"])
    first = reader.ask(OPENING)
    if not first:
        raise ValueError("missing first passage")
    ranking = recommend(pair, first["quote"])
    choice = ranking[0]["name"] if ranking else None
    probe = next((x["query"] for x in pair["models"] if x["id"] == choice), FIXED)
    return {"pair": pair, "ranking": ranking, "first": first, "probe": probe}


def research(c, pool, *, cutoff, mode="active", question=None):
    if mode not in ("active", "fixed", "writer"):
        raise ValueError("unknown mode")
    head = begin(c)
    query = {"active": head["probe"], "fixed": FIXED, "writer": question}[mode]
    reader = Reader(c["passages"])
    reader.seen.add(head["first"]["id"])
    second = reader.ask(query)
    if not second:
        raise ValueError("need two distinct passages")
    local = [head["first"], second]
    for a in local:
        _valid(c, a, cutoff)
    external = outside(c, pool, local, query, cutoff)
    return dict(
        **head,
        question=query,
        second=second,
        external=external,
        context=compare_context(local, external),
        review=scope_review(local, external),
        readings=2 + int(external is not None),
        identified=False,
    )
