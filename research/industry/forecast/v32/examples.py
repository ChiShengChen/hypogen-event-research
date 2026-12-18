"""Two contrasting examples for the workbench, with only the event-time inputs."""

import json

from ..v27.lock import old
from .data import HERE, inputs

EXAMPLES = {"block1": "VNCE@2025-08-02", "block2": "MED@2023-06-30"}


def examples():
    return {key.split("@")[0]: inputs(panel)[key]["snapshot"] for panel, key in EXAMPLES.items()}


if __name__ == "__main__":
    for ticker, book in examples().items():
        path = HERE / (ticker + ".json")
        if path.exists() and old.read(path) != book:
            raise ValueError("Snapshot changed")
        path.write_text(json.dumps(book, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
