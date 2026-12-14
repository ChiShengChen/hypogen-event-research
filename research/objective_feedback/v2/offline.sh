#!/usr/bin/env bash
# Replay only. No service calls. Run from this directory on CPU.
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
python trial.py
python cross.py
python lm_score.py
python overlap.py
python num_score.py
python coupling.py
python descent.py
python plot_v2.py
python -m unittest -v test_v2
