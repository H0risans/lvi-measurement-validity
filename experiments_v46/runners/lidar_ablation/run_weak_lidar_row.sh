#!/usr/bin/env bash
# run_snow_row.sh -- H pool, snow_blob screen: one row.
#
# Pre-registered: 补正实验包/H池_雪花点_预登记_20261127.md (frozen 2026-11-27 14:30)
# Protocol:
#   * estimator  = FAST-LIVO2 ef79447, libvio 7f6317c8...
#   * injector   = camera_fault_injector snow_blob (binary sha c55cdce...)
#   * select_stride=4, [30,32), rosbag play -r 1.0, whole bag
#   * settle = trajectory bytes stable 3 x 5 s, cap 240 s
#   * safety  = instrument only
#
# Usage:
#   SEQ=exp14 KIND=fog_p DOSE_DEG=0.07 REP=b1 TAG=h_exp14_fog_p_007_b1 bash run_cf_row.sh
set -Eeuo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
set +u
source "${ROS_SETUP:-/opt/ros/noetic/setup.bash}"
set -u
WS="${CATKIN_WS:-$HOME/catkin_ws}"
SRC="${FASTLIVO_SRC:-$WS/src/fast_livo}"
INJ_REPO="$WS/src/camera_fault_injector"
INJ_BIN="$WS/devel/lib/camera_fault_injector/camera_fault_injector_node"
LOG_ROOT="$SRC/Log"
CONFIG="$SRC/config/HILTI22.yaml"
BASE_CFG="$SRC/config/HILTI22_select10.yaml"
BASE_SHA_EXPECT="${BASE_SHA_EXPECT:-9f5b3102008902c93520037ce22c49530e9c29ac495cb352c5547d9df3cb6570}"
BAGDIR="${HILTI22_DIR:-$HOME/datasets/HILTI22}"
CFG_DIR="${H_CFG_DIR:-$HOME/experiments/h_20261126/interleaved/cfg}"
INJECTED_TOPIC="/fault_injector/image_raw"
EXPECT_COMMIT="${EXPECT_COMMIT:-ef79447}"
LIBVIO_SHA_EXPECT="${LIBVIO_SHA_EXPECT:-7f6317c8cc503ca2daab4cc76203111ad15bdd95296440f7d03863295af91029}"
INJ_BIN_SHA_EXPECT="${INJ_BIN_SHA_EXPECT:-aa003e2e4b0851b3de9e9f34f97803c98f93fdd98c52e6a3cfb3390d1b713fd6}"
RATE=1
STABLE_TICKS="${H_STABLE_TICKS:-3}"
MAX_SETTLE_S="${H_MAX_SETTLE_S:-240}"

SEQ="${SEQ:?set SEQ}"
KIND="${KIND:?set KIND}"
DOSE_DEG="${DOSE_DEG:?set DOSE_DEG}"
REP="${REP:?set REP}"
TAG="${TAG:-h_${SEQ}_${KIND}_${DOSE_DEG}_${REP}}"
ROOT="${H_ROOT:-$HOME/experiments/h_20261126/runs}"
OUT="$ROOT/$TAG"
RUN_OUT="$OUT"
mkdir -p "$OUT"

fail() { echo "ERROR: $*" >&2; exit 2; }

case "$SEQ" in
  exp14) BAGF="exp14_basement_2.bag"
         BAG_SHA_EXPECT="${BAG_SHA_EXPECT:-18eea013076b8263ababf4f36eb68d331564a0a493262b006dc0dddc2aa85b82}" ;;
  exp18) BAGF="exp18_corridor_lower_gallery_2.bag"
         BAG_SHA_EXPECT="${BAG_SHA_EXPECT:-98373b52f207b9ace3914792b5604a6642f89441190cabca6acbaf1d17249280}" ;;
  *) fail "unknown SEQ=$SEQ" ;;
esac

