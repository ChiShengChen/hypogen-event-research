"""Regenerate the signed-grid obstruction using a temporary C++17 executable."""

import lzma
from pathlib import Path
import subprocess
import tempfile


def generate(cap=42):
    with tempfile.TemporaryDirectory() as work:
        exe = Path(work) / "search"
        subprocess.run(
            ["g++", "-std=c++17", "-O3", "lift_search.cpp", "-o", str(exe)], check=True
        )
        raw = subprocess.check_output([str(exe), str(cap)])
    Path(f"results/k{cap}.xz").write_bytes(lzma.compress(raw))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cap", nargs="?", type=int, default=42, choices=(42, 83))
    generate(parser.parse_args().cap)
