"""Frozen V7 retrieval proxy. No model calls or training dependencies at runtime."""
from math import log2


def features(rows, panel, row):
    text = row["quote"].casefold()
    chars = set(text)
    overlap = max((len(chars & set(r["quote"].casefold())) / max(1, len(chars))
                   for r in panel), default=0.0)
    mean_length = sum(len(r["quote"]) for r in panel) / max(1, len(panel))
    return (1.0, rows.index(row) / max(1, len(rows) - 1), len(panel) / len(rows),
            log2((1 + len(text)) / (1 + mean_length)), overlap)


def predict(rows, panel, row):
    from .retrieval_weights import WEIGHTS

    return sum(x * w for x, w in zip(features(rows, panel, row), WEIGHTS, strict=True))
