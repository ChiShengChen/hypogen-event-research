#!/bin/sh
set -eu
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python base_trees.py
python obstruction.py
python -O verify_obstruction.py
python -O phase10.py
python -O verify_bases.py
python make_lift.py
python -O verify_lift.py
# The larger certificate takes several minutes to search from scratch.
if [ "${REBUILD_LARGE:-0}" = 1 ]; then python make_lift.py 83; fi
python verify_large.py
python exact.py
python study.py
python boundary.py
python certificates.py
python figures.py
python -m pytest -q checks.py
sha256sum -c SHA256SUMS
