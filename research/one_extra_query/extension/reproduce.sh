#!/bin/sh
set -eu
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p results paper
for stage in exact expected experiments learning guarded controls figures tests; do
    echo "Running $stage.py"
    python "$stage.py"
done
sha256sum -c SHA256SUMS
