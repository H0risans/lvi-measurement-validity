"""Minimal-text two-tier system block diagram for Figure 3 (v4):
Stripped of prose subtitles/commentary so only crisp block headers, state pills,
and mathematical signals remain.
"""

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle

SCRATCH = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\bbb9e03f-860b-43a2-9168-248baddfcbc8\scratch")

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 8.6,
    "savefig.dpi": 300,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "mathtext.fontset": "dejavusans",
})

C_BLUE = "#0072B2"
C_RED  = "#D55E00"
C_GRN  = "#009E73"
C_PURP = "#CC79A7"
C_YEL  = "#E69F00"
C_DARK = "#1E293B"
C_SLAT = "#475569"


def draw_rbox(ax, x, y, w, h, fc="#FFFFFF", ec=C_DARK, lw=1.1, ls="-", r=0.9, zorder=2):
    p = FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0.22,rounding_size={r}",
        facecolor=fc, edgecolor=ec, linewidth=lw, linestyle=ls, zorder=zorder,
    )
    ax.add_patch(p)
    return p


def draw_ortho_arrow(ax, pts, color=C_DARK, lw=1.4, ms=11, ls="-", zorder=4):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    if len(pts) > 2:
        ax.plot(xs[:-1], ys[:-1], color=color, lw=lw, ls=ls,
                solid_capstyle="round", solid_joinstyle="round", zorder=zorder)
    arr = FancyArrowPatch(
        pts[-2], pts[-1],
        arrowstyle="-|>", mutation_scale=ms, color=color, linewidth=lw, linestyle=ls,
        shrinkA=0, shrinkB=0, zorder=zorder + 1,
    )
    ax.add_patch(arr)


def state_pill(ax, cx, cy, w, h, name, fc, ec, double=False):
    if double:
        draw_rbox(ax, cx - w / 2 - 0.58, cy - h / 2 - 0.58, w + 1.16, h + 1.16,
                  fc="none", ec=ec, lw=0.95, r=1.5, zorder=3)
    draw_rbox(ax, cx - w / 2, cy - h / 2, w, h, fc=fc, ec=ec, lw=1.55, r=1.3, zorder=4)
    ax.text(cx, cy, name, ha="center", va="center",
            fontsize=8.5, fontweight="bold", color=C_DARK, zorder=5)