case "$KIND" in
  fog_p|fog_i) MODE=fog_depth ;;
  gauss) MODE=gaussian_blur ;;
  trans) MODE=translation ;;
  fused) MODE=fused_content ;;
  snow) MODE=snow_blob ;;
  zoom|zoomc|zosc) MODE=zoom_ramp ;;
  tosc) MODE=trans_ramp ;;
  sosc) MODE=shear_osc2s ;;
  posc) MODE=parallax_osc2s ;;
  iosc) MODE=illum_osc2s ;;
  ctrl) MODE=passthrough ;;
  tramp) MODE=trans_ramp ;;
  *) fail "unknown KIND=$KIND" ;;
esac

case "$KIND" in
  fog_p|fog_i) PARAM=fog_beta ;;
  gauss) PARAM=gaussian_sigma ;;
  trans) PARAM=translation_dx ;;
  fused) PARAM=fused ;;
  snow) PARAM=snow_blob_radius ;;
  zoom|zoomc|zosc) PARAM=zoom_max ;;
  tosc) PARAM=trans_ramp_dx ;;
  sosc) PARAM=shear_max ;;
  posc) PARAM=parallax_max ;;
  iosc) PARAM=illum_max ;;
  ctrl) PARAM=select_stride ;;
  tramp) PARAM=trans_ramp_dx ;;
  *) fail "unknown KIND=$KIND" ;;
esac

PARAM_KEY="$PARAM"
[ "$PARAM" = "fused" ] && PARAM_KEY=fog_beta

case "$DOSE_DEG" in
  0.07) DOSE_TAG=007 ;;
  0.04) DOSE_TAG=004 ;;
  0.02) DOSE_TAG=002 ;;
  15|15.0) DOSE_TAG=15 ;;
  10|10.0) DOSE_TAG=10 ;;
  5|5.0) DOSE_TAG=5 ;;
  20|20.0) DOSE_TAG=20 ;;
  0|0.0) DOSE_TAG=0 ;;
  0.005) DOSE_TAG=005 ;;
  0.01) DOSE_TAG=010 ;;
  0.0025) DOSE_TAG=0025 ;;
  0.00125) DOSE_TAG=00125 ;;
  6|6.0) DOSE_TAG=6 ;;
  8|8.0) DOSE_TAG=8 ;;
  0.14|0.140) DOSE_TAG=014 ;;
  0.22|0.220) DOSE_TAG=022 ;;
  0.30|0.300) DOSE_TAG=030 ;;
  0.015) DOSE_TAG=015 ;;
  0.008) DOSE_TAG=008 ;;
  0.010) DOSE_TAG=010 ;;
  0.018) DOSE_TAG=018 ;;
  0.025) DOSE_TAG=025 ;;
  0.035) DOSE_TAG=035 ;;
  0.030|0.03) DOSE_TAG=030 ;;
  0.060|0.06) DOSE_TAG=060 ;;
  1|1.0) DOSE_TAG=1 ;;
  2|2.0) DOSE_TAG=2 ;;
  3|3.0) DOSE_TAG=3 ;;
  35|35.0) DOSE_TAG=35 ;;
  4|4.0) DOSE_TAG=4 ;;
  6|6.0) DOSE_TAG=6 ;;
  *) fail "unknown DOSE_DEG=$DOSE_DEG" ;;
esac
if [ "$KIND" = "fused" ]; then
  INJ_CFG="$CFG_DIR/fused_${DOSE_TAG}.yaml"
else
  INJ_CFG="$CFG_DIR/${KIND}_${DOSE_TAG}.yaml"
fi
SAMPLES=0
PARAM_VALUE=$(awk -v k="$PARAM_KEY" '$1 == k":" {print $2}' "$INJ_CFG")
FOG_DIR=$(awk '/^fog_direction:/{print $2}' "$INJ_CFG")

