"""Replay an existing E8 archive using the hash-matched V12 implementation."""

import argparse
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from benchmarks import hypothesis_improvement_e8 as e8


REPO = e8.e1.REPO
V12_SOURCE = REPO / "tests/fixtures/hypothesis-v12-source.zip"


def archived_sources(manifest):
    expected = manifest["code_sha256"]
    installed = e8.implementation()
    if installed.keys() != expected.keys():
        raise ValueError("E8 封存的程式清冊不符")
    differing = [path for path in sorted(expected) if expected[path] != installed[path]]
    with ZipFile(V12_SOURCE) as archive:
        inventory = set(archive.namelist())
        if set(differing) - inventory:
            raise ValueError(f"E8 封存版本與本機不符，且缺少封存來源 {sorted(set(differing) - inventory)}")
        sources = {path: archive.read(path) for path in differing}
    for path, data in sources.items():
        if sha256(data).hexdigest() != expected[path]:
            raise ValueError(f"E8 封存程式雜湊不符 {path}")
    return sources


def replay(root, ballots=None):
    root = root.resolve()
    command = [sys.executable, "-m", "benchmarks.hypothesis_improvement_e8_report", "--out", str(root)]
    if ballots is not None:
        command.extend(("--ballots", str(ballots.resolve())))
    sources = archived_sources(e8.e1.read(root / "manifest.json"))
    if not sources:
        subprocess.run(command, cwd=REPO, check=True)
        return

    with TemporaryDirectory(prefix="hypogen-e8-v12-") as directory:
        frozen = Path(directory)
        ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
        for package in ("benchmarks", "research_app"):
            shutil.copytree(REPO / package, frozen / package, ignore=ignore)
        protocol = frozen / e8.PROTOCOL.relative_to(REPO)
        protocol.parent.mkdir(parents=True)
        shutil.copyfile(e8.PROTOCOL, protocol)
        for path, data in sources.items():
            (frozen / path).write_bytes(data)
        subprocess.run(command, cwd=frozen, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="已解開的 E8 封存目錄")
    parser.add_argument("--ballots", type=Path, help="選填，已回收的人工作答目錄")
    args = parser.parse_args()
    replay(args.out, args.ballots)


if __name__ == "__main__":
    main()
