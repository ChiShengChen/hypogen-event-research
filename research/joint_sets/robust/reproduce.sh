#!/usr/bin/env bash
# Run via bash from any directory. Keep the host application's dependencies unchanged.
set -euo pipefail
cd "$(dirname "$0")/../../.."
export OPENBLAS_NUM_THREADS=1
export PYTHONHASHSEED=0
for module in simulate transfer analysis diagnose commitment plot
do
  python -m "research.joint_sets.robust.$module"
done
python -m pytest -q tests/test_robust_joint.py tests/test_joint.py tests/test_objective.py tests/test_hypothesis_shortlist.py