[ -s "$BASE_CFG" ] || fail "missing $BASE_CFG"
BASE_SHA=$(sha256sum "$BASE_CFG" | cut -d' ' -f1)
[ "$BASE_SHA" = "$BASE_SHA_EXPECT" ] || fail "base config sha $BASE_SHA != $BASE_SHA_EXPECT"
[ -s "$INJ_CFG" ] || fail "missing injector config $INJ_CFG"
INJ_CFG_SHA=$(sha256sum "$INJ_CFG" | cut -d' ' -f1)
BAG="$BAGDIR/$BAGF"
[ -s "$BAG" ] || fail "missing bag $BAG"

REPO_COMMIT=$(git -C "$SRC" rev-parse --short HEAD)
[ "$REPO_COMMIT" = "$EXPECT_COMMIT" ] || fail "fast_livo HEAD is $REPO_COMMIT, expected $EXPECT_COMMIT"
LIBVIO_SHA=$(sha256sum "$WS/devel/lib/libvio.so" | cut -d' ' -f1)
[ "$LIBVIO_SHA" = "$LIBVIO_SHA_EXPECT" ] || fail "libvio sha $LIBVIO_SHA != $LIBVIO_SHA_EXPECT"
[ -x "$INJ_BIN" ] || fail "missing injector binary $INJ_BIN"
INJ_BIN_SHA=$(sha256sum "$INJ_BIN" | cut -d' ' -f1)
[ "$INJ_BIN_SHA" = "$INJ_BIN_SHA_EXPECT" ] || fail "injector sha $INJ_BIN_SHA != $INJ_BIN_SHA_EXPECT"
INJ_COMMIT=$(git -C "$INJ_REPO" rev-parse --short HEAD)

# ---- estimator config -------------------------------------------------------
set_key() {
  local f="$1" k="$2" v="$3" n
  n=$(grep -c "^\( *\)${k}:" "$f" || true)
  [ "$n" = "1" ] || { echo "ERROR: key '$k' matches $n times in $f" >&2; return 1; }
  sed -i "s|^\( *\)${k}:.*|\1${k}: ${v}|" "$f"
}
CP_CFG="$OUT/applied_HILTI22.yaml"
cp -- "$BASE_CFG" "$CP_CFG"
set_key "$CP_CFG" seq_name "\"$TAG\""
set_key "$CP_CFG" img_en 1
set_key "$CP_CFG" img_topic "\"$INJECTED_TOPIC\""
set_key "$CP_CFG" hilti_en "false"
set_key "$CP_CFG" health_log_enable true
set_key "$CP_CFG" vio_pause_after 0.0
set_key "$CP_CFG" vio_pause_start 0.0
[ -n "${LIDAR_PFN:-}" ] && set_key "$CP_CFG" point_filter_num "$LIDAR_PFN"
[ -n "${LIDAR_DEPT_ERR:-}" ] && set_key "$CP_CFG" dept_err "$LIDAR_DEPT_ERR"
[ -n "${LIDAR_BEAM_ERR:-}" ] && set_key "$CP_CFG" beam_err "$LIDAR_BEAM_ERR"
set_key "$CP_CFG" vio_pause_end 0.0
set_key "$CP_CFG" diagnostic_enable false
set_key "$CP_CFG" img_time_offset 0.0

CFG_SHA_AT_START=$(sha256sum "$CONFIG" | cut -d' ' -f1)
cp -- "$CONFIG" "$ROOT/config_at_start_$TAG.yaml"
cp -- "$INJ_CFG" "$OUT/applied_fault.yaml"

# safety = instrument (record only; never gate)
export SAFETY_RISK_CSV="$OUT/safety_risk.csv"
unset SAFETY_RISK_MODE SAFETY_RISK_THRESHOLDS || true

rm -f "$LOG_ROOT/result/$TAG.txt" "$LOG_ROOT/health/${TAG}_vio.csv" "$LOG_ROOT/health/${TAG}_img.csv"
cp -- "$CP_CFG" "$CONFIG"

