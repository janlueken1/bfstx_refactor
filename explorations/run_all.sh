#!/usr/bin/env bash
# Regenerate all exploration data and figures. Run from anywhere with the venv active (or it is used directly).
set -euo pipefail
cd "$(dirname "$0")"
PY=${PYTHON:-../.venv/bin/python}
BFSTX=${BFSTX:-../.venv/bin/bfstx}
for spec in */*.json; do
  [[ "$spec" == */results/* ]] && continue
  echo "== $spec"; "$BFSTX" run -q "$spec"
done
for plot in */*_plot.py; do
  echo "== $plot"; "$PY" "$plot"
done
