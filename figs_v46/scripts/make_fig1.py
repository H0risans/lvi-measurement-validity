"""Redraw Figure 1 with verified HILTI22 400 Hz IMU rate and LiDAR-synced 4:1 decimation label."""

from pathlib import Path
import numpy as np
from PIL import Image, ImageOps
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle
from matplotlib.offsetbox import OffsetImage, AnnotationBbox

OUT_DIR = Path(r"c:\Users\Administrator\Desktop\antigravity\figures")
TMP_DIR = Path(r"c:\Users\Administrator\Desktop\antigravity\tmp")
OUT_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 8.8,
    "savefig.dpi": 300,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "mathtext.fontset": "dejavusans",
})

C_BLUE = "#0072B2"
C_RED  = "#D55E00"
C_GRN  = "#009E73"
C_PURP = "#CC79A7"
C_DARK = "#1E293B"
C_SLAT = "#475569"


def save_fig(fig: plt.Figure, stem: str) -> None:
    fig.savefig(OUT_DIR / f"{stem}.png", dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(OUT_DIR / f"{stem}.pdf", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"[Saved] {stem}.png & {stem}.pdf")


def load_cropped_icon(path: Path, mirror: bool = False, target_px: int = 240) -> np.ndarray:
    im = Image.open(path).convert("RGBA")
    if mirror:
        im = ImageOps.mirror(im)
    arr = np.array(im)
    alpha_mask = arr[:, :, 3] > 20
    nonwhite_mask = (arr[:, :, 0] < 245) | (arr[:, :, 1] < 245) | (arr[:, :, 2] < 245)
    mask = alpha_mask & nonwhite_mask
    if mask.any():
        ys, xs = np.where(mask)
        y0, y1 = max(0, ys.min() - 6), min(arr.shape[0], ys.max() + 7)
        x0, x1 = max(0, xs.min() - 6), min(arr.shape[1], xs.max() + 7)
        im = im.crop((x0, y0, x1, y1))
    arr2 = np.array(im)
    white_bg = (arr2[:, :, 0] > 246) & (arr2[:, :, 1] > 246) & (arr2[:, :, 2] > 246)
    arr2[white_bg, 3] = 0
    im = Image.fromarray(arr2)
    im.thumbnail((target_px, target_px), Image.Resampling.LANCZOS)
    return np.array(im)


def draw_ortho_arrow(ax, pts, color=C_DARK, lw=1.3, ms=11, ls="-", zorder=4):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    if len(pts) > 2:
        ax.plot(xs[:-1], ys[:-1], color=color, lw=lw, ls=ls, solid_capstyle="round",
                solid_joinstyle="round", zorder=zorder)
    arr = FancyArrowPatch(
        pts[-2], pts[-1],
        arrowstyle="-|>", mutation_scale=ms, color=color, linewidth=lw, linestyle=ls,
        shrinkA=0, shrinkB=0, zorder=zorder + 1,
    )
    ax.add_patch(arr)


def draw_rbox(ax, x, y, w, h, fc="#FFFFFF", ec=C_DARK, lw=1.1, ls="-", r=0.9, zorder=2):
    p = FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0.25,rounding_size={r}",
        facecolor=fc, edgecolor=ec, linewidth=lw, linestyle=ls, zorder=zorder,
    )
    ax.add_patch(p)
    return p