{
  printf 'tag=%s\nseq=%s\nkind=%s\ndose_deg=%s\nrep=%s\nmode=%s\nparam_name=%s\nparam_value=%s\nfog_direction=%s\n' \
    "$TAG" "$SEQ" "$KIND" "$DOSE_DEG" "$REP" "$MODE" "$PARAM" "$PARAM_VALUE" "$FOG_DIR"
  printf 'accounting=H-pool content-family screen: one row = 1 P0\n'
  printf 'start_utc=%s\n' "$(date -u +%FT%TZ)"
  printf 'fast_livo_commit=%s\n' "$REPO_COMMIT"
  printf 'libvio_sha256=%s\n' "$LIBVIO_SHA"
  printf 'liblaser_mapping_sha256=%s\n' "$(sha256sum "$WS/devel/lib/liblaser_mapping.so" | cut -d' ' -f1)"
  printf 'base_config=%s\nbase_config_sha256=%s\n' "$BASE_CFG" "$BASE_SHA"
  printf 'applied_config_sha256=%s\n' "$(sha256sum "$CP_CFG" | cut -d' ' -f1)"
  printf 'img_topic=%s\n' "$INJECTED_TOPIC"
  printf 'bag=%s\nbag_sha256=%s\n' "$BAG" "$(sha256sum "$BAG" | cut -d' ' -f1)"
  printf 'injector_commit=%s\ninjector_bin_sha256=%s\n' "$INJ_COMMIT" "$INJ_BIN_SHA"
  printf 'fault_cfg=%s\nfault_cfg_sha256=%s\n' "$INJ_CFG" "$INJ_CFG_SHA"
  printf 'snow_blob_radius=%s\nsnow_blob_flakes=%s\nsnow_blob_haze=%s\n' \
    "$(awk '/^snow_blob_radius:/{print $2}' "$OUT/applied_fault.yaml")" \
    "$(awk '/^snow_blob_flakes:/{print $2}' "$OUT/applied_fault.yaml")" \
    "$(awk '/^snow_blob_haze:/{print $2}' "$OUT/applied_fault.yaml")"
  fault_fields="^start_time_s:|^end_time_s:|^mode:|^fog_beta:|^fog_airlight:|^fog_direction:"
  fault_fields="${fault_fields}|^gaussian_sigma:|^translation_dx:|^snow_blob_radius:"
  fault_fields="${fault_fields}|^snow_blob_flakes:|^snow_blob_haze:|^snow_blob_seed:"
  fault_fields="${fault_fields}|^select_stride:|^select_phase:"
  printf 'fault_window=%s\n' "$(grep -hE "$fault_fields" "$OUT/applied_fault.yaml" | tr '\n' ' ')"
  printf 'safety=instrument\n'
  printf 'safety_csv=%s\n' "$OUT/safety_risk.csv"
  printf 'pre_load1=%s\n' "$(cut -d' ' -f1 /proc/loadavg)"
} > "$OUT/env_pre.txt"

# shellcheck disable=SC1091
source "${EXP_RUNTIME:-$HOME/experiments/scripts/experiment_runtime.sh}"

experiment_environment

experiment_start "$OUT/injector.log" taskset -c "${INJECTOR_CPUS:-0-1}" roslaunch camera_fault_injector \
  camera_fault_injector.launch config:="$OUT/applied_fault.yaml" \
  fault_log_enable:=true fault_log_path:="$OUT/fault_events.csv"
INJ_PID=$STARTED_PID
experiment_wait_topic "$INJECTED_TOPIC" "$INJ_PID"

experiment_start "$OUT/launch.log" roslaunch fast_livo mapping_hesaixt32_hilti22.launch rviz:=false
LAUNCH_PID=$STARTED_PID
experiment_wait_topic /aft_mapped_to_init "$LAUNCH_PID"

