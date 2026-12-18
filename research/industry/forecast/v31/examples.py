"""Export two pre-outcome development examples that exercise stopping and substitution."""

import json

from ..v27.lock import old
from .data import HERE, inputs

EXAMPLES = ("WHR@2023-06-30", "CRI@2023-04-01")


def examples():
    rows = inputs("dev1")
    return {k.split("@")[0]: rows[k]["snapshot"] for k in EXAMPLES}


if __name__ == "__main__":
    for name, row in examples().items():
        path = HERE / (name + ".json")
        if path.exists() and old.read(path) != row:
            raise ValueError("Example changed")
        path.write_text(json.dumps(row, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
