#!/usr/bin/env bash
# cf_preflight.sh -- gate before every H-pool content-family screen row.
set -u
PAT="r3live_mapping|hilti_adapter_node|hilti_r3live|fastlivo_mapping|camera_fault_injector_node|rosbag|roslaunch|rosmaster|roscore"
pkill -f "$PAT" 2>/dev/null || true
sleep 2
left=$(pgrep -af "$PAT" | grep -v h_preflight || true)
if [ -n "$left" ]; then
  echo "[preflight] ERROR leftover processes:"; echo "$left"; exit 3
fi
ok=0
for i in $(seq 1 60); do
  load1=$(cut -d' ' -f1 /proc/loadavg)
  awk -v l="$load1" 'BEGIN{exit !(l <= 3.0)}' && { ok=1; break; }
  sleep 2
done
load1=$(cut -d' ' -f1 /proc/loadavg)
[ "$ok" = "1" ] || { echo "[preflight] ERROR load1=$load1 > 3.0"; exit 3; }
mem=$(awk '/^MemAvailable:/{print $2}' /proc/meminfo)
[ "$mem" -ge 2000000 ] || { echo "[preflight] ERROR MemAvailable=${mem}kB < 2GB"; exit 3; }
avail=$(df -Pk "$HOME" | awk 'NR==2{print $4}')
[ "$avail" -ge 20000000 ] || { echo "[preflight] ERROR /home free ${avail}kB < 20GB"; exit 3; }
INJ_BIN="$HOME/catkin_ws/devel/lib/camera_fault_injector/camera_fault_injector_node"
INJ_SHA_EXPECT="aa003e2e4b0851b3de9e9f34f97803c98f93fdd98c52e6a3cfb3390d1b713fd6"
[ -x "$INJ_BIN" ] || { echo "[preflight] ERROR missing injector $INJ_BIN"; exit 3; }
INJ_SHA=$(sha256sum "$INJ_BIN" | cut -d' ' -f1)
[ "$INJ_SHA" = "$INJ_SHA_EXPECT" ] || { echo "[preflight] ERROR injector sha $INJ_SHA"; exit 3; }
CFG_DIR="${H_CFG_DIR:-$HOME/experiments/h_20261126/interleaved/cfg}"
for f in ctrl_0 zosc_025 tosc_2; do
  [ -s "$CFG_DIR/$f.yaml" ] || { echo "[preflight] ERROR missing $CFG_DIR/$f.yaml"; exit 3; }
done
echo "[preflight] ok load1=$load1 mem=${mem}kB home_free=${avail}kB injector_sha=${INJ_SHA:0:12}"
