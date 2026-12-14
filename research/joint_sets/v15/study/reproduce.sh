#!/usr/bin/env bash
# Run with bash from a checkout. Uses the pinned SEC panel and saved model logits.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
module=research.joint_sets.v15.study
for step in experiment external followup figures; do
    python -m "$module.$step"
done
python -m pytest -q research/joint_sets/v15/study/test_study.py
