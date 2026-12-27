import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

FIG_DIR = Path(r"c:\Users\Administrator\Desktop\antigravity\figures")
SCRATCH = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\bbb9e03f-860b-43a2-9168-248baddfcbc8\scratch")
DATA_FIG9A = SCRATCH / "fig8_fig9_data.json"
DATA_SUITE = SCRATCH / "weak_lidar_full.json"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 8.4,
    "axes.titlesize": 9.2,
    "axes.titleweight": "bold",
    "axes.labelsize": 8.3,
    "xtick.labelsize": 7.9,
    "ytick.labelsize": 7.9,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.linewidth": 0.8,
    "grid.color": "#E2E8F0",
    "grid.linewidth": 0.65,
})

# Okabe-Ito colorblind-safe palette
C_NAVY = "#1B365D"
C_VERMILION = "#D55E00"
C_AMBER = "#E69F00"
C_GREEN = "#009E73"
C_GRAY = "#4B5563"
C_LGRAY = "#E5E7EB"


def make_figure_9(data_a: dict, suite: dict):
    fig = plt.figure(figsize=(12.2, 6.7))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.12, 1.12], wspace=0.27)

    # =========================================================================
    # Panel (a): Left — Unaligned online sliding-window audit
    # =========================================================================
    gs_a = gs[0].subgridspec(2, 1, hspace=0.22)
    ax_td = fig.add_subplot(gs_a[0])
    ax_wh = fig.add_subplot(gs_a[1], sharex=ax_td)

    t0 = np.array(data_a["t0_grid"], dtype=float)

    def plot_slide(ax, key, ylabel, title_note, ylim, q95_val, note_xy, note_ha):
        c_arr = np.array(data_a["slide_ctrl"][key], dtype=float)
        t_arr = np.array(data_a["slide_tosc"][key], dtype=float)
        c_min, c_max, c_med = np.nanmin(c_arr, axis=0), np.nanmax(c_arr, axis=0), np.nanmedian(c_arr, axis=0)
        t_min, t_max, t_med = np.nanmin(t_arr, axis=0), np.nanmax(t_arr, axis=0), np.nanmedian(t_arr, axis=0)
        al_cmax = data_a["online_summary"][key]["al_cmax"]

        ax.axvspan(22.5, 37.5, color=C_AMBER, alpha=0.14, zorder=0,
                   label="$\\geq 50\\%$ overlap with [30, 45) s")
        ax.axvline(30.0, color=C_GRAY, linestyle=":", linewidth=1.0, zorder=1)
        ax.axhline(al_cmax, color=C_NAVY, linestyle="--", linewidth=1.05, zorder=2,
                   label="Aligned [30, 45) ctrl max")
        ax.axhline(q95_val, color=C_GREEN, linestyle="-.", linewidth=1.15, zorder=2,
                   label="Clean-baseline $q_{95}$ threshold")

        ax.fill_between(t0, c_min, c_max, color=C_GRAY, alpha=0.22, zorder=2,
                        label="Clean ctrl range ($n=8$)")
        ax.plot(t0, c_med, color=C_GRAY, linewidth=1.4, linestyle="-", zorder=3)
        ax.fill_between(t0, t_min, t_max, color=C_VERMILION, alpha=0.18, zorder=3)
        ax.plot(t0, t_med, color=C_VERMILION, linewidth=1.7, zorder=4,
                label="2 px trans. median ($n=9$)")

        ax.set_ylabel(ylabel, fontsize=8.1)
        ax.set_xlim(10, 55)
        ax.set_ylim(*ylim)
        ax.grid(True, alpha=0.45)
        ax.text(note_xy[0], note_xy[1], title_note, transform=ax.transAxes, ha=note_ha, va="top",
                fontsize=7.2, fontweight="bold",
                color=C_VERMILION if "0.333" in title_note else C_GREEN,
                bbox=dict(boxstyle="round,pad=0.22", fc="white", ec="#CBD5E1", lw=0.7, alpha=0.95),
                zorder=6)

    plot_slide(
        ax_td, "ddp_med",
        "$|\\Delta(\\Delta p_{\\mathrm{vis}})|$ 15 s med (mm)",
        "Time-domain collapses online\nRunMax-AUROC = 0.333 | $q_{95}$ active recall = 0/9",
        (0.10, 1.32), 0.897, (0.48, 0.96), "center"
    )
    ax_td.set_title("(a) Unaligned online sliding-window audit ($W = 15$ s, 1 s stride)", pad=44)
    ax_td.legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=2, fontsize=6.8,
                 frameon=True, facecolor="white", edgecolor="#CBD5E1", borderpad=0.28, columnspacing=0.8)
    plt.setp(ax_td.get_xticklabels(), visible=False)

    plot_slide(
        ax_wh, "dr_white",
        "$\\Delta\\theta_{\\mathrm{vis}}$ peak/med whiteness",
        "Scale-free whiteness ($q_{95} = 4.09$)\nRunMax-AUROC = 0.847 | LORO FPR = 5.4% (7/9 act.)",
        (1.0, 10.6), 4.088, (0.02, 0.96), "left"
    )
    ax_wh.set_xlabel("Sliding-window start time $t_0$ (s) for window $[t_0,\\, t_0 + 15)$ s")
    ax_wh.annotate("Aligned $t_0=30$ s", xy=(30.0, 1.35), xytext=(33.5, 1.55),
                   fontsize=7.1, color=C_GRAY, arrowprops=dict(arrowstyle="->", color=C_GRAY, lw=0.8))

    # =========================================================================
    # Panel (b): Right — Symmetric 2-panel stiffness & sparsity scaling
    # Top: Lateral 0.5 Hz bias (mm) | Bottom: 1-frame detectability (AUROC)
    # =========================================================================
    gs_b = gs[1].subgridspec(2, 1, hspace=0.22)
    ax_y = fig.add_subplot(gs_b[0])
    ax_auc = fig.add_subplot(gs_b[1], sharex=ax_y)

    cov_keys = ["nom_1x_6v8", "cov_2p5x", "cov_5x", "cov_10x"]
    sp_keys = ["nom_1x_6v8", "sp_pfn4", "sp_pfn8"]

    x_cov = np.array([suite[k]["sigma_pos_mm"] for k in cov_keys], dtype=float)
    x_sp = np.array([suite[k]["sigma_pos_mm"] for k in sp_keys], dtype=float)

    for ax in (ax_y, ax_auc):
        ax.axvspan(1.08, 1.24, color="#FEE2E2", alpha=0.52, zorder=0)
        ax.grid(True, alpha=0.45)
        ax.set_xlim(0.58, 1.22)

    # ---- Top Panel: Lateral Y 0.5 Hz lock-in bias (mm) ----
    y_cov = np.array([suite[k]["coh_y_mm"] for k in cov_keys], dtype=float)
    y_sp = np.array([suite[k]["coh_y_mm"] for k in sp_keys], dtype=float)

    y_cov_lo = np.maximum(0.0, y_cov - np.array([min(suite[k]["y_pert"]) for k in cov_keys]))
    y_cov_hi = np.maximum(0.0, np.array([max(suite[k]["y_pert"]) for k in cov_keys]) - y_cov)
    y_sp_lo = np.maximum(0.0, y_sp - np.array([min(suite[k]["y_pert"]) for k in sp_keys]))
    y_sp_hi = np.maximum(0.0, np.array([max(suite[k]["y_pert"]) for k in sp_keys]) - y_sp)

    clean_pts = sorted([(suite[k]["sigma_pos_mm"], max(suite[k]["y_ctrl"])) for k in set(cov_keys + sp_keys)])
    cx = [0.58] + [p[0] for p in clean_pts] + [1.22]
    cy = [clean_pts[0][1]] + [p[1] for p in clean_pts] + [clean_pts[-1][1]]
    ax_y.fill_between(cx, 0.0, cy, color=C_GRAY, alpha=0.14, zorder=1)
    ax_y.plot([p[0] for p in clean_pts], [p[1] for p in clean_pts],
              color=C_GRAY, linestyle=":", linewidth=1.1, zorder=2, label="Clean baseline floor")

    ax_y.errorbar(x_cov, y_cov, yerr=[y_cov_lo, y_cov_hi], fmt="none",
                  ecolor=C_VERMILION, elinewidth=1.1, capsize=2.8, capthick=1.0, alpha=0.55, zorder=4)
    ax_y.errorbar(x_sp[1:], y_sp[1:], yerr=[y_sp_lo[1:], y_sp_hi[1:]], fmt="none",
                  ecolor=C_GREEN, elinewidth=1.1, capsize=2.8, capthick=1.0, alpha=0.60, zorder=4)

    ax_y.plot(x_cov, y_cov, "-o", color=C_VERMILION, linewidth=2.1, markersize=6.4,
              markeredgecolor="white", markeredgewidth=0.8, zorder=5,
              label="LiDAR noise relaxation (1×–10×)")
    ax_y.plot(x_sp, y_sp, "--s", color=C_GREEN, linewidth=2.0, markersize=6.0,
              markeredgecolor="white", markeredgewidth=0.8, zorder=5,
              label="Point-cloud thinning (25%, 12.5% pts)")

    ax_y.annotate("1×", (x_cov[0], max(suite["nom_1x_6v8"]["y_pert"])), xytext=(0, 5),
                  textcoords="offset points", ha="center", va="bottom",
                  fontsize=7.6, fontweight="bold", color=C_VERMILION)
    ax_y.annotate("2.5×", (x_cov[1], max(suite["cov_2p5x"]["y_pert"])), xytext=(-2, 5),
                  textcoords="offset points", ha="center", va="bottom",
                  fontsize=7.6, fontweight="bold", color=C_VERMILION)
    ax_y.annotate("5×", (x_cov[2], max(suite["cov_5x"]["y_pert"])), xytext=(-2, 5),
                  textcoords="offset points", ha="center", va="bottom",
                  fontsize=7.6, fontweight="bold", color=C_VERMILION)
    ax_y.annotate("10×", (x_cov[3], y_cov[3]), xytext=(-18, 3),
                  textcoords="offset points", ha="center", va="bottom",
                  fontsize=7.6, fontweight="bold", color=C_VERMILION)

    ax_y.annotate("25% pts", (x_sp[1], min(suite["sp_pfn4"]["y_pert"])), xytext=(-4, -5),
                  textcoords="offset points", ha="center", va="top",
                  fontsize=7.4, fontweight="bold", color="#007354")
    ax_y.annotate("12.5% pts", (x_sp[2], min(suite["sp_pfn8"]["y_pert"])), xytext=(4, -5),
                  textcoords="offset points", ha="center", va="top",
                  fontsize=7.4, fontweight="bold", color="#007354")

    ax_y.text(1.15, 4.86, "APE drift\nonset (10×)", ha="center", va="top",
              fontsize=7.1, color="#991B1B", fontweight="bold")

    ax_y.set_ylabel("Lateral Y 0.5 Hz lock-in (mm)", fontsize=8.1)
    ax_y.set_ylim(0.0, 5.05)
    ax_y.set_yticks([0, 1, 2, 3, 4, 5])
    ax_y.set_title("(b) Cross-modal stiffness & point-sparsity scaling", pad=44)
    ax_y.legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=2, fontsize=6.8,
                frameon=True, facecolor="white", edgecolor="#CBD5E1", borderpad=0.28, columnspacing=0.8)
    plt.setp(ax_y.get_xticklabels(), visible=False)

    # ---- Bottom Panel: 7-monitor single-frame AUROC ----
    ax_auc.axhspan(0.40, 0.60, color=C_LGRAY, alpha=0.62, zorder=1)
    ax_auc.axhline(0.50, color=C_GRAY, linestyle="--", linewidth=1.0, zorder=2)
    ax_auc.text(1.205, 0.508, "Chance (0.5)", fontsize=6.9, color=C_GRAY, ha="right", va="bottom")

    def auc_stats(keys):
        meds, mins, maxs = [], [], []
        for k in keys:
            vals = list(suite[k]["f1_auroc"].values())
            meds.append(float(np.median(vals)))
            mins.append(float(np.min(vals)))
            maxs.append(float(np.max(vals)))
        meds = np.array(meds)
        return meds, meds - np.array(mins), np.array(maxs) - meds

    c_med, c_lo, c_hi = auc_stats(cov_keys)
    s_med, s_lo, s_hi = auc_stats(sp_keys)

    ax_auc.errorbar(x_cov, c_med, yerr=[c_lo, c_hi], fmt="none",
                    ecolor=C_VERMILION, elinewidth=1.25, capsize=3.0, capthick=1.05, alpha=0.68, zorder=4)
    ax_auc.errorbar(x_sp[1:], s_med[1:], yerr=[s_lo[1:], s_hi[1:]], fmt="none",
                    ecolor=C_GREEN, elinewidth=1.25, capsize=3.0, capthick=1.05, alpha=0.72, zorder=4)

    ax_auc.plot(x_cov, c_med, "-o", color=C_VERMILION, linewidth=2.0, markersize=6.0,
                markeredgecolor="white", markeredgewidth=0.8, zorder=5)
    ax_auc.plot(x_sp, s_med, "--s", color=C_GREEN, linewidth=1.9, markersize=5.7,
                markeredgecolor="white", markeredgewidth=0.8, zorder=5)

    ax_auc.text(
        0.025, 0.95,
        "7-monitor median stays near chance (bars: min–max)\n"
        "Peak Mahalanobis $d^2 = 54\\text{–}109 \\ll 700$ rejection gate",
        transform=ax_auc.transAxes, ha="left", va="top",
        fontsize=7.1, fontweight="bold", color=C_NAVY,
        bbox=dict(boxstyle="round,pad=0.23", fc="white", ec="#CBD5E1", lw=0.7, alpha=0.95),
        zorder=6
    )

    ax_auc.set_ylabel("Single-frame AUROC (7 monitors)", fontsize=8.1)
    ax_auc.set_ylim(0.28, 1.00)
    ax_auc.set_yticks([0.3, 0.5, 0.7, 0.9])
    ax_auc.set_xlabel("Post-LiDAR position prior $\\sigma_{\\mathrm{pos}}$ (mm)")

    stem = "Figure_8_online_and_lidar_ablation"
    fig.savefig(FIG_DIR / f"{stem}.png", dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(FIG_DIR / f"{stem}.pdf", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"[Saved] {FIG_DIR / stem}.png & .pdf")


if __name__ == "__main__":
    data_a = json.loads(DATA_FIG9A.read_text(encoding="utf-8-sig"))
    suite = json.loads(DATA_SUITE.read_text(encoding="utf-8-sig"))
    make_figure_9(data_a, suite)
