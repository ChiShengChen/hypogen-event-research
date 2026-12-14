#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python receipts.py
python analyze.py
python diagnose.py
python query.py
python figures.py
python -m unittest -v test_v4
