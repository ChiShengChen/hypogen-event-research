"""Offline audit and a deterministic support bundle. No raw market data input."""

import hashlib
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from research.hypogen2.analyst_v3 import release as v3
from research_app.desk.intake import template

from .replay import ROOT, read

NAME = "Hypogen-Desk-V4"


def report():
    data = {
        "results": read("results.json"),
        "refs": read("sources.json"),
        "names": read("../analyst_v3/sources.json"),
        "proof": read("issuer_check.json"),
    }
    packed = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    return (
        (ROOT / "report.template.html")
        .read_text(encoding="utf-8")
        .replace("__DATA__", packed)
    )


def build(folder):
    folder = Path(folder)
    folder.mkdir(exist_ok=True, parents=True)
    html = report().encode()
    (folder / (NAME + ".html")).write_bytes(html)
    entries = v3.files()
    del entries["SHA256SUMS"]
    entries[NAME + ".html"] = html
    entries["examples/intake.csv"] = template().encode("utf-8-sig")
    for name in (
        "README.md",
        "PROTOCOL.md",
        "results.json",
        "sources.json",
        "issuer_check.json",
        "snapshot_ids.json",
    ):
        entries["evaluation/v4/" + name] = (ROOT / name).read_bytes()
    entries["SHA256SUMS"] = "".join(
        hashlib.sha256(b).hexdigest() + "  " + k + "\n"
        for k, b in sorted(entries.items())
    ).encode()
    with ZipFile(folder / (NAME + ".zip"), "x", compression=ZIP_DEFLATED) as z:
        for name, body in sorted(entries.items()):
            item = ZipInfo(NAME + "/" + name, (2026, 12, 20, 0, 0, 0))
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            z.writestr(item, body, compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    build(sys.argv[1])
