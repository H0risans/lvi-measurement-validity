import os, csv, json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch

OUT_DIR = "/tmp/v4_figures"
home = os.path.expanduser("~")
hruns = os.path.join(home, "experiments/h_20261126/runs")

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.0,
    "axes.titlesize": 10.0,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.0,
    "xtick.labelsize": 8.2,
    "ytick.labelsize": 8.2,
    "legend.fontsize": 7.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.linewidth": 0.9,
    "grid.linewidth": 0.45,
    "grid.alpha": 0.35,
    "savefig.dpi": 300,
    "pdf.fonttype": 42,
})

C_CTRL = "#4D4D4D"
C_BLUE = "#0072B2"
C_RED  = "#D55E00"
C_GRN  = "#009E73"
C_PURP = "#CC79A7"
C_YEL  = "#E69F00"
C_CYAN = "#56B4E9"

v4 = json.load(open("/tmp/v4_fig_data.json"))
ex = json.load(open("/tmp/v4_extra_data.json"))
bt = v4["by_tag"]
wf = v4["waveforms"]
ctrl_tags = [f"h_exp14_ctrl_aa_r{i}" for i in range(1, 9)]
tosc_tags = [f"h_exp14_tosc15_2_b{i}" for i in range(1, 10)]

# Compute broadband 0.2-4.5 Hz max amplitudes for dpos and drot_deg
def bb_max(tag, col):
    sr = [r for r in csv.DictReader(open(os.path.join(hruns, tag, "safety_risk.csv"))) if 30.0 <= float(r["t_vio"]) < 45.0]
    tv = np.array([float(r["t_vio"]) for r in sr])
    vals = np.array([float(r[col]) if r[col] not in ("", "nan") else np.nan for r in sr])
    ok = np.isfinite(vals)
    t0 = tv[ok] - tv[ok][0]
    y = vals[ok] - np.polyval(np.polyfit(t0, vals[ok], 1), t0)
    N = len(t0)
    freqs = np.arange(0.2, 4.5 + 1e-9, 0.05)
    amps = [abs((2.0 / N) * np.sum(y * np.exp(-1j * 2 * np.pi * f * t0))) for f in freqs]
    return float(max(amps))

dpos_bb_c = np.array([bb_max(t, "dpos") for t in ctrl_tags])
dpos_bb_p = np.array([bb_max(t, "dpos") for t in tosc_tags])
drot_bb_c = np.array([bb_max(t, "drot_deg") for t in ctrl_tags])
drot_bb_p = np.array([bb_max(t, "drot_deg") for t in tosc_tags])
dpos_m_c  = np.array([bt[t]["dp1_mm"] for t in ctrl_tags])
dpos_m_p  = np.array([bt[t]["dp1_mm"] for t in tosc_tags])

def step_roc(c_arr, p_arr):
    ths = np.sort(np.unique(np.concatenate(([0.0], c_arr, p_arr, [max(c_arr.max(), p_arr.max())*1.1]))))
    frr = [np.mean(c_arr > th)*100.0 for th in ths]
    miss = [np.mean(p_arr <= th)*100.0 for th in ths]
    auc = float(np.mean([(yi > xi) + 0.5*(yi == xi) for yi in p_arr for xi in c_arr]))
    return frr, miss, auc

fig, axs = plt.subplots(2, 2, figsize=(10.2, 7.6))
plt.subplots_adjust(hspace=0.36, wspace=0.30)

# --- Panel (a): Body lateral Y-axis waveform ---
ax = axs[0, 0]
t_ref = np.array(wf["h_exp14_ctrl_aa_r1"]["t"])
def stack_wf(tags, comp_idx=1):
    mats = []
    for tg in tags:
        t_cur = np.array(wf[tg]["t"])
        y_cur = np.array(wf[tg]["eb_mm"])[:, comp_idx]
        mats.append(np.interp(t_ref, t_cur, y_cur))
    return np.array(mats)

ctrl_ey = stack_wf(ctrl_tags, 1)
tosc_ey = stack_wf(tosc_tags, 1)
ctrl_mean_ey = ctrl_ey.mean(axis=0)
ctrl_res = ctrl_ey - ctrl_mean_ey[None, :]
tosc_res = tosc_ey - ctrl_mean_ey[None, :]

ax.axvspan(30, 45, color=C_YEL, alpha=0.15, label="0.5 Hz stimulus [30, 45) s")
ax.axhline(0, color="#666666", lw=0.7, ls=":")
ax.fill_between(t_ref, ctrl_res.min(0), ctrl_res.max(0), color=C_CTRL, alpha=0.22, label="Clean ctrl range ($n=8$)")
ax.fill_between(t_ref, tosc_res.min(0), tosc_res.max(0), color=C_RED, alpha=0.20)
ax.plot(t_ref, tosc_res.mean(0), color=C_RED, lw=1.5, label="2 px osc. trans. mean ($n=9$)")
ax.set_xlim(20, 55)
ax.set_xlabel("Sequence time $t$ (s)")
ax.set_ylabel("Lateral residual $e_y(t) - \\bar{e}_{y,\\mathrm{ctrl}}(t)$ (mm)")
ax.set_title("(a) Bounded zero-mean 0.5 Hz oscillation")
ax.grid(True)
ax.legend(loc="upper left", fontsize=7.4, frameon=True, framealpha=0.92)

