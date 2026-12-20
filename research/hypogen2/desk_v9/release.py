"""Build the offline private HTML from the scored, paired panel."""

import json
import sys
from pathlib import Path


def build(folder, output):
    template = (
        Path(__file__).with_name("report.template.html").read_text(encoding="utf8")
    )
    data = json.loads((folder / "scores.json").read_bytes())
    serial = json.dumps(
        data, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).replace("<", r"\u003c")
    output.write_text(template.replace("__ROWS__", serial), encoding="utf8")


if __name__ == "__main__":
    build(*(Path(p) for p in sys.argv[1:]))
