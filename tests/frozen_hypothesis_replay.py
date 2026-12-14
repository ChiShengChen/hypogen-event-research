"""Run published receipt regressions with their verified, offline V12 source."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile


REPO = Path(__file__).resolve().parents[1]
BASE_COMMIT = "442860ffc899404679d5095ca810815c7149aab6"
GUARD = "HYPOGEN_FROZEN_REPLAY_TEST"


def archived_hashes():
    docs = REPO / "docs/experiments/hypothesis-improvement"
    expected = {}
    for name in ("e1-pilot/e1-replay.zip", "e5-confirmation/e5-replay.zip"):
        with ZipFile(docs / name) as archive:
            manifest = json.loads(archive.read("manifest.json"))
        for field in ("code_sha256", "e5_code_sha256"):
            for path, digest in manifest.get(field, {}).items():
                assert path not in expected or expected[path] == digest, f"Conflicting archived source: {path}"
                expected[path] = digest
    with ZipFile(docs / "e6-comparison/e6-replay.zip") as archive:
        for manifest, filename in (("manifest.json", "hypothesis_improvement_e6.py"),
                                   ("main-hypotheses/manifest.json", "hypothesis_improvement_e6_main.py")):
            expected[f"benchmarks/{filename}"] = json.loads(archive.read(manifest))["code_sha256"]
    return expected


def replay_archive_if_needed(tmp_path, nodeid):
    """Return True only after the same test passes in the frozen-source process.

    The child executes the original test body and production hash checks. The
    current production implementation remains covered by the other tests.
    """
    expected = archived_hashes()
    mismatches = [path for path, digest in expected.items()
                  if hashlib.sha256((REPO / path).read_bytes()).hexdigest() != digest]
    if os.environ.get(GUARD):
        assert os.environ[GUARD] == BASE_COMMIT, "Unknown frozen replay source"
        assert not mismatches, f"Frozen replay still has mismatched source: {mismatches}"
        return False
    if not mismatches:
        return False

    with ZipFile(REPO / "tests/fixtures/hypothesis-v12-source.zip") as archive:
        names = archive.namelist()
        assert len(names) == len(expected) and set(names) == set(expected), "Frozen source inventory changed"
        source = {name: archive.read(name) for name in names}
    for path, data in source.items():
        assert not Path(path).is_absolute() and ".." not in Path(path).parts, "Invalid frozen source path"
        assert hashlib.sha256(data).hexdigest() == expected[path], f"Frozen source hash mismatch: {path}"

    # The archived adapter also imports QuestionDraft. Its original dependency was
    # outside the ZIP manifest and the live module now needs a newer schema.
    # BASE_COMMIT:research_app/hypothesis_questions.py (git blob 0a4a3abe85).
    questions = (REPO / "tests/fixtures/v12-hypothesis-questions.py.txt").read_bytes()
    assert hashlib.sha256(questions).hexdigest() == "d1d09c7d4ff8d75307609e6803ad7034337fb29781ce96225bbbdc1c4d4d662d"
    source["research_app/hypothesis_questions.py"] = questions

    frozen = tmp_path / "frozen-v12-replay"
    frozen.mkdir()
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache")
    for directory in ("research_app", "benchmarks", "tests", "docs", "configs", "research"):
        shutil.copytree(REPO / directory, frozen / directory, ignore=ignore)
    for path, data in source.items():
        destination = frozen / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)

    environment = dict(os.environ, PYTHONPATH=str(frozen), **{GUARD: BASE_COMMIT})
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", nodeid], cwd=frozen, env=environment,
        capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, (
        f"Verified V12 replay failed for {nodeid}\n{result.stdout}\n{result.stderr}"
    )
    return True
