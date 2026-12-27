import os, json, math
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

OUT_DIR = "/tmp/v4_figures"
os.makedirs(OUT_DIR, exist_ok=True)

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

def save_fig(fig, name):
    fig.savefig(os.path.join(OUT_DIR, f"{name}.png"), dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(os.path.join(OUT_DIR, f"{name}.pdf"), bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Rendered {name}.png / .pdf")

# ==============================================================================
# FIGURE 1: Event-level stimulus-response architecture and three-stage audit gate
# ==============================================================================
fig, ax = plt.subplots(figsize=(10.6, 4.8))
ax.set_xlim(0, 100); ax.set_ylim(0, 56); ax.axis("off")

def box(x, y, w, h, title, body="", fc="#F7F9FC", ec="#2B4C7E", lw=1.2, title_size=8.6, body_size=7.4):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.45,rounding_size=1.1",
                       facecolor=fc, edgecolor=ec, linewidth=lw)
    ax.add_patch(p)
    if body:
        ax.text(x + w/2, y + h*0.73, title, ha="center", va="center", fontsize=title_size, fontweight="bold", color="#111111")
        ax.text(x + w/2, y + h*0.32, body, ha="center", va="center", fontsize=body_size, color="#333333", linespacing=1.32)
    else:
        ax.text(x + w/2, y + h/2, title, ha="center", va="center", fontsize=title_size, fontweight="bold", color="#111111")

def arrow(x1, y1, x2, y2, label="", color="#333333", rad=0.0, dx=0.0, dy=2.2, lsize=7.4):
    arr = FancyArrowPatch((x1, y1), (x2, y2), connectionstyle=f"arc3,rad={rad}",
                          arrowstyle="-|>", mutation_scale=13, color=color, linewidth=1.3)
    ax.add_patch(arr)
    if label:
        ax.text((x1+x2)/2 + dx, (y1+y2)/2 + dy, label, ha="center", va="center", fontsize=lsize, color=color, fontweight="bold")

ax.text(1.2, 53.5, "(a) Event-level stimulus-response measurement chain (frozen FAST-LIVO2 instrument)",
        fontsize=9.6, fontweight="bold", color="#1B365D")
ax.add_patch(FancyBboxPatch((1, 28.5), 98, 23.0, boxstyle="round,pad=0.3,rounding_size=1.0",
                            facecolor="#FAFBFC", edgecolor="#CBD5E1", linewidth=0.9, linestyle="--"))

box(2.2, 33.5, 19.5, 14.5, "HILTI22 Raw Stream", "40 Hz mono8 camera\n10 Hz LiDAR + 200 Hz IMU\nSHA-256 verified bag", fc="#EEF4FB", ec=C_BLUE)
box(26.5, 33.5, 21.0, 14.5, "Stimulus Controller", "4:1 phase-aligned -> 10 Hz\nPixel payload in [30, 45) s\nTimestamps & order intact", fc="#FFF5EB", ec=C_RED)
box(52.3, 33.5, 22.2, 14.5, "Frozen FAST-LIVO2 ESIKF", "Sequential LiDAR -> Visual -> IMU\n8x8 direct patches, scalar tau\nPose logged after LiDAR step", fc="#EDF7F2", ec=C_GRN)
box(79.3, 33.5, 18.5, 14.5, "Published Pose &\nTelemetry", "6-DoF trajectory x_t\nphoto_z, d2, dpos, drot\ninliers, lidar_pts", fc="#F5F0FA", ec=C_PURP)

arrow(22.2, 40.7, 26.0, 40.7, "40 Hz", dy=2.4, lsize=6.8)
arrow(48.0, 40.7, 51.8, 40.7, "10 Hz", dy=2.4, lsize=6.8)
arrow(75.0, 40.7, 78.8, 40.7, "post-LIO", dy=2.4, lsize=6.5)
ax.text(37.0, 30.6, "Logs fault_events.csv", ha="center", fontsize=7.3, style="italic", color=C_RED)
ax.text(63.4, 30.6, "Read-only telemetry; no filter edit", ha="center", fontsize=7.3, style="italic", color=C_GRN)

ax.text(1.2, 24.8, "(b) Three-stage auditable attribution protocol (VIM-aligned)",
        fontsize=9.6, fontweight="bold", color="#1B365D")
ax.add_patch(FancyBboxPatch((1, 1.5), 98, 21.5, boxstyle="round,pad=0.3,rounding_size=1.0",
                            facecolor="#FAFBFC", edgecolor="#CBD5E1", linewidth=0.9, linestyle="--"))

box(2.2, 4.8, 28.5, 15.0, "Stage 1: Payload Provenance", "Per-frame event table & SHA-256\nVerifies identical t < 30 s pass path\nSeparates cadence vs content", fc="#FFFFFF", ec="#475569")
box(35.8, 4.8, 28.5, 15.0, "Stage 2: Processing Exposure", "Telemetry X_i = 1[i in I] * 1[i in V]\nRequire rho = 1.0 (150/150 frames)\nRules out unconsumed inputs", fc="#FFFFFF", ec=C_BLUE)
box(69.3, 4.8, 28.5, 15.0, "Stage 3: Trajectory Response", "Sturm SE(3) RPE (0.5/1/2/5 s) & APE\nBody-axis 0.5 Hz complex lock-in\nRayleigh phase & exact perm. tests", fc="#FFFFFF", ec=C_RED)

arrow(31.2, 12.3, 35.3, 12.3, "Pass", dy=2.3, lsize=6.8)
arrow(64.8, 12.3, 68.8, 12.3, "rho=1", dy=2.3, lsize=6.6)

save_fig(fig, "Figure_1_architecture")

# ==============================================================================
# FIGURE 2: Stateful availability state machine (with hysteresis) + output hold
# ==============================================================================
fig, ax = plt.subplots(figsize=(10.4, 4.5))
ax.set_xlim(0, 100); ax.set_ylim(0, 52); ax.axis("off")

ax.text(1.2, 48.8, "(a) Stateful availability monitor with hysteresis (b_t, l_t)",
        fontsize=9.4, fontweight="bold", color="#1B365D")
ax.add_patch(FancyBboxPatch((1, 2.5), 61.5, 44.0, boxstyle="round,pad=0.3,rounding_size=1.0",
                            facecolor="#FAFBFC", edgecolor="#CBD5E1", linewidth=0.9, linestyle="--"))

box(3.5, 31.0, 16.5, 12.0, "OK", "Live visual &\nLiDAR updates\n(b_t < 3)", fc="#E8F8F0", ec=C_GRN, lw=1.4)
box(27.5, 31.0, 17.5, 12.0, "DEGRADED", "Short visual gap\n3 <= b_t < 13\nLive pose kept", fc="#FFF8E6", ec=C_YEL, lw=1.4)
box(42.5, 7.5, 18.0, 13.5, "UNAVAILABLE", "b_t >= 13 or\n10-frame max l_t < q_5\n(q_5 = 14 pts)", fc="#FDECE8", ec=C_RED, lw=1.4)

arrow(20.6, 39.2, 26.9, 39.2, "b_t >= 3", color="#8A5A00", dy=2.2)
arrow(26.9, 34.5, 20.6, 34.5, "b_t = 0", color=C_GRN, dy=-2.4)
arrow(45.5, 34.0, 52.5, 21.8, "", color=C_RED, rad=-0.22)
ax.text(53.2, 29.2, "b_t >= 13 or\nmax l < q_5", ha="center", va="center", fontsize=7.2, color=C_RED, fontweight="bold")
arrow(13.5, 30.4, 41.8, 16.0, "", color=C_RED, rad=0.16)
ax.text(28.0, 22.8, "10-frame max l_t < q_5", ha="center", va="center", fontsize=7.2, color=C_RED, fontweight="bold")
arrow(41.8, 11.2, 8.5, 30.3, "", color=C_BLUE, rad=-0.28)
ax.text(21.5, 6.8, "Hysteresis recovery (from s_{t-1} = UNAVAILABLE):\nb_t = 0 AND 10 consec. frames l_t >= q_50 (1,406.5 pts)",
        ha="center", va="center", fontsize=7.1, color=C_BLUE,
        bbox=dict(boxstyle="round,pad=0.3", fc="#EEF6FC", ec=C_BLUE, lw=0.8))

ax.text(65.2, 48.8, "(b) Decoupled output-hold interface", fontsize=9.4, fontweight="bold", color="#1B365D")
ax.add_patch(FancyBboxPatch((65, 2.5), 34, 44.0, boxstyle="round,pad=0.3,rounding_size=1.0",
                            facecolor="#FAFBFC", edgecolor="#CBD5E1", linewidth=0.9, linestyle="--"))

box(68, 33.5, 28, 10.5, "Internal ESIKF State x_t", "Unmodified filter loop\n(no reset, no covariance edit)", fc="#EEF4FB", ec=C_BLUE)
box(68, 17.5, 28, 11.0, "Publication Switch p_t", "if s_t = UNAVAILABLE & hold:\n  p_t = p_{t-1}  (frozen pose)\nelse: p_t = x_t", fc="#FFF5EB", ec=C_RED)
box(68, 4.5, 28, 8.5, "Published Pose Output p_t", "Bounds motion, not true error", fc="#F5F0FA", ec=C_PURP)

arrow(82, 33.0, 82, 29.1, "x_t", color="#333333", dx=3.2, dy=0.0)
arrow(82, 17.0, 82, 13.6, "p_t", color="#333333", dx=3.2, dy=0.0)
arrow(61.1, 15.5, 67.4, 22.0, "s_t", color=C_RED, dx=-0.5, dy=2.6)

save_fig(fig, "Figure_2_availability_hold")

# ==============================================================================
# FIGURE 3: Unified delta_rms collapse + telemetry mechanism + seq14 vs seq18
# ==============================================================================
fig = plt.figure(figsize=(9.8, 5.4))
gs = fig.add_gridspec(2, 2, width_ratios=[1.38, 1.0], height_ratios=[1.15, 0.95], hspace=0.30, wspace=0.46)
ax_top = fig.add_subplot(gs[0, 0])
ax_bot = fig.add_subplot(gs[1, 0], sharex=ax_top)
ax_r   = fig.add_subplot(gs[:, 1])

ctrl_tags = [f"h_exp14_ctrl_aa_r{i}" for i in range(1, 9)]
ctrl_dcb = [bt[t]["dc_b_mm"] for t in ctrl_tags]
ctrl_dpos = [bt[t]["dpos_med_mm"] for t in ctrl_tags]

fam_styles = {
    "trans":    ("Osc. translation", C_RED,  "o", "-"),
    "zoom":     ("Osc. radial zoom", C_BLUE, "s", "--"),
    "shear":    ("Osc. row shear",   C_GRN,  "^", "-."),
    "parallax": ("Osc. depth parallax", C_PURP, "D", ":"),
}

ax_top.axhspan(min(ctrl_dcb), max(ctrl_dcb), color=C_CTRL, alpha=0.18, label="Clean ctrl LOO band ($n=8$)")
ax_top.axhline(max(ctrl_dcb), color=C_CTRL, ls="--", lw=0.8)
ax_top.axvspan(1.7, 3.6, color=C_YEL, alpha=0.15, label="Sensitivity window (1.7-3.5 px)")

for fam, (lbl, col, mk, ls) in fam_styles.items():
    pts = sorted([r for r in ex["ladder"] if r["fam"] == fam], key=lambda x: x["delta_rms"])
    xs = [p["delta_rms"] for p in pts]
    ys = [np.mean(p["dc_b_mm"]) for p in pts]
    ylo = [np.mean(p["dc_b_mm"]) - min(p["dc_b_mm"]) for p in pts]
    yhi = [max(p["dc_b_mm"]) - np.mean(p["dc_b_mm"]) for p in pts]
    ax_top.errorbar(xs, ys, yerr=[ylo, yhi], color=col, marker=mk, ls=ls, lw=1.4, ms=5.2, capsize=2.8, label=lbl)

ax_top.set_ylabel("Subtracted body 0.5 Hz\nlock-in $|\\Delta c_{\\mathrm{body}}|$ (mm)")
ax_top.set_title("(a) Unified $\\delta_{\\mathrm{rms}}$ dose window & telemetry")
ax_top.set_ylim(0, 1.52)
ax_top.grid(True)
ax_top.legend(loc="upper center", bbox_to_anchor=(0.55, 1.01), fontsize=6.9, frameon=True, framealpha=0.94, ncol=2, columnspacing=0.9)

ax_bot.axvspan(1.7, 3.6, color=C_YEL, alpha=0.15)
ax_bot.axhspan(min(ctrl_dpos), max(ctrl_dpos), color=C_CTRL, alpha=0.16)
ax_bot2 = ax_bot.twinx()
ax_bot2.spines["top"].set_visible(False)

for fam, (lbl, col, mk, ls) in fam_styles.items():
    pts = sorted([r for r in ex["ladder"] if r["fam"] == fam], key=lambda x: x["delta_rms"])
    xs = [p["delta_rms"] for p in pts]
    dp = [np.mean(p["dpos_med_mm"]) for p in pts]
    ac = [np.mean(p["acc_med"]) for p in pts]
    ax_bot.plot(xs, dp, color=col, marker=mk, ls=ls, lw=1.3, ms=4.5)
    ax_bot2.plot(xs, ac, color=col, marker=mk, ls=":", lw=0.9, ms=3.5, alpha=0.55)

ax_bot.set_xlabel("Spatial RMS pixel displacement $\\delta_{\\mathrm{rms}}$ (px)")
ax_bot.set_ylabel("Median visual step\ndpos (mm)", color="#111111")
ax_bot2.set_ylabel("Accepted patches / frame\n(dotted, ~24 flat)", color="#555555", fontsize=8.0)
ax_bot.set_ylim(0.85, 1.55)
ax_bot2.set_ylim(15, 32)
ax_bot.grid(True)

doses = [1.5, 2.5, 3.5]
s14_med, s14_hs = 10.192, 0.1613
s18_med, s18_hs = 60.984, 11.082
s14_vals = [(10.330 - s14_med)/s14_hs, (10.437 - s14_med)/s14_hs, (10.343 - s14_med)/s14_hs]
s18_raw = [65.421, 71.022, 53.262]
s18_vals = [(v - s18_med)/s18_hs for v in s18_raw]

ax_r.axhspan(-1, 1, color=C_CTRL, alpha=0.18, label="Same-sequence null band\n($\\pm 1\\,h_s$)")
ax_r.axhline(1.0, color=C_CTRL, ls="--", lw=0.8)
ax_r.axhline(0.0, color=C_CTRL, ls=":", lw=0.7)
ax_r.plot(doses, s14_vals, "o-", color=C_BLUE, lw=1.8, ms=6.2, label="Seq. 14 ($h_s = 0.161$ mm,\n$n=3,5,1$)")
ax_r.plot(doses, s18_vals, "s--", color=C_RED, lw=1.8, ms=6.2, label="Seq. 18 ($h_s = 11.08$ mm,\n$n=1$/dose, underpowered)")
ax_r.annotate("+10.04 mm raw\n(0.91 $h_s$, inside band)", xy=(2.5, s18_vals[1]), xytext=(1.55, 0.15),
              fontsize=7.3, color=C_RED, arrowprops=dict(arrowstyle="->", color=C_RED, lw=0.9))
ax_r.text(2.45, -0.78, "69x wider $h_s$ on Seq. 18\n(scene-conditional band)", ha="center", va="center",
          fontsize=7.3, color="#333333", bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#AAAAAA", lw=0.7))
ax_r.set_xticks(doses); ax_r.set_xticklabels(["1.5%", "2.5%", "3.5%"])
ax_r.set_xlabel("Oscillating radial zoom amplitude")
ax_r.set_ylabel("Normalized global 1 s RPE shift $(\\mathrm{RPE} - \\mathrm{med}) / h_s$")
ax_r.set_title("(b) Cross-sequence scaling\n& scene-conditional $h_s$")
ax_r.set_ylim(-1.25, 2.45)
ax_r.grid(True)
ax_r.legend(loc="upper right", fontsize=7.1, frameon=True, framealpha=0.94)

save_fig(fig, "Figure_3_dose_mechanism")

# ==============================================================================
# FIGURE 4: 4-Panel Core Metrological Evidence
# ==============================================================================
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

tosc_tags = [f"h_exp14_tosc15_2_b{i}" for i in range(1, 10)]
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

# Clean crisp vector arrow (using mutation_scale in points!)
m_vec = t_by.mean()
vec_arr = FancyArrowPatch((0, 0), (m_vec.real, m_vec.imag), arrowstyle="-|>", mutation_scale=13, color=C_RED, linewidth=1.8, zorder=6)
ax.add_patch(vec_arr)

ax.text(0.03, 0.03, "Interleaved 6 vs 8: 0 overlap, exact $p=0.00033$\nRayleigh $R=0.996$ ($p=1.3\\times 10^{-4}$), coh $=0.80$ mm\n6-DoF yaw: $0.0052^\\circ$ ($R=0.995$, 98.4% absorbed)",
        transform=ax.transAxes, fontsize=6.5, bbox=dict(boxstyle="round,pad=0.25", fc="#FFF8F5", ec=C_RED, lw=0.75))
ax.set_xlim(-1.05, 1.35); ax.set_ylim(-1.18, 1.22)
ax.set_aspect("equal", adjustable="box")
ax.set_xlabel("Re($\\Delta c_y$) at 0.5 Hz (mm)")
ax.set_ylabel("Im($\\Delta c_y$) at 0.5 Hz (mm)")
ax.set_title("(c) Complex-plane phase lock (lateral Y-axis)")
ax.legend(loc="upper right", fontsize=6.1, frameon=True, framealpha=0.93)

# --- Panel (d): Empirical screening trade-off (ROC) ---
ax = axs[1, 1]
t6 = ex["tab6"]
ax.plot([0, 100], [100, 0], color="#94A3B8", ls="--", lw=1.0, label="Chance (AUROC = 0.50)")
roc_styles = [
    ("photo_z",       "Photometric score (0.40)", C_RED,  "-"),
    ("d2",            "Mahalanobis $d^2$ (0.60)", C_BLUE, "-"),
    ("dpos",          "Visual step dpos (0.57)", C_GRN,  "--"),
    ("ddpos",         "Step jitter $|\\Delta$dpos$|$ (0.57)", C_YEL, "-."),
    ("lidar_res_med", "Post-visual LiDAR (0.51)", C_PURP, ":"),
]
for m, lbl, col, ls in roc_styles:
    fpr = np.array(t6[m]["roc_fpr_c30"]) * 100.0
    far = np.array(t6[m]["roc_far_t30"]) * 100.0
    ax.plot(fpr, far, color=col, ls=ls, lw=1.45, label=lbl)

dp_c = np.array([bt[t]["dp1_mm"] for t in ctrl_tags])
dp_p = np.array([bt[t]["dp1_mm"] for t in tosc_tags])
ths = np.sort(np.unique(np.concatenate(([0.0], dp_c, dp_p, [1.0]))))
fpr_mf = [np.mean(dp_c > th)*100.0 for th in ths]
far_mf = [np.mean(dp_p <= th)*100.0 for th in ths]
auc_mf = float(np.mean([(yi > xi) + 0.5*(yi == xi) for yi in dp_p for xi in dp_c]))
ax.step(fpr_mf, far_mf, where="post", color="#111111", lw=2.1, label=f"GT-free dpos@1 Hz, 15 s ({auc_mf:.2f})")

ax.set_xlabel("Clean-control false-rejection rate FRR (%)")
ax.set_ylabel("Perturbed false-acceptance rate FAR (%)")
ax.set_title("(d) Empirical screening trade-off (FAR vs FRR)")
ax.set_xlim(-2, 102); ax.set_ylim(-2, 104)
ax.grid(True)
ax.legend(loc="lower left", fontsize=6.9, frameon=True, framealpha=0.93)

save_fig(fig, "Figure_4_evidence_4panel")

# ==============================================================================
# FIGURE 5: Sequence 15 online output hold & offline recovery-threshold sweep
# ==============================================================================
fig = plt.figure(figsize=(9.8, 4.4))
gs = fig.add_gridspec(2, 2, width_ratios=[1.32, 1.0], height_ratios=[4.2, 0.88], hspace=0.09, wspace=0.34)
ax_tr = fig.add_subplot(gs[0, 0])
ax_st = fig.add_subplot(gs[1, 0], sharex=ax_tr)
ax_sw = fig.add_subplot(gs[:, 1])

s15 = ex["seq15"]
h1 = s15["a_exp15_hold1406_r1"]
n1 = s15["a_exp15_nohold_r1"]
n2 = s15["a_exp15_nohold_r2"]

ax_tr.semilogy(h1["t_rel"], np.maximum(h1["int_norm"], 0.1), color=C_RED, ls="--", lw=1.25, alpha=0.88, label="Strict hold: internal ESIKF (85,468 m)")
ax_tr.semilogy(n1["t_rel"], np.maximum(n1["pub_norm"], 0.1), color=C_YEL, lw=1.3, alpha=0.90, label="No hold Rep. 1 (71,757 m)")
ax_tr.semilogy(n2["t_rel"], np.maximum(n2["pub_norm"], 0.1), color=C_PURP, lw=1.2, alpha=0.80, label="No hold Rep. 2 (32,343 m)")
ax_tr.semilogy(h1["t_rel"], np.maximum(h1["pub_norm"], 0.1), color=C_BLUE, lw=2.0, label="Strict hold: published (frozen 5.28 m)")

gt15 = np.loadtxt(os.path.expanduser("~/datasets/HILTI22/exp15_attic_to_upper_gallery.txt"))
cp_dists = [float(np.linalg.norm(gt15[k, 1:4] - gt15[0, 1:4])) for k in range(1, len(gt15))]
ax_tr.scatter(h1["cp_t"], cp_dists, color=C_GRN, marker="D", s=28, zorder=6, label="HILTI22 GT control points (CP2-CP9)")
ax_tr.axvline(29.34, color="#333333", ls=":", lw=1.0)
ax_tr.annotate("Hold engages\n$t=29.34$ s", xy=(29.34, 220), xytext=(50, 260),
               fontsize=7.3, color="#222222", arrowprops=dict(arrowstyle="->", color="#333333", lw=0.8))
ax_tr.text(105, 25, "Max hold CP err: 14.2 m\n(vs 69,228 m no-hold)", fontsize=7.2, color=C_GRN,
           bbox=dict(boxstyle="round,pad=0.24", fc="white", ec=C_GRN, lw=0.7))

ax_tr.set_ylabel("Displacement from start (m, log)")
ax_tr.set_title("(a) Seq. 15 output hold vs internal divergence")
ax_tr.set_ylim(0.5, 4e5)
ax_tr.set_xlim(0, 260)
ax_tr.grid(True, which="both", alpha=0.3)
ax_tr.legend(loc="upper left", fontsize=6.9, frameon=True, framealpha=0.93)
plt.setp(ax_tr.get_xticklabels(), visible=False)

sr = ex["seq15_sr"]
t_sr = np.array(sr["t"])
st_map = {"OK": 0, "DEGRADED": 1, "UNAVAILABLE": 2}
st_num = np.array([st_map.get(s, 2) for s in sr["state"]])
for k in range(len(t_sr)-1):
    col = C_GRN if st_num[k]==0 else (C_YEL if st_num[k]==1 else C_RED)
    ax_st.axvspan(t_sr[k], t_sr[k+1], color=col, alpha=0.88, lw=0)
ax_st.set_yticks([])
ax_st.set_xlabel("Sequence time $t$ (s)")
ax_st.set_ylabel("State", fontsize=8.2)
ax_st.text(14.5, 0.5, "OK", ha="center", va="center", fontsize=7.6, fontweight="bold", color="white", transform=ax_st.get_xaxis_transform())
ax_st.text(145, 0.5, "UNAVAILABLE (89% held; frozen pose)",
           ha="center", va="center", fontsize=7.8, fontweight="bold", color="white", transform=ax_st.get_xaxis_transform())

sw = ex["m12_sweep"]
mat = np.array(sw["resumed"])
thrs = np.array(sw["thrs"])
cons = np.array(sw["cons"])
ax_sw.imshow(mat, origin="lower", aspect="auto", cmap="RdYlGn_r", vmin=-0.1, vmax=1.1,
             extent=[thrs[0]-12.5, thrs[-1]+12.5, cons[0]-0.5, cons[-1]+0.5])
ax_sw.axvline(962.5, color="#111111", ls="--", lw=1.3, label="Sharp boundary (960-965 pts)")
ax_sw.scatter([1406.5], [10], color=C_BLUE, s=75, marker="*", edgecolor="white", lw=0.7, zorder=6, label="Strict hold ($q_{50}=1{,}406.5$, $n=10$)")
ax_sw.scatter([960], [10], color=C_YEL, s=50, marker="s", edgecolor="#111111", lw=0.7, zorder=6, label="Relaxed hold (960 pts, $n=10$)")
ax_sw.text(775, 12.2, "Premature\nresume\n(drifts to 50 m)", ha="center", va="center", fontsize=7.8, fontweight="bold", color="#7F1D1D")
ax_sw.text(1210, 5.5, "Stays held\n(no false\nrecovery)", ha="center", va="center", fontsize=7.8, fontweight="bold", color="#064E3B")
ax_sw.set_xlabel("Recovery LiDAR-point threshold")
ax_sw.set_ylabel("Consecutive qualifying frames")
ax_sw.set_title("(b) Offline recovery-admission boundary")
ax_sw.legend(loc="lower right", fontsize=6.8, frameon=True, framealpha=0.94)

save_fig(fig, "Figure_5_output_hold")
print("ALL 5 POLISHED FIGURES RENDERED.")
