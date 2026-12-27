#!/usr/bin/env bash
set -Eeuo pipefail
export H_ROOT="$HOME/experiments/h_20261126/lidar_ablation"
ROW_SH="$HOME/experiments/h_20261126/lidar_ablation/run_weak_lidar_row.sh"

run_interleaved_pairs() {
  local prefix="$1" pfn="$2" dept="$3" beam="$4"
  shift 4
  export LIDAR_PFN="$pfn"
  export LIDAR_DEPT_ERR="$dept"
  export LIDAR_BEAM_ERR="$beam"

  for k in "$@"; do
    echo "============================================================"
    echo "[BATCH1] prefix=$prefix pair=$k pfn=$pfn dept=$dept beam=$beam $(date -u +%FT%TZ)"
    echo "============================================================"
    local ctag="${prefix}_exp14_ctrl_r${k}"
    local ttag="${prefix}_exp14_tosc2_b${k}"

    if [ ! -f "$H_ROOT/$ctag/run.json" ]; then
      SEQ=exp14 KIND=ctrl DOSE_DEG=0 REP="r${k}" TAG="$ctag" bash "$ROW_SH" || echo "[WARN] $ctag exited $?"
    else
      echo "[SKIP] $ctag already exists"
    fi

    if [ ! -f "$H_ROOT/$ttag/run.json" ]; then
      SEQ=exp14 KIND=tosc DOSE_DEG=2 REP="b${k}" TAG="$ttag" bash "$ROW_SH" || echo "[WARN] $ttag exited $?"
    else
      echo "[SKIP] $ttag already exists"
    fi
  done
}

# 2.5x covariance relaxation: full 4 vs 4 interleaved
run_interleaved_pairs wc2p5 1 0.05 0.125 1 2 3 4

# 10x covariance relaxation: remaining 3 interleaved pairs (r1/b1 already done in pilot)
run_interleaved_pairs wc10 1 0.20 0.50 2 3 4

echo "=== BATCH 1 (COV 2.5x & 10x) COMPLETE $(date -u +%FT%TZ) ==="
