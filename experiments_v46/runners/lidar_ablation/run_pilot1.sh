#!/usr/bin/env bash
set -Eeuo pipefail
export H_ROOT="$HOME/experiments/h_20261126/lidar_ablation"
ROW_SH="$HOME/experiments/h_20261126/lidar_ablation/run_weak_lidar_row.sh"

run_pair() {
  local prefix="$1" pfn="$2" dept="$3" beam="$4"
  echo "============================================================"
  echo "[PILOT] prefix=$prefix pfn=$pfn dept=$dept beam=$beam $(date -u +%FT%TZ)"
  echo "============================================================"
  export LIDAR_PFN="$pfn"
  export LIDAR_DEPT_ERR="$dept"
  export LIDAR_BEAM_ERR="$beam"

  if [ ! -f "$H_ROOT/${prefix}_exp14_ctrl_r1/run.json" ]; then
    SEQ=exp14 KIND=ctrl DOSE_DEG=0 REP=r1 TAG="${prefix}_exp14_ctrl_r1" bash "$ROW_SH" || echo "[WARN] ${prefix}_exp14_ctrl_r1 exited $?"
  else
    echo "[SKIP] ${prefix}_exp14_ctrl_r1 already exists"
  fi

  if [ ! -f "$H_ROOT/${prefix}_exp14_tosc2_b1/run.json" ]; then
    SEQ=exp14 KIND=tosc DOSE_DEG=2 REP=b1 TAG="${prefix}_exp14_tosc2_b1" bash "$ROW_SH" || echo "[WARN] ${prefix}_exp14_tosc2_b1 exited $?"
  else
    echo "[SKIP] ${prefix}_exp14_tosc2_b1 already exists"
  fi
}

run_pair wc10 1 0.20 0.50
run_pair wc20 1 0.40 1.00
run_pair sp4  4 0.02 0.05
run_pair sp8  8 0.02 0.05

echo "=== PILOT BATCH 1 COMPLETE $(date -u +%FT%TZ) ==="
