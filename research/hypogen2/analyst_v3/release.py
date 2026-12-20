"""Assemble the minimal, reproducible desk distribution. No credentials or raw filings."""

import hashlib
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from research_app.desk.examples import actual_example, example, reaction_example
from research_app.desk.schemas import contracts

from .report import build
from .stability import ROOT

REPO = ROOT.parents[2]
DESK = REPO / "research_app" / "desk"
BUNDLE = "Hypogen-Desk-V3"


def files():
    entries = {}

    def add(p, alias=None):
        entries[alias or p.relative_to(REPO).as_posix()] = p.read_bytes()

    for name in (
        "__init__",
        "analyst_core",
        "analyst_evidence",
        "analyst_followup",
        "analyst_numbers",
        "analyst_v2",
        "analyst_v3",
        "tw_earnings",
        "schema",
        "supply_signals",
        "capacity",
    ):
        add(REPO / "research_app" / (name + ".py"))
    for name in (
        "__init__",
        "__main__",
        "admin",
        "backup",
        "examples",
        "intake",
        "schemas",
        "server",
        "workflow",
        "shadow",
        "turns",
        "turn_weights",
        "inquiry",
        "inquiry_weights",
        "horizon",
        "strategy",
        "strategy_weights",
        "continuation",
        "expectation",
        "transmission",
        "repricing",
        "repricing_weights",
        "excess",
        "excess_weights",
        "joint",
        "joint_weights",
        "reaction",
    ):
        add(DESK / (name + ".py"))
    for name in ("index.html", "desk.css", "desk.js", "favicon.svg"):
        add(DESK / "web" / name)
    for name in ("README.md", "requirements.txt", "requirements-test.txt"):
        add(DESK / name, name)
    add(REPO / "tests" / "test_analyst_desk.py")
    add(REPO / "tests" / "test_analyst_intake.py")
    for name in (
        "PROTOCOL.md",
        "sources.json",
        "core.json",
        "extension.json",
        "stability.py",
        "stability.json",
    ):
        add(ROOT / name, "evaluation/" + name)
    for name, obj in (
        ("submission", example()),
        ("settlement", actual_example()),
        ("reaction", reaction_example()),
    ):
        entries["examples/" + name + ".json"] = (
            json.dumps(obj, indent=2, ensure_ascii=False) + "\n"
        ).encode()
    for name, sch in contracts().items():
        entries["schemas/" + name + ".json"] = (
            json.dumps(sch, indent=2, ensure_ascii=False) + "\n"
        ).encode()
    evaluation = (
        (ROOT / "README.md")
        .read_text(encoding="utf-8")
        .split("## 重現")[0]
        .replace("../../../research_app/desk/README.md", "../README.md")
    )
    evaluation += "\n可用 python evaluation/stability.py 重算公司抽樣結果。完整回放程式、測試與原公司面板由專案修補檔提供。外部原始季報時序不在發行包內。\n"
    entries["evaluation/README.md"] = evaluation.encode()
    entries[BUNDLE + ".html"] = (build() + "\n").encode()
    entries["SHA256SUMS"] = "".join(
        hashlib.sha256(body).hexdigest() + "  " + name + "\n"
        for name, body in sorted(entries.items())
    ).encode()
    return entries


def release(path):
    with ZipFile(path, "x", compression=ZIP_DEFLATED) as z:
        for name, body in sorted(files().items()):
            info = ZipInfo(BUNDLE + "/" + name, (2026, 12, 20, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            info.create_system = 3
            z.writestr(info, body, compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    release(Path(sys.argv[1]))