# --- Panel (b): Alignment-invariant Sturm SE(3) RPE window-width sweep ---
ax = axs[0, 1]
spans = [0.5, 1.0, 2.0, 5.0]
x_idx = np.arange(len(spans))
c_means = [np.mean([bt[t]["sturm_sweep"][str(s)]*1000 for t in ctrl_tags]) for s in spans]
p_means = [np.mean([bt[t]["sturm_sweep"][str(s)]*1000 for t in tosc_tags]) for s in spans]
diffs_mm = [p - c for p, c in zip(p_means, c_means)]
for k, s in enumerate(spans):
    c_vals = np.array([bt[t]["sturm_sweep"][str(s)]*1000 for t in ctrl_tags]) - c_means[k]
    p_vals = np.array([bt[t]["sturm_sweep"][str(s)]*1000 for t in tosc_tags]) - c_means[k]
    ax.scatter(np.full_like(c_vals, k - 0.14) + np.random.default_rng(k).uniform(-0.04, 0.04, len(c_vals)),
               c_vals, color=C_CTRL, s=22, alpha=0.75, label="Clean ctrl ($n=8$)" if k==0 else "")
    ax.scatter(np.full_like(p_vals, k + 0.14) + np.random.default_rng(k+10).uniform(-0.04, 0.04, len(p_vals)),
               p_vals, color=C_RED, s=24, marker="^", alpha=0.88, label="2 px osc. trans. ($n=9$)" if k==0 else "")
ax.plot(x_idx + 0.14, diffs_mm, color=C_RED, lw=1.3, ls="--", alpha=0.75)
ax.axhline(0, color="#666666", lw=0.7, ls=":")
p_labels = ["$p=0.0003$\n($|\\sin|=0.71$)", "$p=0.0010$\n($|\\sin|=1.00$)", "$p=0.20$ (null)\n($|\\sin|=0.00$)", "$p=0.35$\n(null)"]
for k, pl in enumerate(p_labels):
    ax.text(k, 0.88 if k == 3 else 0.62, pl, ha="center", va="bottom", fontsize=7.0,
            color=C_RED if k < 2 else "#555555")
ax.text(0.03, 0.05, "Pre-aligned APE [30, 45) s:\nCtrl 19.3-26.1 vs Pert 20.3-24.6 mm\n(exact $p=0.69$, zero drift)",
        transform=ax.transAxes, fontsize=7.0, bbox=dict(boxstyle="round,pad=0.28", fc="#F8FAFC", ec="#94A3B8", lw=0.7))
ax.set_xticks(x_idx); ax.set_xticklabels(["0.5 s", "1.0 s", "2.0 s", "5.0 s"])
ax.set_xlabel("Sturm SE(3) RPE window width $T$")
ax.set_ylabel("RPE shift vs ctrl mean $\\Delta$RPE (mm)")
ax.set_title("(b) Alignment-invariant RPE window sweep")
ax.set_ylim(-1.25, 1.32)
ax.grid(True, axis="y")
ax.legend(loc="lower right", fontsize=7.3, frameon=True, framealpha=0.92)

# --- Panel (c): Complex-plane phase lock (body lateral Y-axis) ---
ax = axs[1, 0]
mb_y = complex(*v4["ctrl_mean_complex"]["b_mm"][1])
c_by = np.array([complex(*bt[t]["cb_mm"][1]) for t in ctrl_tags])
t_by = np.array([complex(*bt[t]["cb_mm"][1]) for t in tosc_tags]) - mb_y
z_by = np.array([complex(*bt[t]["cb_mm"][1]) for t in ["h_exp14_zoomc15_010_b1","h_exp14_zoomc15_018_b1","h_exp14_zoomc15_025_b1"]]) - mb_y
i_by = np.array([complex(*bt[t]["cb_mm"][1]) for t in ["h_exp14_iosc15_10_b1","h_exp14_iosc15_20_b1","h_exp14_iosc15_20_b2","h_exp14_iosc15_20_b3","h_exp14_iosc15_35_b1"]]) - mb_y
c_loo_vec = np.array([c_by[i] - np.delete(c_by, i).mean() for i in range(len(c_by))])

for rad in [0.25, 0.5, 0.75, 1.0]:
    th = np.linspace(0, 2*np.pi, 200)
    ax.plot(rad*np.cos(th), rad*np.sin(th), color="#CBD5E1", lw=0.65, ls="--")
ax.axhline(0, color="#CBD5E1", lw=0.65); ax.axvline(0, color="#CBD5E1", lw=0.65)

