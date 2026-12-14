#!/usr/bin/env bash
# No sampling or weight downloads.
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python tasks.py
python receipts.py
python score.py
python symbolic.py
python diagnostics.py
python repair.py
python plot_open.py
python -m unittest -v test_v3
