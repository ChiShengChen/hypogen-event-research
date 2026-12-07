"""Skip the source-dependent study tests when the local filings are missing.

The raw PDF and HTML filings stay out of Git (see each study's .gitignore), so a
fresh checkout cannot rebuild the cases. test_study.py and test_audit.py are
hash-sealed in their protocol.json, which is why the skip lives here instead.
"""
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent


def full_document_sources():
    base = HERE / "full-document"
    rows = json.loads((base / "annotations.json").read_text())
    return [base / "sources" / f"{row['id']}-{side}.pdf" for row in rows for side in ("prior", "latest")]


def prevalence_sources():
    base = HERE / "prevalence"
    cases = json.loads((base / "annotations.json").read_text())
    return [base / source["path"] for case in cases for source in case["sources"].values()]


REQUIRED = {
    HERE / "full-document" / "test_study.py": full_document_sources,
    HERE / "prevalence" / "test_audit.py": prevalence_sources,
}


def pytest_collection_modifyitems(config, items):
    for test_file, sources in REQUIRED.items():
        tests = [item for item in items if item.path == test_file]
        if not tests:
            continue
        missing = [path for path in sources() if not path.exists()]
        if missing:
            skip = pytest.mark.skip(reason=f"{len(missing)} local filings missing, e.g. {missing[0].relative_to(HERE)}")
            for item in tests:
                item.add_marker(skip)
