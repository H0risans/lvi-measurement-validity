from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SCRATCH = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\bbb9e03f-860b-43a2-9168-248baddfcbc8\scratch")

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 8.6,
    "axes.titlesize": 9.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 8.5,
    "xtick.labelsize": 8.1,
    "ytick.labelsize": 8.1,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.linewidth": 0.85,
    "grid.color": "#E2E8F0",
    "grid.linewidth": 0.65,
    "pdf.fonttype": 42,
})

# Okabe-Ito colorblind-safe palette
C_CTRL = "#4B5563"
C_BLUE = "#0072B2"
C_RED = "#D55E00"
C_GRN = "#009E73"
C_PURP = "#CC79A7"
C_YEL = "#E69F00"
C_NAVY = "#1B365D"


def make_figure_6_optA():
    fig = plt.figure(figsize=(10.4, 5.5))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.32, 1.0], wspace=0.30)

    # Exact vector-verified dose-ladder coordinates from Figure_3_dose_mechanism.pdf
    ladder = {
        "trans": {
            "label": "Osc. translation (1–6 px)",
            "color": C_RED, "marker": "o", "ls": "-",
            "x": [1.000, 2.000, 4.000, 6.000],
            "dp": [1.2469, 1.3846, 1.2238, 1.1903],
            "ac": [24.6667, 23.6111, 22.5000, 21.0000],
        },
        "zoom": {
            "label": "Osc. radial zoom (0.8–3.5%)",
            "color": C_BLUE, "marker": "s", "ls": "--",
            "x": [2.062, 3.840, 6.337, 8.786],
            "dp": [1.1999, 1.2788, 1.3199, 1.1861],
            "ac": [23.8333, 24.5000, 24.5000, 24.0000],
        },
        "shear": {
            "label": "Osc. row shear (3–10 px)",
            "color": C_GRN, "marker": "^", "ls": "-.",
            "x": [1.735, 3.471, 5.784],
            "dp": [1.0496, 1.3130, 1.2474],
            "ac": [24.0000, 24.8333, 25.0000],
        },
        "parallax": {
            "label": "Osc. depth parallax (3–10 px)",
            "color": C_PURP, "marker": "D", "ls": ":",
            "x": [1.987, 3.974, 6.623],
            "dp": [1.2421, 1.1520, 1.1315],
            "ac": [24.3333, 23.1667, 24.5000],
        },
    }
    ctrl_dp_min, ctrl_dp_max = 0.9003, 1.4792

    # =========================================================================
    # Panel (a): Left — 2 stacked internal mechanism subplots (zero overlap!)
    # Top: Median per-frame visual update step \Delta p_vis (mm)
    # Bottom: Accepted image patches / frame (~24 flat)
    # =========================================================================
    gs_a = gs[0].subgridspec(2, 1, height_ratios=[1.08, 0.95], hspace=0.22)
    ax_dp = fig.add_subplot(gs_a[0])
    ax_ac = fig.add_subplot(gs_a[1], sharex=ax_dp)

    for idx_ax, ax in enumerate((ax_dp, ax_ac)):
        ax.axvspan(1.7, 3.6, color=C_YEL, alpha=0.17, zorder=0,
                   label="Sub-capture window (1.7–3.5 px)" if idx_ax == 0 else None)
        ax.grid(True, alpha=0.45)
        ax.set_xlim(0.55, 9.25)
        ax.set_xticks([1, 2, 3, 4, 5, 6, 7, 8, 9])

    # Top: Visual step magnitude \Delta p_vis (mm)
    ax_dp.axhspan(ctrl_dp_min, ctrl_dp_max, color=C_CTRL, alpha=0.09, zorder=0,
                  label="Clean baseline range ($n = 8$)")
    ax_dp.axhline(ctrl_dp_max, color=C_CTRL, linestyle="--", linewidth=0.85, alpha=0.65, zorder=1)
    ax_dp.axhline(ctrl_dp_min, color=C_CTRL, linestyle="--", linewidth=0.85, alpha=0.65, zorder=1)

    for fam_cfg in ladder.values():
        ax_dp.plot(fam_cfg["x"], fam_cfg["dp"], color=fam_cfg["color"],
                   marker=fam_cfg["marker"], linestyle=fam_cfg["ls"],
                   linewidth=1.8, markersize=5.6, markeredgecolor="white",
                   markeredgewidth=0.65, zorder=4, label=fam_cfg["label"])

    ax_dp.text(9.08, 1.495, "Clean upper bound (1.48 mm)",
               ha="right", va="bottom", fontsize=6.9, color=C_CTRL)

    ax_dp.set_ylabel("Median visual step\n$\\Delta p_{\\mathrm{vis}}$ (mm)")
    ax_dp.set_ylim(0.86, 1.58)
    ax_dp.set_yticks([0.9, 1.1, 1.3, 1.5])
    ax_dp.set_title("(a) Sub-capture update window & patch-count invariance", pad=54)
    ax_dp.legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=2, fontsize=6.85,
                 frameon=True, facecolor="white", edgecolor="#CBD5E1",
                 borderpad=0.28, columnspacing=0.85)
    plt.setp(ax_dp.get_xticklabels(), visible=False)

    # Bottom: Matched patches / frame
    ax_ac.axhspan(22.5, 25.5, color=C_CTRL, alpha=0.10, zorder=0)
    ax_ac.axhline(24.0, color=C_CTRL, linestyle="--", linewidth=0.95, alpha=0.8, zorder=1)
    ax_ac.text(9.08, 25.85, "Clean nominal (~24 patches / frame)", ha="right", va="bottom",
               fontsize=6.9, color=C_CTRL)

    for fam_cfg in ladder.values():
        ax_ac.plot(fam_cfg["x"], fam_cfg["ac"], color=fam_cfg["color"],
                   marker=fam_cfg["marker"], linestyle=fam_cfg["ls"],
                   linewidth=1.75, markersize=5.4, markeredgecolor="white",
                   markeredgewidth=0.65, zorder=4)

    ax_ac.set_ylabel("Matched patches\nper frame")
    ax_ac.set_ylim(18.5, 27.8)
    ax_ac.set_yticks([20, 22, 24, 26])
    ax_ac.set_xlabel("Spatial RMS pixel displacement $\\delta_{\\mathrm{rms}}$ (px)")

    # =========================================================================
    # Panel (b): Right — Cross-sequence scaling & scene-conditional h_s
    # =========================================================================
    ax_r = fig.add_subplot(gs[1])

    doses = [1.5, 2.5, 3.5]
    s14_med, s14_hs = 10.192, 0.1613
    s18_med, s18_hs = 60.984, 11.082
    s14_vals = [(10.330 - s14_med) / s14_hs, (10.437 - s14_med) / s14_hs, (10.343 - s14_med) / s14_hs]
    s18_raw = [65.421, 71.022, 53.262]
    s18_vals = [(v - s18_med) / s18_hs for v in s18_raw]

    ax_r.axhspan(-1, 1, color=C_CTRL, alpha=0.14, zorder=0,
                 label="Same-sequence null band ($\\pm 1\\,h_s$)")
    ax_r.axhline(1.0, color=C_CTRL, ls="--", lw=0.9, zorder=1)
    ax_r.axhline(-1.0, color=C_CTRL, ls="--", lw=0.9, alpha=0.5, zorder=1)
    ax_r.axhline(0.0, color=C_CTRL, ls=":", lw=0.8, zorder=1)

    ax_r.plot(doses, s14_vals, "o-", color=C_BLUE, lw=2.0, ms=6.6,
              markeredgecolor="white", markeredgewidth=0.8, zorder=4,
              label="Seq. 14 ($h_s = 0.16$ mm, $n = 3, 5, 1$)")
    ax_r.plot(doses, s18_vals, "s--", color=C_RED, lw=2.0, ms=6.4,
              markeredgecolor="white", markeredgewidth=0.8, zorder=4,
              label="Seq. 18 ($h_s = 11.1$ mm, $n = 1$/dose)")

    ax_r.annotate("+10.0 mm raw shift\n($0.91\\,h_s$, inside null band)",
                  xy=(2.5, s18_vals[1]), xytext=(1.55, 0.16),
                  fontsize=7.3, fontweight="bold", color=C_RED,
                  arrowprops=dict(arrowstyle="->", color=C_RED, lw=1.1))
    ax_r.text(2.45, -0.76, "69× wider $h_s$ on Seq. 18\n(scene-conditional baseline)",
              ha="center", va="center", fontsize=7.3, fontweight="bold", color="#334155",
              bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#CBD5E1", lw=0.75, alpha=0.95))

    ax_r.set_xticks(doses)
    ax_r.set_xticklabels(["1.5%", "2.5%", "3.5%"])
    ax_r.set_xlim(1.32, 3.68)
    ax_r.set_ylim(-1.22, 2.15)
    ax_r.set_xlabel("Oscillating radial zoom amplitude")
    ax_r.set_ylabel("Normalized global 1 s RPE shift $(\\mathrm{RPE} - \\mathrm{med}) / h_s$")
    ax_r.set_title("(b) Cross-sequence scaling & scene-conditional $h_s$", pad=54)
    ax_r.grid(True, alpha=0.45)
    ax_r.legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=1, fontsize=6.9,
                frameon=True, facecolor="white", edgecolor="#CBD5E1", borderpad=0.28)

    fig_dir = Path(r"c:\Users\Administrator\Desktop\antigravity\figures")
    stem = "Figure_3_dose_mechanism"
    fig.savefig(fig_dir / f"{stem}.png", dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(fig_dir / f"{stem}.pdf", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"[Saved] {fig_dir / stem}.png & .pdf")


if __name__ == "__main__":
    make_figure_6_optA()