def make_figure_3_v4():
    fig, ax = plt.subplots(figsize=(11.4, 4.6))
    ax.set_xlim(0, 114)
    ax.set_ylim(0, 46)
    ax.axis("off")

    # Unified outer dashed system boundary
    draw_rbox(ax, 0.8, 1.0, 112.4, 44.0, fc="#FAFBFC", ec="#CBD5E1", lw=0.95, ls="--", r=1.3, zorder=0)

    # =========================================================================
    # LEFT COLUMN (x=2.2..19.2, y=2.4..43.6): Unmodified FAST-LIVO2
    # =========================================================================
    draw_rbox(ax, 2.2, 2.4, 17.0, 41.2, fc="#EDF7F2", ec=C_GRN, lw=1.35, r=1.0, zorder=2)
    ax.text(10.7, 41.0, "Unmodified", ha="center", va="center",
            fontsize=8.3, fontweight="bold", color="#064E3B", zorder=3)
    ax.text(10.7, 38.5, "FAST-LIVO2", ha="center", va="center",
            fontsize=8.6, fontweight="bold", color="#064E3B", zorder=3)

    # Upper inner card: Diagnostic Tap
    draw_rbox(ax, 3.4, 28.4, 14.6, 6.8, fc="#FFFFFF", ec="#6EE7B7", lw=0.95, r=0.7, zorder=3)
    ax.text(10.7, 33.1, "Read-Only Tap", ha="center", va="center",
            fontsize=7.3, fontweight="bold", color=C_DARK, zorder=4)
    ax.text(10.7, 30.3, r"$(b_t,\;\ell_t)$", ha="center", va="center",
            fontsize=7.8, fontweight="bold", color=C_BLUE, zorder=4)

    # Clean dashed upward tap arrow (no wordy label!)
    draw_ortho_arrow(ax, [(10.7, 16.0), (10.7, 28.0)], color="#059669", lw=1.25, ms=9.5, ls="--", zorder=4)

    # Lower inner card: Internal ESIKF
    draw_rbox(ax, 3.4, 8.0, 14.6, 7.6, fc="#FFFFFF", ec="#6EE7B7", lw=0.95, r=0.7, zorder=3)
    ax.text(10.7, 13.3, "Internal ESIKF", ha="center", va="center",
            fontsize=7.4, fontweight="bold", color=C_DARK, zorder=4)
    ax.text(10.7, 10.2, r"Pose $x_t$", ha="center", va="center",
            fontsize=8.0, fontweight="bold", color=C_GRN, zorder=4)

    # =========================================================================
    # UPPER-RIGHT TIER (x=24.6..111.8, y=23.2..43.6): Availability Monitor
    # =========================================================================
    draw_rbox(ax, 24.6, 23.2, 87.2, 20.4, fc="#FFFFFF", ec=C_BLUE, lw=1.3, r=1.0, zorder=2)
    ax.text(26.6, 41.5, "Availability Monitor (Eq. 11)",
            ha="left", va="center", fontsize=8.6, fontweight="bold", color="#0F2C4C", zorder=3)

    # Input arrow: Read-Only Tap -> Monitor
    draw_ortho_arrow(ax, [(18.3, 31.8), (24.3, 31.8)], color=C_BLUE, lw=1.65, ms=11, zorder=5)

    # Three clean minimal state pills (cy = 32.4)
    state_pill(ax, 35.0, 32.4, 13.2, 4.8, "OK", "#E6F6EF", C_GRN)
    state_pill(ax, 66.0, 32.4, 15.8, 4.8, "DEGRADED", "#FFF7E6", C_YEL)
    state_pill(ax, 98.8, 32.4, 18.4, 5.0, "UNAVAILABLE", "#FDEEE8", C_RED, double=True)

    # OK <-> DEGRADED
    draw_ortho_arrow(ax, [(41.9, 33.5), (57.8, 33.5)], color=C_YEL, lw=1.45, ms=10)
    ax.text(49.85, 35.2, r"$3 \leq b_t < 13$", ha="center", va="center",
            fontsize=7.5, fontweight="bold", color="#B45309")

    draw_ortho_arrow(ax, [(57.8, 31.3), (41.9, 31.3)], color=C_GRN, lw=1.45, ms=10)
    ax.text(49.85, 29.5, r"$b_t = 0$", ha="center", va="center",
            fontsize=7.5, fontweight="bold", color=C_GRN)

    # DEGRADED -> UNAVAILABLE
    draw_ortho_arrow(ax, [(74.2, 32.4), (88.7, 32.4)], color=C_RED, lw=1.45, ms=10)
    ax.text(81.45, 34.4, r"$b_t \geq 13$", ha="center", va="center",
            fontsize=7.4, fontweight="bold", color=C_RED)
    ax.text(81.45, 30.3, r"or $\max\,\ell_k < q_5$", ha="center", va="center",
            fontsize=7.1, fontweight="bold", color=C_RED)

    # Top fast-drop rail: OK -> UNAVAILABLE
    draw_ortho_arrow(ax, [(35.0, 35.1), (35.0, 38.6), (98.8, 38.6), (98.8, 35.8)],
                     color=C_RED, lw=1.25, ms=9.5, zorder=4)
    ax.text(66.9, 38.6, r"$\max\,\ell_k < q_5$",
            ha="center", va="center", fontsize=7.3, fontweight="bold", color=C_RED,
            bbox=dict(boxstyle="round,pad=0.16", fc="#FFFFFF", ec="none"), zorder=5)

    # Bottom hysteresis recovery rail: UNAVAILABLE -> OK
    draw_ortho_arrow(ax, [(98.8, 29.0), (98.8, 25.8), (35.0, 25.8), (35.0, 29.7)],
                     color=C_GRN, lw=1.45, ms=10, zorder=4)
    ax.text(66.9, 25.8, r"$b_t = 0 \;\wedge\; \min\,\ell_k \geq q_{50}$ (10 frames)",
            ha="center", va="center", fontsize=7.2, fontweight="bold", color="#047857",
            bbox=dict(boxstyle="round,pad=0.16", fc="#FFFFFF", ec="none"), zorder=5)

    # =========================================================================
    # LOWER-RIGHT TIER (x=24.6..111.8, y=2.4..19.2): Output-Hold Switch
    # =========================================================================
    draw_rbox(ax, 24.6, 2.4, 87.2, 16.8, fc="#F8F6FC", ec=C_PURP, lw=1.3, r=1.0, zorder=2)
    ax.text(26.6, 17.3, "Decoupled Output-Hold Switch",
            ha="left", va="center", fontsize=8.5, fontweight="bold", color="#581C87", zorder=3)

    # Vertical control arrow s_t
    draw_ortho_arrow(ax, [(62.0, 23.0), (62.0, 16.1)], color=C_BLUE, lw=1.8, ms=11, zorder=6)
    ax.text(63.8, 21.1, r"$s_t$", ha="left", va="center",
            fontsize=8.6, fontweight="bold", color=C_BLUE,
            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec=C_BLUE, lw=0.8), zorder=7)

    # Incoming live pose x_t
    draw_ortho_arrow(ax, [(18.3, 12.8), (41.2, 12.8)], color=C_GRN, lw=1.85, ms=10.5, zorder=5)
    ax.text(29.8, 14.3, r"$x_t$", ha="center", va="center",
            fontsize=8.2, fontweight="bold", color="#065F46", zorder=5)

    # Clean 2-Mode Selector Box (x=39.2..83.6, y=4.6..15.8)
    draw_rbox(ax, 39.2, 4.6, 44.4, 11.2, fc="#FFFFFF", ec=C_BLUE, lw=1.25, r=0.85, zorder=3)

    # Upper mode: OK / DEGRADED -> p_t = x_t
    draw_rbox(ax, 41.6, 10.7, 39.6, 4.0, fc="#E6F6EF", ec=C_GRN, lw=1.15, r=0.6, zorder=4)
    ax.text(61.4, 12.7, r"OK / DEGRADED :    $p_t \leftarrow x_t$",
            ha="center", va="center", fontsize=7.6, fontweight="bold", color="#064E3B", zorder=5)

    # Lower mode: UNAVAILABLE -> p_t = p_{t-1}
    draw_rbox(ax, 41.6, 5.7, 39.6, 4.0, fc="#FDEEE8", ec=C_RED, lw=1.15, r=0.6, zorder=4)
    ax.text(61.4, 7.7, r"UNAVAILABLE :    $p_t \leftarrow p_{t-1}$",
            ha="center", va="center", fontsize=7.6, fontweight="bold", color="#7C2D12", zorder=5)

    # Converging output branches -> Published Pose p_t
    ax.plot([81.4, 86.2], [12.7, 10.2], color=C_GRN, lw=1.45, solid_capstyle="round", zorder=4)
    ax.plot([81.4, 86.2], [7.7,  10.2], color=C_RED, lw=1.45, solid_capstyle="round", zorder=4)
    c_join = Circle((86.2, 10.2), 0.50, facecolor=C_DARK, edgecolor="white", lw=0.6, zorder=5)
    ax.add_patch(c_join)
    draw_ortho_arrow(ax, [(86.7, 10.2), (92.4, 10.2)], color=C_DARK, lw=1.75, ms=11, zorder=5)

    # Final output card: Published Pose p_t
    draw_rbox(ax, 92.8, 6.2, 16.8, 8.0, fc="#FFFFFF", ec=C_PURP, lw=1.45, r=0.85, zorder=3)
    ax.text(101.2, 11.9, "Published Pose", ha="center", va="center",
            fontsize=7.5, fontweight="bold", color="#581C87", zorder=4)
    ax.text(101.2, 8.5, r"$p_t$", ha="center", va="center",
            fontsize=9.4, fontweight="bold", color=C_DARK, zorder=4)

    # Clean planar feedback tap p_{t-1}
    c_tap = Circle((89.4, 10.2), 0.44, facecolor=C_RED, edgecolor="white", lw=0.5, zorder=6)
    ax.add_patch(c_tap)
    draw_ortho_arrow(
        ax,
        [(89.4, 10.2), (89.4, 3.3), (35.8, 3.3), (35.8, 7.7), (41.3, 7.7)],
        color=C_RED, lw=1.25, ms=9.5, ls="--", zorder=4,
    )
    ax.text(33.2, 7.7, r"$p_{t-1}$", ha="right", va="center",
            fontsize=8.0, fontweight="bold", color=C_RED, zorder=5)

    fig_dir = Path(r"c:\Users\Administrator\Desktop\antigravity\figures")
    stem = "Figure_2_availability_hold"
    fig.savefig(fig_dir / f"{stem}.png", dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(fig_dir / f"{stem}.pdf", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"[Saved] {fig_dir / stem}.png & .pdf")


if __name__ == "__main__":
    make_figure_3_v4()
