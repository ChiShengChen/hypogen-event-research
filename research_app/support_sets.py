"""Compare two explanations under explicitly supplied finite outcome sets.

A and B describe the first observation. Y and N describe a second check.
Exclusion is conditional on the proposed supports being exhaustive and correct.
"""

_FIRST = ("A", "B")
_SECOND = ("Y", "N")
_JOINT = tuple(a + b for a in _FIRST for b in _SECOND)


def _validated(primary, rival, controlled):
    if not isinstance(controlled, bool):
        raise ValueError("是否使用第二項查核須為布林值")
    alphabet = _JOINT if controlled else _FIRST
    for codes in (primary, rival):
        if not isinstance(codes, list) or not 1 <= len(codes) <= len(alphabet):
            raise ValueError("每個解釋須列出非空且不重複的可能結果")
        if any(not isinstance(code, str) or code not in alphabet for code in codes):
            raise ValueError("結果代碼須使用 " + "、".join(alphabet))
        if len(codes) != len(set(codes)):
            raise ValueError("同一解釋的結果代碼不可重複")
    return alphabet


def _decision(primary_possible, rival_possible):
    if primary_possible:
        return "both" if rival_possible else "mechanism"
    return "rival" if rival_possible else "neither"


def resolve(primary, rival, *, controlled=False, first=None, second=None) -> str:
    """Return the surviving explanations after matching all observed coordinates.

    None leaves a coordinate unconstrained. An observation outside the alphabet
    or inconsistent with both explanations yields 'neither' and calls for review.
    """
    _validated(primary, rival, controlled)
    if first is not None and first not in _FIRST:
        return "neither"
    if second is not None and (not controlled or second not in _SECOND):
        return "neither"

    def possible(codes):
        return any(
            (first is None or code[0] == first) and (second is None or code[1] == second)
            for code in codes
        )

    return _decision(possible(primary), possible(rival))


def analyze(primary, rival, *, controlled=False) -> dict:
    """Choose the simplest check separating every pair of posited outcomes.

    Prefer the first observation if either coordinate alone suffices. Retain
    every cell, including unsupported ones, in fixed display order.
    """
    alphabet = _validated(primary, rival, controlled)
    overlap = [code for code in alphabet if code in primary and code in rival]

    def shared(index, labels):
        common = {code[index] for code in primary} & {code[index] for code in rival}
        return [label for label in labels if label in common]

    first = shared(0, _FIRST)
    second = shared(1, _SECOND) if controlled else []
    if not first:
        route = "single"
    elif controlled and not second:
        route = "control"
    elif not overlap:
        route = "paired"
    else:
        route = "unresolved"
    return {
        "route": route,
        "overlap": overlap,
        "primary_overlap": first,
        "control_overlap": second,
        "cells": [
            {"code": code, "decision": _decision(code in primary, code in rival)} for code in alphabet
        ],
    }
