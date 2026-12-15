#!/bin/sh
set -eu
cd "$(dirname "$0")"
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
cp ../../../objective_feedback/v4/paper/*.sty main.tex budget.png "$out/"
(cd "$out" && tectonic --only-cached main.tex)
cp "$out/main.pdf" main.pdf