PLAY_T0=$(date +%s)
rosbag play -r "$RATE" "$BAG" < /dev/null >> "$OUT/play.log" 2>&1 || echo "[$TAG] rosbag rc=$?" >> "$OUT/play.log"
PLAY_T1=$(date +%s)
echo "[$TAG] play wall seconds: $((PLAY_T1 - PLAY_T0))" >> "$OUT/play.log"

traj_in="$LOG_ROOT/result/$TAG.txt"
prev=-1
cur=0
stable=0
waited=0
settled=0
while [ "$waited" -lt "$MAX_SETTLE_S" ]; do
  cur=0
  [ -s "$traj_in" ] && cur=$(stat -c %s "$traj_in")
  if [ "$cur" = "$prev" ] && [ "$cur" != 0 ]; then
    stable=$((stable + 1))
  else
    stable=0
  fi
  [ "$stable" -ge "$STABLE_TICKS" ] && { settled=1; break; }
  prev=$cur
  sleep 5
  waited=$((waited + 5))
done
settle_timeout=$((1 - settled))

experiment_stop "$LAUNCH_PID"
experiment_stop "$INJ_PID"
cp -- "$ROOT/config_at_start_$TAG.yaml" "$CONFIG"
after=$(sha256sum "$CONFIG" | cut -d' ' -f1)
[ "$after" = "$CFG_SHA_AT_START" ] || fail "config changed during run ($CFG_SHA_AT_START -> $after)"

[ -s "$traj_in" ] && cp -- "$traj_in" "$OUT/$SEQ.txt" || true
vio_in="$LOG_ROOT/health/${TAG}_vio.csv"
[ -s "$vio_in" ] && cp -- "$vio_in" "$OUT/${SEQ}_vio.csv" || true

rows=0; erows=0; vrows=0
[ -s "$OUT/$SEQ.txt" ] && rows=$(grep -vc '^#' "$OUT/$SEQ.txt" || true)
[ -s "$OUT/fault_events.csv" ] && erows=$(grep -vc '^#' "$OUT/fault_events.csv" || true)
[ -s "$OUT/${SEQ}_vio.csv" ] && vrows=$(($(wc -l < "$OUT/${SEQ}_vio.csv") - 1))

# ---- content-family events in [30,32) + safety rows -----------------------
python3 - "$OUT" "$KIND" "$PARAM" "$PARAM_VALUE" "$FOG_DIR" <<'PY' > "$OUT/fault_summary.json"
import csv, json, os, sys
out, kind, param, pval, fogdir = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
act = {"fog_p": "fog_depth", "fog_i": "fog_depth",
       "gauss": "gaussian_blur", "trans": "translation",
       "fused": "fused_content", "snow": "snow_blob",
       "zoom": "zoom_ramp", "zoomc": "zoom_ramp", "zosc": "zoom_ramp",
       "tosc": "trans_ramp", "sosc": "shear_osc2s",
       "posc": "parallax_osc2s", "iosc": "illum_osc2s",
       "ctrl": "pass", "tramp": "trans_ramp"}[kind]
ev = []
path = os.path.join(out, "fault_events.csv")
if os.path.exists(path):
    with open(path, newline="") as f:
        lines = [ln for ln in f if not ln.startswith("#")]
    for d in csv.DictReader(lines):
        if d.get("in_window") == "1" and d.get("action") == act:
            ev.append(d)
def num(d, k):
    try: return float(d.get(k, ""))
    except Exception: return None
tr = [num(d, "t_rel_s") for d in ev if num(d, "t_rel_s") is not None]
rec = {
    "injection_events": len(ev),
    "injection_action": act,
    "kind": kind,
    "param_name": param,
    "param_value": float(pval),
    "fog_direction": fogdir or None,
    "t_rel_min": min(tr) if tr else None,
    "t_rel_max": max(tr) if tr else None,
}
json.dump(rec, sys.stdout, indent=1)
PY

