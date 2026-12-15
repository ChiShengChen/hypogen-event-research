"""Rebuild the original pre-feedback ranking, without shipping its old priority rule in the app."""

import re
from unittest.mock import patch
from research_app import economic_selection as es
from . import panels


def original_lever(q, kind=None):
    text = q["question"] + " " + (q["source"] if kind else q["metric"])
    # Use the declared type only for specific paths that mention the corresponding observable.
    preferred = {
        "transfer": "訂單歸屬",
        "substitute": "需求替代",
        "cannibalization": "需求替代",
        "technology": "需求替代",
        "inventory": "庫存緩衝",
        "bottleneck": "可交付量",
        "bargaining": "實收價格",
    }.get(kind)
    found = [name for name, regex in es.LEVERS.items() if re.search(regex, text, re.I)]
    return preferred if preferred in found else next(iter(found), "其他")


def run():
    with patch.object(es, "_lever", original_lever):
        return panels.run()
