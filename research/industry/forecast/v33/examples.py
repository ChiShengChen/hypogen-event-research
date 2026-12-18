"""Masked workbench examples chosen for taking, declining or losing the second opportunity."""

import json

from ..v27.lock import old
from .data import HERE, inputs

EXAMPLES = ("ACCH@2026-03-31", "ACCH@2026-06-30", "PLCEQ@2023-07-29")


def examples():
    books = inputs("block1")
    rows = {key: books[key]["snapshot"] for key in EXAMPLES}
    # Add the largest order-only difference as an explicitly post-hoc illustration.
    key = "TSEOQ@2023-06-30"
    rows[key] = inputs("block2")[key]["snapshot"]
    return rows


if __name__ == "__main__":
    for key, book in examples().items():
        dst = HERE / (key.replace("@", "-") + ".json")
        if dst.exists() and old.read(dst) != book:
            raise ValueError("Example changed")
        dst.write_text(json.dumps(book, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
