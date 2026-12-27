#!/usr/bin/env bash
# cf_batch.sh -- H pool snow_blob screen: three rows, no retry.
#   ROWS : TSV seq <TAB> kind <TAB> dose <TAB> rep <TAB> tag
#   H_ROOT : output root (default ~/experiments/h_20261126/runs)
# Invalid rows are counted; any existing run.json (done or invalid) is skipped
# so a re-invocation never silently retries a row.
# Stops after 3 invalid rows or a failed preflight.
set -u
ROWS="${ROWS:-$HOME/experiments/h_20261126/interleaved/rows_interleaved.tsv}"
export H_ROOT="${H_ROOT:-$HOME/experiments/h_20261126/runs}"
export H_CFG_DIR="${H_CFG_DIR:-$HOME/experiments/h_20261126/interleaved/cfg}"
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
RUNNER="$SCRIPT_DIR/run_interleaved_row.sh"
PRE="$SCRIPT_DIR/interleaved_preflight.sh"
mkdir -p "$H_ROOT"
LOG="$H_ROOT/batch.log"
n=0; ok=0; skip=0; bad=0

echo "[batch] start $(date -u +%FT%TZ) rows=$ROWS root=$H_ROOT" | tee -a "$LOG"

while IFS=$'\t' read -r seq kind dose rep tag; do
  [ -z "${seq:-}" ] && continue
  case "$seq" in \#*) continue;; esac
  n=$((n+1))
  out="$H_ROOT/$tag"
  if [ -s "$out/run.json" ]; then
    skip=$((skip+1)); echo "[batch] skip $tag (run.json exists)" | tee -a "$LOG"; continue
  fi
  echo "[batch] run $tag $(date -u +%FT%TZ)" | tee -a "$LOG"
  if ! bash "$PRE" >> "$LOG" 2>&1; then
    echo "[batch] preflight failed, stop" | tee -a "$LOG"; exit 3
  fi
  SEQ="$seq" KIND="$kind" DOSE_DEG="$dose" REP="$rep" TAG="$tag" bash "$RUNNER" >> "$LOG" 2>&1
  rc=$?
  valid=0
  [ -s "$out/run.json" ] && valid=$(python3 -c "import json;print(1 if json.load(open('$out/run.json')).get('valid') else 0)" 2>/dev/null || echo 0)
  if [ "$rc" = "0" ] && [ "${valid:-0}" = "1" ]; then
    ok=$((ok+1)); echo "[batch] ok $tag" | tee -a "$LOG"
  else
    bad=$((bad+1)); echo "[batch] invalid $tag rc=$rc valid=$valid" | tee -a "$LOG"
  fi
  if [ "$bad" -ge 3 ]; then
    echo "[batch] three invalid rows, stop" | tee -a "$LOG"; exit 4
  fi
done < "$ROWS"

echo "[batch] end $(date -u +%FT%TZ) total=$n ok=$ok skip=$skip invalid=$bad" | tee -a "$LOG"