ev_json=$(cat "$OUT/fault_summary.json")
ev_n=$(python3 -c "import json;print(json.load(open('$OUT/fault_summary.json'))['injection_events'])")
srows=0
[ -s "$OUT/safety_risk.csv" ] && srows=$(($(grep -vc '^#' "$OUT/safety_risk.csv") - 1))

{
  printf 'settle_timeout=%s\nplay_wall_s=%s\ntraj_rows=%s\nvio_rows=%s\nfault_event_rows=%s\n' \
    "$settle_timeout" "$((PLAY_T1 - PLAY_T0))" "$rows" "$vrows" "$erows"
  printf 'safety_csv_rows=%s\n' "$srows"
  printf 'injection_events=%s\n' "$ev_n"
  printf 'end_utc=%s\n' "$(date -u +%FT%TZ)"
} >> "$OUT/env_pre.txt"

python3 - "$OUT" "$SEQ" "$KIND" "$DOSE_DEG" "$REP" "$TAG" \
  "$rows" "$vrows" "$erows" "$settle_timeout" "$ev_n" \
  "$MODE" "$PARAM" "$PARAM_VALUE" "$FOG_DIR" <<'PY'
import json, os, sys
out, seq, kind, dose, rep, tag, rows, vrows, erows, settle, evn, mode, param, pval, fogdir = sys.argv[1:]
kv = {}
for line in open(os.path.join(out, "env_pre.txt"), encoding="utf-8", errors="replace"):
    if "=" in line:
        k, v = line.rstrip("\n").split("=", 1)
        kv[k] = v
fs = json.load(open(os.path.join(out, "fault_summary.json")))
reasons = []
if int(rows) < 300: reasons.append("traj_rows<300")
if kind != "ctrl" and int(evn) < 140: reasons.append("injection_events<140")
if int(settle) != 0: reasons.append("settle_timeout")
if int(kv.get("safety_csv_rows") or 0) < 100: reasons.append("safety_csv_rows<100")
rec = {
    "tag": tag, "seq": seq, "kind": kind, "dose_deg": 0.0, "rep": rep,
    "mode": mode, "param_name": param, "param_value": float(pval),
    "fog_direction": fogdir or None, "blur_samples": 0,
    "snow_blob_radius": kv.get("snow_blob_radius"),
    "snow_blob_flakes": kv.get("snow_blob_flakes"),
    "snow_blob_haze": kv.get("snow_blob_haze"),
    "snow_blob_seed": kv.get("snow_blob_seed"),
    "fast_livo_commit": kv.get("fast_livo_commit"), "libvio_sha256": kv.get("libvio_sha256"),
    "bag_sha256": kv.get("bag_sha256"), "fault_cfg_sha256": kv.get("fault_cfg_sha256"),
    "injector_bin_sha256": kv.get("injector_bin_sha256"),
    "fault_window": kv.get("fault_window"),
    "rows": int(rows), "vio_rows": int(vrows), "fault_event_rows": int(erows),
    "play_wall_s": int(kv.get("play_wall_s") or 0),
    "settle_timeout": int(settle),
    "safety": "instrument",
    "safety_csv": kv.get("safety_csv"),
    "safety_csv_rows": int(kv.get("safety_csv_rows") or 0),
    "injection_action": fs.get("injection_action"),
    "injection_events": int(evn),
    "t_rel_min": fs.get("t_rel_min"),
    "t_rel_max": fs.get("t_rel_max"),
    "status": "done" if not reasons else "invalid",
    "valid": not reasons,
    "invalid_reasons": reasons,
}
json.dump(rec, open(os.path.join(out, "run.json"), "w"), indent=1, ensure_ascii=False)
print(json.dumps(rec, ensure_ascii=False))
PY

echo "[$TAG] done rows=$rows events=$ev_n settle_timeout=$settle_timeout"
