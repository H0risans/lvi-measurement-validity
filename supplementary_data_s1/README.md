# Supplementary Data S1 (v4.6)

Derived tables and machine-readable JSON archives supporting *Silent Coherent Bias Beyond Frame-Level Gating in Tightly Coupled LiDAR–Visual–Inertial Odometry* (*Measurement*, Elsevier).

## Contents

- `Table_S1_campaign_inventory.{csv,md}`: Complete campaign run inventory across HILTI22 sequences 14, 15, and 18 (cadence thinning, Class B nulls, Class C coherent warps, two-day interleaved replication, weak-LiDAR covariance and point-sparsity ablations, and natural outage output-hold tests).
- `Table_S2_16monitor_detectability.{csv,md}`: Full 16-monitor detectability audit (7 memoryless single-frame/lag-1 monitors, 5 equal-window 15 s time-domain monitors, and 4 multi-frame spectral monitors) covering aligned AUROC, unaligned online RunMax-AUROC, and leave-one-run-out cross-site false-alarm rates.
- `Table_S3_interleaved_and_weak_lidar_audits.{csv,md}`: Exact-test audits across the nominal interleaved cohorts (`6 vs 8` and `9 vs 8`), LiDAR covariance-relaxation cohorts (`2.5x`, `5x`, `10x`, `20x` pilot), and raw point-cloud thinning cohorts (`25%`, `12.5%`).
- `derived_json/weak_lidar_full.json`: Per-run and cohort-level metrics exported by `experiments_v46/runners/lidar_ablation/eval_weak_lidar_suite.py`.
- `derived_json/fig8_fig9_data.json`: Sliding-window traces, online RunMax-AUROC summaries, and lock-in arrays used to generate Figures 8 and 9.
- `derived_json/interleaved_audit_summary.json`: Per-run interleaved Day-1 audit metrics.

HILTI22 raw rosbags are publicly available from the HILTI SLAM Challenge and are not redistributed here.
