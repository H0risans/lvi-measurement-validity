from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D

SCRATCH = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\bbb9e03f-860b-43a2-9168-248baddfcbc8\scratch")

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 8.5,
    "axes.titlesize": 9.3,
    "axes.titleweight": "bold",
    "axes.labelsize": 8.4,
    "xtick.labelsize": 8.0,
    "ytick.labelsize": 8.1,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.linewidth": 0.8,
    "grid.color": "#E2E8F0",
    "grid.linewidth": 0.65,
})

# Okabe-Ito colorblind-safe palette
C_BLUE = "#0072B2"
C_NAVY = "#1B365D"
C_VERMILION = "#D55E00"
C_GREEN = "#009E73"
C_GRAY = "#4B5563"
C_LGRAY = "#E5E7EB"


def make_figure_8_optB():
    fig = plt.figure(figsize=(12.5, 6.5))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.25, 1.03], wspace=0.28)

    # =========================================================================
    # Panel (a): Left — Top: 1-frame AUROC; Bottom: Airy green 7x7 AUROC heatmap
    # =========================================================================
    gs_left = gs[0].subgridspec(2, 1, height_ratios=[0.90, 1.32], hspace=0.46)
    ax_mem = fig.add_subplot(gs_left[0])
    ax_hm = fig.add_subplot(gs_left[1])

    mem_labels = [
        "$z_{\\mathrm{photo}}$ (1-frame)",
        "$r_{\\mathrm{LiDAR}}$ (1-frame)",
        "$\\Delta\\theta_{\\mathrm{vis}}$ (1-frame)",
        "$|\\Delta(\\Delta\\theta_{\\mathrm{vis}})|$ (lag-1)",
        "$\\Delta p_{\\mathrm{vis}}$ (1-frame)",
        "$|\\Delta(\\Delta p_{\\mathrm{vis}})|$ (lag-1)",
        "Mahalanobis $d^2$ (1-frame)",
    ]
    mem_9v8 = [0.403, 0.511, 0.543, 0.544, 0.566, 0.569, 0.598]
    mem_6v8 = [0.396, 0.505, 0.536, 0.541, 0.559, 0.568, 0.588]
    y_m = np.arange(len(mem_labels))

    ax_mem.axvspan(0.40, 0.60, color=C_LGRAY, alpha=0.60, zorder=0,
                   label="Near-chance ($|\\mathrm{AUROC}-0.5| \\leq 0.10$)")
    ax_mem.axvline(0.50, color=C_GRAY, linestyle="--", linewidth=0.95, zorder=1)
    bar_cols = [C_VERMILION if v < 0.45 else C_BLUE for v in mem_9v8]
    ax_mem.barh(y_m, [v - 0.5 for v in mem_9v8], left=0.5, height=0.58,
                color=bar_cols, alpha=0.82, edgecolor="white", zorder=2)
    ax_mem.scatter(mem_6v8, y_m, marker="d", s=26, facecolor="white", edgecolor="#111111",
                   linewidth=0.9, zorder=4, label="Interleaved 6 vs 8")
    for idx, v in enumerate(mem_9v8):
        if v < 0.5:
            ax_mem.text(v - 0.016, idx, f"{v:.3f}", va="center", ha="right",
                        fontsize=7.8, color=C_VERMILION, fontweight="bold")
        else:
            ax_mem.text(v + 0.014, idx, f"{v:.3f}", va="center", ha="left",
                        fontsize=7.8, color="#222222")

    ax_mem.set_yticks(y_m)
    ax_mem.set_yticklabels(mem_labels, fontsize=8.1)
    ax_mem.invert_yaxis()
    ax_mem.set_xlim(0.28, 1.02)
    ax_mem.set_xlabel("Frame-level AUROC (2 px trans. vs clean controls)")
    ax_mem.set_title("(a) Memoryless 1-frame (top) vs 15 s run-level AUROC (bottom)", pad=10)
    ax_mem.grid(True, axis="x", alpha=0.5)
    ax_mem.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="#CBD5E1",
                  fontsize=7.3, borderpad=0.3)

    hm_rows = [
        "$|\\Delta(\\Delta p_{\\mathrm{vis}})|$ 15 s med (time)",
        "$\\Delta\\theta_{\\mathrm{vis}}$ 15 s p95 (time)",
        "Mahalanobis $d^2$ 15 s p95 (time)",
        "$\\Delta p_{\\mathrm{vis}}$ @ 1 Hz (known $2f_0$)",
        "$\\Delta p_{\\mathrm{vis}}$ blind 0.2–4.5 Hz",
        "$\\Delta\\theta_{\\mathrm{vis}}$ blind 0.2–4.5 Hz",
        "$\\Delta\\theta_{\\mathrm{vis}}$ peak/med (scale-free)",
    ]
    hm_cols = ["2 px\n(9v8)", "Interl.\n(6v8)", "2.5%\nZoom", "6 px\nShear", "3 px\nPar.", "vs 43\nnulls", "Online\nRunMax"]
    mat = np.array([
        [0.986, 0.979, 1.000, 0.958, 0.917, 0.966, 0.333],
        [1.000, 1.000, 1.000, 0.917, 1.000, 0.956, 0.500],
        [1.000, 1.000, 0.875, 0.750, 1.000, 0.881, 0.361],
        [0.917, 0.875, 0.825, 0.958, 1.000, 0.881, 0.708],
        [0.764, 0.729, 0.975, 0.833, 0.792, 0.765, 0.542],
        [0.931, 0.917, 0.950, 0.917, 0.917, 0.884, 0.694],
        [0.889, 0.917, 0.975, 1.000, 1.000, 0.736, 0.847],
    ], dtype=float)

    airy_green = LinearSegmentedColormap.from_list(
        "airy_green",
        [(0.00, "#F4F6F5"), (0.32, "#EDF5F0"), (0.54, "#D4EFE0"),
         (0.75, "#9FDCC0"), (0.90, "#68C499"), (1.00, "#43AF7E")],
    )

    im = ax_hm.imshow(mat, cmap=airy_green, vmin=0.35, vmax=1.00, aspect="auto")
    ax_hm.grid(False)
    ax_hm.set_xticks(np.arange(-0.5, len(hm_cols), 1), minor=True)
    ax_hm.set_yticks(np.arange(-0.5, len(hm_rows), 1), minor=True)
    ax_hm.grid(which="minor", color="white", linestyle="-", linewidth=1.8, zorder=3)
    ax_hm.tick_params(which="minor", bottom=False, left=False)

    for sp in ax_hm.spines.values():
        sp.set_visible(True)
        sp.set_color("#CBD5E1")
        sp.set_linewidth(0.8)

    ax_hm.axhline(2.5, color="#475569", linewidth=1.45, zorder=4)
    ax_hm.axvline(5.5, color="#475569", linewidth=1.45, zorder=4)
    ax_hm.add_patch(Rectangle((5.53, 5.53), 0.94, 0.94, fill=False,
                              edgecolor="#0F6B43", linewidth=1.85, zorder=5))

    for r_i in range(mat.shape[0]):
        for c_i in range(mat.shape[1]):
            val = mat[r_i, c_i]
            txt = f"{val:.3f}"
            if val <= 0.55:
                txt_col, fw = "#64748B", "normal"
            elif r_i == 6 and c_i == 6:
                txt_col, fw = "#063D25", "bold"
            else:
                txt_col = "#0B2E20"
                fw = "bold" if val >= 0.85 else "normal"
            ax_hm.text(c_i, r_i, txt, ha="center", va="center",
                       fontsize=7.55, color=txt_col, fontweight=fw, zorder=6)

    ax_hm.set_xticks(np.arange(len(hm_cols)))
    ax_hm.set_xticklabels(hm_cols, fontsize=7.6)
    ax_hm.set_yticks(np.arange(len(hm_rows)))
    ax_hm.set_yticklabels(hm_rows, fontsize=7.9)
    ax_hm.set_xlabel("Run-level AUROC across aligned [30, 45) s cohorts and online windows",
                     fontsize=8.0, labelpad=5)

    ax_hm.text(2.5, 1.045, "Aligned [30, 45) s windows", transform=ax_hm.get_xaxis_transform(),
               ha="center", va="bottom", fontsize=7.6, fontweight="bold", color="#334155")
    ax_hm.text(6.0, 1.045, "Unaligned", transform=ax_hm.get_xaxis_transform(),
               ha="center", va="bottom", fontsize=7.6, fontweight="bold", color="#0F6B43")

    cbar = fig.colorbar(im, ax=ax_hm, fraction=0.030, pad=0.022, aspect=18)
    cbar.set_ticks([0.4, 0.6, 0.8, 1.0])
    cbar.ax.tick_params(labelsize=7.3, length=2.5, width=0.6)
    cbar.outline.set_edgecolor("#CBD5E1")
    cbar.outline.set_linewidth(0.7)
    cbar.set_label("AUROC", fontsize=7.6, labelpad=3)

    # =========================================================================
    # Panel (b): Right — Unified single-axis normalized fold-change forest plot
    # All 4 metrics normalized to Clean baseline median = 1.0x on ONE shared axis!
    # =========================================================================
    ax_b = fig.add_subplot(gs[1])

    ctrl_d1 = dict(
        placebo=[5.05, 4.75, 4.85, 4.68],
        ape=[26.11, 21.22, 23.14, 19.26],
        spec=[0.049, 0.056, 0.062, 0.135],
        lock_y=[0.140, 0.107, 0.036, 0.072],
    )
    ctrl_d2 = dict(
        placebo=[4.90, 4.83, 5.02, 4.98],
        ape=[25.50, 24.69, 23.24, 20.96],
        spec=[0.075, 0.085, 0.008, 0.009],
        lock_y=[0.156, 0.095, 0.023, 0.050],
    )
    trans_d1 = dict(
        placebo=[5.26, 5.08],
        ape=[21.68, 23.24],
        spec=[0.262, 0.165],
        lock_y=[0.916, 0.745],
    )
    trans_d2 = dict(
        placebo=[4.99, 4.64, 4.96, 4.73],
        ape=[21.62, 21.51, 22.23, 24.63],
        spec=[0.291, 0.141, 0.323, 0.015],
        lock_y=[0.663, 0.621, 0.993, 0.668],
    )

    rows_cfg = [
        ("placebo", "Placebo RPE\n[20, 30) s\n(clean: 4.9 mm)", "$1.02\\times$ ($p = 0.26$, null)", False),
        ("ape", "Active APE\n[30, 45) s\n(clean: 23.2 mm)", "$0.95\\times$ ($p = 0.69$, null)", False),
        ("spec", "GT-free $\\Delta p_{\\mathrm{vis}}$\n@ 1.0 Hz\n(clean: 0.06 mm)", "$3.6\\times$ ($p = 0.006$)", True),
        ("lock_y", "Body Y lock-in\n@ 0.5 Hz\n(clean: 0.08 mm)", "6/6 zero overlap\n($p = 3.3 \\times 10^{-4}$)", True),
    ]

    # Reference 1x clean median line + subtle gray clean-scatter band
    ax_b.axvline(1.0, color=C_GRAY, linestyle="--", linewidth=1.1, zorder=1)
    ax_b.axvspan(0.75, 1.25, color=C_LGRAY, alpha=0.45, zorder=0)

    # Divider between Null controls (rows 0, 1) and Lock-in signals (rows 2, 3)
    ax_b.axhline(1.5, color="#94A3B8", linestyle="-", linewidth=1.0, zorder=1)
    ax_b.text(12.6, 1.40, "▲ Null & drift controls", fontsize=7.1, color=C_GRAY,
              fontweight="bold", ha="right", va="bottom")
    ax_b.text(12.6, 1.60, "▼ Phase-locked signals", fontsize=7.1, color=C_VERMILION,
              fontweight="bold", ha="right", va="top")

    y_positions = np.arange(len(rows_cfg))

    for y_idx, (key, y_lbl, stat_lbl, is_pos) in enumerate(rows_cfg):
        c_d1 = np.array(ctrl_d1[key], dtype=float)
        c_d2 = np.array(ctrl_d2[key], dtype=float)
        t_d1 = np.array(trans_d1[key], dtype=float)
        t_d2 = np.array(trans_d2[key], dtype=float)

        c_all = np.concatenate([c_d1, c_d2])
        t_all = np.concatenate([t_d1, t_d2])
        c_med = float(np.median(c_all))

        cf_all = c_all / c_med
        tf_all = t_all / c_med
        cf_d1, cf_d2 = c_d1 / c_med, c_d2 / c_med
        tf_d1, tf_d2 = t_d1 / c_med, t_d2 / c_med

        yc = y_idx - 0.15
        yt = y_idx + 0.15

        # Zero-overlap pale green highlight on row 3 (lock_y)
        if key == "lock_y":
            gap_lo, gap_hi = float(np.max(cf_all)), float(np.min(tf_all))
            ax_b.add_patch(Rectangle((gap_lo, y_idx - 0.36), gap_hi - gap_lo, 0.72,
                                     facecolor="#E8F6EF", edgecolor=C_GREEN,
                                     linestyle=":", linewidth=0.9, zorder=1))
            ax_b.annotate("", xy=(gap_hi - 0.08, y_idx), xytext=(gap_lo + 0.08, y_idx),
                          arrowprops=dict(arrowstyle="<->", color=C_GREEN, lw=1.3))
            ax_b.text((gap_lo + gap_hi) / 2.0, y_idx - 0.03, "4.0× min gap",
                      ha="center", va="bottom", fontsize=7.0, fontweight="bold", color="#065F46")

        # Clean control track (Day 1 = filled gray circle, Day 2 = hollow gray circle)
        ax_b.plot([np.min(cf_all), np.max(cf_all)], [yc, yc], color=C_GRAY, lw=1.8, alpha=0.40, zorder=2)
        ax_b.scatter(cf_d1, np.full(len(cf_d1), yc), marker="o", s=38,
                     facecolor=C_GRAY, edgecolor="white", linewidth=0.7, zorder=4)
        ax_b.scatter(cf_d2, np.full(len(cf_d2), yc), marker="o", s=36,
                     facecolor="white", edgecolor=C_GRAY, linewidth=1.25, zorder=4)

        # 2 px translation track (Day 1 = filled orange circle, Day 2 = hollow orange circle)
        ax_b.plot([np.min(tf_all), np.max(tf_all)], [yt, yt], color=C_VERMILION, lw=2.0, alpha=0.45, zorder=2)
        ax_b.scatter(tf_d1, np.full(len(tf_d1), yt), marker="o", s=42,
                     facecolor=C_VERMILION, edgecolor="white", linewidth=0.7, zorder=5)
        ax_b.scatter(tf_d2, np.full(len(tf_d2), yt), marker="o", s=40,
                     facecolor="white", edgecolor=C_VERMILION, linewidth=1.35, zorder=5)

        # Bold group median diamond on 2 px track
        t_med_fold = float(np.median(tf_all))
        ax_b.scatter([t_med_fold], [yt], marker="D", s=46,
                     facecolor=C_VERMILION, edgecolor="#7C2D12", linewidth=0.9, zorder=6)

        # Crisp annotation text positioned cleanly to the right of each row
        if key in ("placebo", "ape"):
            ax_b.text(1.75, y_idx + 0.03, stat_lbl, va="center", ha="left",
                      fontsize=7.5, color=C_GRAY, fontweight="normal")
        elif key == "spec":
            ax_b.text(float(np.max(tf_all)) + 0.35, yt, stat_lbl, va="center", ha="left",
                      fontsize=7.5, color=C_VERMILION, fontweight="bold")
        elif key == "lock_y":
            ax_b.text(9.65, y_idx - 0.26, "8.5× med | 6/6 zero overlap\n($p = 3.3 \\times 10^{-4}$)",
                      va="center", ha="center",
                      fontsize=7.2, color=C_VERMILION, fontweight="bold",
                      bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#CBD5E1", lw=0.65, alpha=0.95))

    ax_b.set_yticks(y_positions)
    ax_b.set_yticklabels([r[1] for r in rows_cfg], fontsize=7.9)
    ax_b.invert_yaxis()
    ax_b.set_xlim(-0.2, 12.9)
    ax_b.set_xticks([0, 1, 2, 4, 6, 8, 10, 12])
    ax_b.set_xticklabels(["0", "1×", "2×", "4×", "6×", "8×", "10×", "12×"])
    ax_b.set_xlabel("Response relative to clean baseline median (1× = no change)")
    ax_b.set_title("(b) Two-day interleaved replication (14 runs)", pad=10)
    ax_b.grid(True, axis="x", alpha=0.45)

    leg_elems = [
        Line2D([0], [0], marker="o", color=C_GRAY, lw=1.5, markerfacecolor=C_GRAY,
               markeredgecolor="white", markersize=6.2, label="Clean control ($n = 8$)"),
        Line2D([0], [0], marker="D", color=C_VERMILION, lw=1.6, markerfacecolor=C_VERMILION,
               markeredgecolor="#7C2D12", markersize=5.6, label="2 px warp ($n = 6$, ◆ med)"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor="#374151",
               markeredgecolor="white", markersize=5.8, label="Day 1 (filled)"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor="white",
               markeredgecolor="#374151", markeredgewidth=1.25, markersize=5.8, label="Day 2 (open)"),
    ]
    ax_b.legend(handles=leg_elems, loc="upper right", ncol=1, frameon=True,
                facecolor="white", edgecolor="#CBD5E1", fontsize=7.1,
                handlelength=1.5, handletextpad=0.45, borderpad=0.3)

    fig_dir = Path(r"c:\Users\Administrator\Desktop\antigravity\figures")
    stem = "Figure_7_spectral_and_interleaved"
    fig.savefig(fig_dir / f"{stem}.png", dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(fig_dir / f"{stem}.pdf", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"[Saved] {fig_dir / stem}.png & .pdf")


if __name__ == "__main__":
    make_figure_8_optB()
