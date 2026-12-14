"""Check the full depth-eight proof with a separate C++17 verifier."""

import lzma
from pathlib import Path
import subprocess
import tempfile


def verify():
    with tempfile.TemporaryDirectory() as work:
        exe = Path(work) / "verify"
        subprocess.run(
            ["g++", "-O3", "-std=c++17", "verify_large.cpp", "-o", str(exe)], check=True
        )
        for cap in (42, 83):
            raw = lzma.decompress(Path(f"results/k{cap}.xz").read_bytes())
            subprocess.run([str(exe), str(cap)], input=raw, check=True)


if __name__ == "__main__":
    verify()