ax.scatter(c_loo_vec.real, c_loo_vec.imag, color=C_CTRL, s=30, label="Clean ctrl LOO ($n=8$)", zorder=3)
ax.scatter(z_by.real, z_by.imag, color=C_CYAN, marker="s", s=30, label="15 s const. zoom ($n=3$)", zorder=3)
ax.scatter(i_by.real, i_by.imag, color=C_GRN, marker="D", s=26, label="0.5 Hz illum. grad. ($n=5$)", zorder=3)
inter_t = [f"h_exp14_tosc15_2_b{i}" for i in range(4, 10)]
early_t = [f"h_exp14_tosc15_2_b{i}" for i in range(1, 4)]
t_int_v = np.array([complex(*bt[t]["cb_mm"][1]) for t in inter_t]) - mb_y
t_ear_v = np.array([complex(*bt[t]["cb_mm"][1]) for t in early_t]) - mb_y
ax.scatter(t_ear_v.real, t_ear_v.imag, color=C_YEL, marker="^", s=40, edgecolor="#7C4D00", lw=0.6, label="2 px trans. screen/conf ($n=3$)", zorder=4)
ax.scatter(t_int_v.real, t_int_v.imag, color=C_RED, marker="^", s=46, edgecolor="#6E1D00", lw=0.7, label="2 px trans. interleaved ($n=6$)", zorder=5)

m_vec = t_by.mean()
vec_arr = FancyArrowPatch((0, 0), (m_vec.real, m_vec.imag), arrowstyle="-|>", mutation_scale=13, color=C_RED, linewidth=1.8, zorder=6)
ax.add_patch(vec_arr)

ax.text(0.03, 0.03, "Interleaved 6 vs 8: 0 overlap, exact $p=0.00033$\nRayleigh $R=0.996$ ($p=1.3\\times 10^{-4}$), coh $=0.80$ mm\n6-DoF yaw: $0.0052^\\circ$ ($R=0.995$, ~63x attenuated)",
        transform=ax.transAxes, fontsize=6.4, bbox=dict(boxstyle="round,pad=0.25", fc="#FFF8F5", ec=C_RED, lw=0.75))
ax.set_xlim(-1.05, 1.35); ax.set_ylim(-1.18, 1.22)
ax.set_aspect("equal", adjustable="box")
ax.set_xlabel("Re($\\Delta c_y$) at 0.5 Hz (mm)")
ax.set_ylabel("Im($\\Delta c_y$) at 0.5 Hz (mm)")
ax.set_title("(c) Complex-plane phase lock (lateral Y-axis)")
ax.legend(loc="upper right", fontsize=6.1, frameon=True, framealpha=0.93)

# --- Panel (d): Detection-limit trade-off (miss rate vs FRR): 1-frame vs broadband vs matched ---
ax = axs[1, 1]
t6 = ex["tab6"]
ax.plot([0, 100], [100, 0], color="#94A3B8", ls="--", lw=0.9, label="Chance (AUROC = 0.50)")
roc_styles = [
    ("photo_z",       "1-frame photo_z (0.40)", C_RED,  "-"),
    ("d2",            "1-frame Mahalanobis $d^2$ (0.60)", C_BLUE, "-"),
    ("dpos",          "1-frame dpos (0.57)", C_GRN,  "--"),
    ("lidar_res_med", "1-frame LiDAR res. (0.51)", C_PURP, ":"),
]
for m, lbl, col, ls in roc_styles:
    fpr = np.array(t6[m]["roc_fpr_c30"]) * 100.0
    miss = np.array(t6[m]["roc_far_t30"]) * 100.0
    ax.plot(fpr, miss, color=col, ls=ls, lw=1.3, alpha=0.85, label=lbl)

frr_db, miss_db, auc_db = step_roc(dpos_bb_c, dpos_bb_p)
frr_dm, miss_dm, auc_dm = step_roc(dpos_m_c, dpos_m_p)
frr_rb, miss_rb, auc_rb = step_roc(drot_bb_c, drot_bb_p)

ax.step(frr_db, miss_db, where="post", color=C_YEL, lw=1.7, ls="-.", label=f"15 s dpos 0.2-4.5 Hz blind ({auc_db:.2f})")
ax.step(frr_dm, miss_dm, where="post", color="#555555", lw=1.7, ls="--", label=f"15 s dpos@1 Hz matched ({auc_dm:.2f})")
ax.step(frr_rb, miss_rb, where="post", color="#111111", lw=2.1, label=f"15 s drot 0.2-4.5 Hz blind ({auc_rb:.2f})")

ax.set_xlabel("Clean-control false-alarm rate FRR (%)")
ax.set_ylabel("Perturbed non-detection / miss rate (%)")
ax.set_title("(d) Detection-limit trade-off (1-frame vs 15 s)")
ax.set_xlim(-2, 102); ax.set_ylim(-2, 104)
ax.grid(True)
ax.legend(loc="lower left", fontsize=6.4, frameon=True, framealpha=0.94)

fig.savefig(os.path.join(OUT_DIR, "Figure_4_evidence_4panel.png"), dpi=300, bbox_inches="tight", facecolor="white")
fig.savefig(os.path.join(OUT_DIR, "Figure_4_evidence_4panel.pdf"), bbox_inches="tight", facecolor="white")
plt.close(fig)
print(f"Updated Figure_4_evidence_4panel: dpos_bb={auc_db:.3f}, dpos_matched={auc_dm:.3f}, drot_bb={auc_rb:.3f}")
