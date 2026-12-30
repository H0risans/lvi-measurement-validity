# lvi-measurement-validity

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24412390.svg)](https://doi.org/10.5281/zenodo.24412390)

Research code, perturbation-injection harness, derived tables (**Supplementary Data S1**), and final figures accompanying the *Measurement* (Elsevier) manuscript:

> **Silent Coherent Bias Beyond Frame-Level Gating in Tightly Coupled LiDAR–Visual–Inertial Odometry**  
> Zihao Cai — Intelligent Perception and Swarm Intelligence Computing Innovation Research Center, Heilongjiang Province Key Laboratory (International Cooperation), College of Information and Communication Engineering, Harbin Engineering University (Release `v4.6`)

## Key Contributions & Release `v4.6` Scope

This repository implements an event-level stimulus–response metrological protocol for **FAST-LIVO2** on HILTI22 indoor sequences (`exp14`, `exp15`, `exp18`), cleanly separating input-image modification, per-frame processing exposure ($\rho = 1$), and 6-DoF trajectory response:

1. **Cadence Thinning & Incoherent/Photometric Nulls (Class B1–B10)**: Frame drops inflate 1 s RPE solely through missing-timestamp interpolation gaps, while nine incoherent/photometric degradation families plus a 0.5 Hz illumination-gradient control yield zero net pose drift via exposure absorption and built-in patch rejection.
2. **Sub-Capture-Radius Coherent Geometric Warps (Class C1–C4)**: Temporally coherent 0.5 Hz geometric warps enter all 150 frames quietly without raising photometric residuals ($z_{\mathrm{photo}} = 0.29\text{–}0.55$, even against resampling-matched constant zoom) yet inject a phase-locked lateral oscillation (`0.80 mm` mean across 9 anchor runs; `8.5x` median separation in two-day interleaved `6 vs 8` replication, $p = 3.3 \times 10^{-4}$).
3. **Cross-Modal Stiffness & Point-Sparsity Ablations**: Weakening LiDAR anchoring via covariance relaxation (`2.5x`, `5x`, `10x`) or physical point-cloud thinning (`25%`, `12.5%` density) monotonically amplifies the silent lateral bias up to `3.5x` (`2.6 mm`) and `3.1x` (`2.3 mm`) without drift, and `3.9x` (`2.9 mm`) at `10x` noise where cumulative APE drift emerges — while single-frame Mahalanobis $d^2$ remains `54–109` ($\ll 700$ rejection gate) and photometric residuals stay inverted (`AUROC 0.38–0.48`).
4. **16-Monitor Detectability & Regime-I Output Hold**: Seven memoryless frame-level monitors remain near chance ($|\mathrm{AUROC} - 0.5| \le 0.10$); per-site $q_{95}$-calibrated 15 s rotational spectral whiteness retains `0.85` online RunMax-AUROC under nominal dense LiDAR (`5.4%` LORO FPR on seq. 14; `7.0%` on seq. 18), while decoupled fail-silent output hold caps sequence-15 outage error at `14.2 m` vs. `7.1 km` at CP6 (`5.7 m` vs. `69.2 km` at CP9).

## Repository Layout

| Path | Description |
| --- | --- |
| `supplementary_data_s1/` | **Supplementary Tables S1–S3** (CSV & Markdown) and machine-readable derived JSON archives (`weak_lidar_full.json`, `fig8_fig9_data.json`, `interleaved_audit_summary.json`) |
| `experiments_v46/camera_fault_injector/` | ROS 1 Noetic C++ image-perturbation injector node (`camera_fault_injector`), launch files, and YAML stimulus configs |
| `experiments_v46/runners/` | Campaign runners for Class B/C sweeps, two-day interleaved replication (`interleaved/`), and weak-LiDAR covariance/sparsity ablations (`lidar_ablation/`, including `eval_weak_lidar_suite.py`) |
| `figs_v46/` | Final `v4.6` publication vector PDFs (`Figure_1.pdf`–`Figure_10.pdf`) |
| `safety_core/` | Pure C++14 decoupled availability state machine, `OutputGate`, and `Supervisor` (unit-tested, no ROS dependency) |
| `safety_ros/` | ROS 1 Noetic `supervisor_node`, launch files, and synthetic-bag verification tests |
| `adapters/`, `manifests/`, `data/`, `tools/`, `evidence/` | Archived `v0.3.2-w4c` supervisor adapters, offline W16 equivalence checks, content-replay and output-hold logs |

> **Dataset Notice**: Raw HILTI22 rosbags are publicly available from the HILTI SLAM Challenge and are **not** redistributed in this repository.

## Quick Verification (Offline Core & Derived Tables)

```bash
# 1. Build and run unit tests for the decoupled availability & output-hold core
./build_clean.sh
./run_offline_smoke.sh

# 2. Inspect Supplementary Tables S1-S3 and derived JSON archives
ls supplementary_data_s1/
```

## Archival & Citation

This repository is archived on Zenodo under Concept DOI **[10.5281/zenodo.24412390](https://doi.org/10.5281/zenodo.24412390)** (which automatically resolves to the latest release). See `CITATION.cff` for structured citation metadata.