def make_figure_1() -> None:
    fig, ax = plt.subplots(figsize=(11.6, 5.8))
    ax.set_xlim(0, 114)
    ax.set_ylim(0, 62)
    ax.axis("off")

    # --- Panel (a) ---
    ax.text(1.0, 59.8, "(a) Event-level stimulus–response measurement chain (unmodified FAST-LIVO2 estimator)",
            fontsize=9.8, fontweight="bold", color="#1B365D")
    draw_rbox(ax, 1.0, 26.2, 112.0, 31.8, fc="#FAFBFC", ec="#CBD5E1", lw=0.9, ls="--", r=1.2, zorder=1)

    # ---- Stage 1: HILTI22 Sensors (x=2.4..21.4) ----
    draw_rbox(ax, 2.4, 28.0, 19.0, 28.2, fc="#EEF4FB", ec=C_BLUE, lw=1.3, r=1.0, zorder=2)
    ax.text(11.9, 54.4, "HILTI22 Sensors", ha="center", va="center", fontsize=8.6, fontweight="bold", color="#0F2C4C", zorder=3)

    cam_img = load_cropped_icon(TMP_DIR / "cam.png", mirror=True, target_px=200)
    lidar_img = load_cropped_icon(TMP_DIR / "lidar.png", mirror=False, target_px=200)
    imu_img = load_cropped_icon(TMP_DIR / "imu.png", mirror=False, target_px=200)

    sensor_specs = [
        (48.6, cam_img,   0.18, "Camera", "40 Hz mono8"),
        (40.2, lidar_img, 0.16, "LiDAR",  "10 Hz scan"),
        (31.8, imu_img,   0.16, "IMU",    "400 Hz"),
    ]
    for cy, img, zm, title, sub in sensor_specs:
        draw_rbox(ax, 3.6, cy - 3.0, 16.6, 6.2, fc="#FFFFFF", ec="#93C5FD", lw=0.8, r=0.6, zorder=3)
        ab = AnnotationBbox(OffsetImage(img, zoom=zm), (7.1, cy + 0.1), frameon=False, zorder=5)
        ax.add_artist(ab)
        ax.text(11.0, cy + 1.0, title, ha="left", va="center", fontsize=7.8, fontweight="bold", color=C_DARK, zorder=5)
        ax.text(11.0, cy - 1.2, sub, ha="left", va="center", fontsize=6.9, color=C_SLAT, zorder=5)

    # ---- Stage 2: Stimulus Injector (x=26.2..47.4) ----
    draw_rbox(ax, 26.2, 39.2, 21.2, 17.0, fc="#FFF5EB", ec=C_RED, lw=1.3, r=1.0, zorder=2)
    ax.text(36.8, 54.4, "Stimulus Injector", ha="center", va="center", fontsize=8.6, fontweight="bold", color="#7C2D12", zorder=3)

    draw_rbox(ax, 27.6, 46.8, 18.4, 5.2, fc="#FFFFFF", ec="#FDBA74", lw=0.9, r=0.6, zorder=3)
    ax.text(36.8, 50.2, "4:1 Decimation", ha="center", va="center", fontsize=7.6, fontweight="bold", color=C_DARK, zorder=4)
    ax.text(36.8, 48.1, "40 Hz  →  10 Hz (LiDAR-synced)", ha="center", va="center", fontsize=6.7, color=C_SLAT, zorder=4)

    draw_ortho_arrow(ax, [(36.8, 46.5), (36.8, 45.2)], color=C_RED, lw=1.1, ms=9, zorder=4)

    draw_rbox(ax, 27.4, 40.2, 18.8, 4.8, fc="#FFFFFF", ec="#FDBA74", lw=0.9, r=0.6, zorder=3)
    ax.text(36.8, 43.4, "Pixel Perturbation [30, 45) s", ha="center", va="center", fontsize=6.9, fontweight="bold", color=C_DARK, zorder=4)
    ax.text(36.8, 41.4, "Timestamps & order intact", ha="center", va="center", fontsize=6.6, color=C_SLAT, zorder=4)

    draw_ortho_arrow(ax, [(21.7, 48.6), (25.9, 48.6)], color=C_BLUE, lw=1.4, ms=11)
    ax.text(23.8, 50.6, "40 Hz", ha="center", va="center", fontsize=7.0, fontweight="bold", color=C_BLUE)

    # ---- Stage 3: Unmodified FAST-LIVO2 ESIKF (x=53.0..83.5) ----
    draw_rbox(ax, 53.0, 28.0, 30.5, 28.2, fc="#EDF7F2", ec=C_GRN, lw=1.3, r=1.0, zorder=2)
    ax.text(68.25, 54.4, "Unmodified FAST-LIVO2 ESIKF", ha="center", va="center", fontsize=8.6, fontweight="bold", color="#064E3B", zorder=3)

    draw_rbox(ax, 55.0, 45.8, 26.5, 6.2, fc="#FFFFFF", ec="#6EE7B7", lw=0.95, r=0.6, zorder=3)
    ax.text(68.25, 50.0, "Direct Visual Update", ha="center", va="center", fontsize=7.8, fontweight="bold", color=C_DARK, zorder=4)
    ax.text(68.25, 47.5, r"$8\times 8$ patches · scalar inverse-exposure $\tau$", ha="center", va="center", fontsize=6.8, color=C_SLAT, zorder=4)

    draw_rbox(ax, 55.0, 37.4, 26.5, 5.6, fc="#FFFFFF", ec="#6EE7B7", lw=0.95, r=0.6, zorder=3)
    ax.text(68.25, 41.2, "LiDAR Scan-to-Map Update", ha="center", va="center", fontsize=7.8, fontweight="bold", color=C_DARK, zorder=4)
    ax.text(68.25, 39.0, r"Post-LiDAR prior $\sigma_p \approx 0.7$ mm/axis", ha="center", va="center", fontsize=6.8, color=C_SLAT, zorder=4)

    draw_rbox(ax, 55.0, 29.4, 26.5, 5.2, fc="#FFFFFF", ec="#6EE7B7", lw=0.95, r=0.6, zorder=3)
    ax.text(68.25, 32.8, "IMU State Propagation", ha="center", va="center", fontsize=7.8, fontweight="bold", color=C_DARK, zorder=4)
    ax.text(68.25, 30.8, "400 Hz inertial prediction", ha="center", va="center", fontsize=6.8, color=C_SLAT, zorder=4)

    draw_ortho_arrow(ax, [(68.25, 34.9), (68.25, 37.1)], color=C_GRN, lw=1.2, ms=9, zorder=4)
    draw_ortho_arrow(ax, [(68.25, 43.3), (68.25, 45.5)], color=C_GRN, lw=1.2, ms=9, zorder=4)
    draw_ortho_arrow(ax, [(54.7, 48.9), (53.8, 48.9), (53.8, 32.0), (54.7, 32.0)], color="#059669", lw=1.0, ms=8, ls="--", zorder=4)

    draw_ortho_arrow(ax, [(47.7, 48.9), (54.7, 48.9)], color=C_RED, lw=1.4, ms=11)
    ax.text(50.4, 51.0, "10 Hz", ha="center", va="center", fontsize=7.0, fontweight="bold", color=C_RED)
    draw_ortho_arrow(ax, [(21.7, 40.2), (24.0, 40.2), (24.0, 36.2), (50.2, 36.2), (50.2, 40.2), (54.7, 40.2)],
                     color=C_SLAT, lw=1.2, ms=10)
    ax.text(36.8, 37.5, "LiDAR 10 Hz (unmodified)", ha="center", va="center", fontsize=6.8, color=C_SLAT,
            bbox=dict(boxstyle="round,pad=0.12", fc="#FAFBFC", ec="none"))
    draw_ortho_arrow(ax, [(21.7, 31.8), (54.7, 31.8)], color=C_SLAT, lw=1.2, ms=10)
    ax.text(36.8, 33.1, "IMU 400 Hz (unmodified)", ha="center", va="center", fontsize=6.8, color=C_SLAT,
            bbox=dict(boxstyle="round,pad=0.12", fc="#FAFBFC", ec="none"))

    # ---- Stage 4: Outputs & Diagnostics (x=89.5..111.6) ----
    draw_rbox(ax, 89.5, 28.0, 22.1, 28.2, fc="#F5F0FA", ec=C_PURP, lw=1.3, r=1.0, zorder=2)
    ax.text(100.55, 54.4, "Outputs & Diagnostics", ha="center", va="center", fontsize=8.6, fontweight="bold", color="#581C87", zorder=3)

    draw_rbox(ax, 90.9, 43.2, 19.3, 8.8, fc="#FFFFFF", ec="#D8B4FE", lw=0.95, r=0.6, zorder=3)
    ax.text(100.55, 50.0, "Out-of-Loop Diagnostics", ha="center", va="center", fontsize=7.5, fontweight="bold", color=C_DARK, zorder=4)
    ax.text(100.55, 47.4, r"$z_{\mathrm{photo}},\; d^2,\; N_{\mathrm{acc}},\; \ell_t$", ha="center", va="center", fontsize=7.2, color=C_SLAT, zorder=4)
    ax.text(100.55, 44.9, r"$\Delta p_{\mathrm{vis}},\; \Delta v_{\mathrm{vis}},\; \Delta\theta_{\mathrm{vis}}$", ha="center", va="center", fontsize=7.2, color=C_SLAT, zorder=4)

    draw_rbox(ax, 90.9, 30.8, 19.3, 9.0, fc="#FFFFFF", ec="#D8B4FE", lw=0.95, r=0.6, zorder=3)
    ax.text(100.55, 37.6, "Published 6-DoF Pose", ha="center", va="center", fontsize=7.6, fontweight="bold", color=C_DARK, zorder=4)
    ax.text(100.55, 35.0, r"Trajectory $x_t = (\mathbf{R}_t, \mathbf{p}_t)$", ha="center", va="center", fontsize=7.1, color=C_SLAT, zorder=4)
    ax.text(100.55, 32.6, "Updated post-LiDAR", ha="center", va="center", fontsize=6.7, color="#6B21A8", style="italic", zorder=4)

    draw_ortho_arrow(ax, [(81.8, 48.9), (90.6, 48.9)], color=C_PURP, lw=1.3, ms=10)
    ax.text(86.4, 50.8, "log", ha="center", va="center", fontsize=6.8, fontweight="bold", color="#7E22CE")
    draw_ortho_arrow(ax, [(81.8, 40.2), (86.4, 40.2), (86.4, 35.3), (90.6, 35.3)], color=C_GRN, lw=1.4, ms=11)
    ax.text(86.4, 42.1, r"$x_t$", ha="center", va="center", fontsize=7.6, fontweight="bold", color=C_GRN)

    # --- Panel (b): Three-stage attribution protocol ---
    ax.text(1.0, 22.8, "(b) Three-stage attribution protocol (decoupled records)",
            fontsize=9.8, fontweight="bold", color="#1B365D")
    draw_rbox(ax, 1.0, 1.8, 112.0, 19.2, fc="#FAFBFC", ec="#CBD5E1", lw=0.9, ls="--", r=1.2, zorder=1)

    stages = [
        (3.0,  "#EEF4FB", C_BLUE, "1", "Input-Image Record",
         "Timestamps & frame IDs intact\nIdentical frames outside [30, 45) s"),
        (41.5, "#EDF7F2", C_GRN,  "2", r"Processing Exposure ($\rho = 1$)",
         r"$X_i = \mathbf{1}[i\in I]\cdot\mathbf{1}[i\in V]$" + "\nVerified 150/150 active updates"),
        (80.0, "#FFF5EB", C_RED,  "3", "6-DoF Trajectory Contrast",
         "Sturm SE(3) RPE · APE · 0.5 Hz lock-in\nInterleaved controls & spectral AUROC"),
    ]
    sw = 31.0
    for sx, fc, ec, num, title, body in stages:
        draw_rbox(ax, sx, 3.8, sw, 15.2, fc=fc, ec=ec, lw=1.25, r=0.9, zorder=2)
        circ = Circle((sx + 3.4, 15.2), 2.1, facecolor=ec, edgecolor="white", linewidth=1.2, zorder=4)
        ax.add_patch(circ)
        ax.text(sx + 3.4, 15.2, num, ha="center", va="center", fontsize=8.4, fontweight="bold", color="white", zorder=5)
        ax.text(sx + 6.8, 15.2, title, ha="left", va="center", fontsize=8.3, fontweight="bold", color=C_DARK, zorder=4)
        ax.text(sx + sw / 2, 8.2, body, ha="center", va="center", fontsize=7.3, color=C_SLAT, linespacing=1.42, zorder=4)

    draw_ortho_arrow(ax, [(34.3, 11.4), (41.2, 11.4)], color=C_DARK, lw=1.4, ms=11)
    draw_ortho_arrow(ax, [(72.8, 11.4), (79.7, 11.4)], color=C_DARK, lw=1.4, ms=11)

    save_fig(fig, "Figure_1_architecture")


if __name__ == "__main__":
    make_figure_1()
