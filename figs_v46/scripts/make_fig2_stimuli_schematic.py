"""Generate a publication-grade schematic figure comparing representative
incoherent/photometric (Class B) and coherent 0.5 Hz geometric (Class C)
image-stream perturbations (Eqs. 4-9).

Outputs:
  figures/Figure_stimuli_schematic.{png,pdf}
"""

from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

OUT_DIR = Path(r"c:\Users\Administrator\Desktop\antigravity\figures")
OUT_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 8.6,
    "axes.titlesize": 8.8,
    "axes.titleweight": "bold",
    "savefig.dpi": 300,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "mathtext.fontset": "dejavusans",
})

C_BLUE = "#0072B2"
C_RED  = "#D55E00"
C_GRN  = "#009E73"
C_YEL  = "#E69F00"
C_DARK = "#1E293B"


def make_corridor_scene(W: int = 360, H: int = 270) -> np.ndarray:
    """Create a clean, structured synthetic indoor monochrome corridor scene."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W * 0.5, H * 0.46
    img = np.full((H, W), 155.0, dtype=np.float32)

    # Perspective corridor regions: ceiling, floor, left wall, right wall, back wall
    bx0, bx1 = int(W * 0.34), int(W * 0.66)
    by0, by1 = int(H * 0.24), int(H * 0.68)

    # Back wall
    back = (xx >= bx0) & (xx <= bx1) & (yy >= by0) & (yy <= by1)
    # Left / right / top / bottom trapezoids
    t_left = (xx < bx0) & (yy >= by0 * (xx / bx0)) & (yy <= H - (H - by1) * (xx / bx0))
    t_right = (xx > bx1) & (yy >= by0 * ((W - xx) / (W - bx1))) & (yy <= H - (H - by1) * ((W - xx) / (W - bx1)))
    t_ceil = (yy < by0) & (~t_left) & (~t_right)
    t_floor = (yy > by1) & (~t_left) & (~t_right)

    img[t_ceil] = 195.0 - 0.12 * yy[t_ceil]
    img[t_floor] = 105.0 + 0.14 * (yy[t_floor] - by1)
    img[t_left] = 132.0 + 0.18 * (xx[t_left] / max(bx0, 1)) * 60
    img[t_right] = 138.0 + 0.18 * ((W - xx[t_right]) / max(W - bx1, 1)) * 60
    img[back] = 148.0

    # Floor tiles (perspective-like grid)
    for k in range(1, 7):
        y_line = int(by1 + (H - by1) * (k / 6.5) ** 1.35)
        if 0 <= y_line < H:
            img[max(0, y_line - 1):min(H, y_line + 1), :] = np.where(t_floor[max(0, y_line - 1):min(H, y_line + 1), :], 78.0, img[max(0, y_line - 1):min(H, y_line + 1), :])

    # Vertical pillars / doorway edges on left & right walls
    for frac in [0.10, 0.22, 0.78, 0.90]:
        px = int(W * frac)
        img[:, max(0, px - 2):min(W, px + 2)] = np.where(
            t_left[:, max(0, px - 2):min(W, px + 2)] | t_right[:, max(0, px - 2):min(W, px + 2)],
            68.0, img[:, max(0, px - 2):min(W, px + 2)]
        )

    # Doorframe & calibration target on back wall
    img[by0:by1, bx0:bx0 + 2] = 65.0
    img[by0:by1, bx1 - 2:bx1] = 65.0
    img[by0:by0 + 2, bx0:bx1] = 65.0
    img[by1 - 2:by1, bx0:bx1] = 65.0

    # Inner doorway
    dx0, dx1 = int(W * 0.43), int(W * 0.57)
    dy0, dy1 = int(H * 0.34), by1
    img[dy0:dy1, dx0:dx1] = 92.0
    img[dy0:dy1, dx0:dx0 + 2] = 48.0
    img[dy0:dy1, dx1 - 2:dx1] = 48.0
    img[dy0:dy0 + 2, dx0:dx1] = 48.0

    # Wall posters / high-contrast texture panels on left & right walls
    for (x0, y0, pw, ph) in [(24, 92, 44, 62), (292, 92, 44, 62), (82, 104, 28, 42), (250, 104, 28, 42)]:
        sub = img[y0:y0 + ph, x0:x0 + pw]
        cy_s, cx_s = np.mgrid[0:ph, 0:pw]
        checker = ((cx_s // 8) + (cy_s // 8)) % 2
        sub[:] = np.where(checker == 0, 210.0, 58.0)
        img[y0:y0 + 2, x0:x0 + pw] = 35.0
        img[y0 + ph - 2:y0 + ph, x0:x0 + pw] = 35.0
        img[y0:y0 + ph, x0:x0 + 2] = 35.0
        img[y0:y0 + ph, x0 + pw - 2:x0 + pw] = 35.0

    # Ceiling lights
    for lx in [int(W * 0.44), int(W * 0.56)]:
        img[14:32, lx - 12:lx + 12] = 242.0

    # Mild realistic sensor grain
    rng = np.random.default_rng(7)
    img = np.clip(img + rng.normal(0, 2.2, img.shape), 0, 255).astype(np.uint8)
    return img


def warp_bilinear(img: np.ndarray, sx: np.ndarray, sy: np.ndarray) -> np.ndarray:
    H, W = img.shape
    sx = np.clip(sx, 0, W - 1.001)
    sy = np.clip(sy, 0, H - 1.001)
    x0 = np.floor(sx).astype(np.int32)
    y0 = np.floor(sy).astype(np.int32)
    dx = sx - x0
    dy = sy - y0
    f = img.astype(np.float32)
    out = (
        f[y0, x0] * (1 - dx) * (1 - dy)
        + f[y0, x0 + 1] * dx * (1 - dy)
        + f[y0 + 1, x0] * (1 - dx) * dy
        + f[y0 + 1, x0 + 1] * dx * dy
    )
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


def main() -> None:
    W, H = 360, 270
    base = make_corridor_scene(W, H)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = (W - 1) / 2.0, (H - 1) / 2.0

    # --- Row 1: Class B (Photometric & Incoherent) ---
    # (b) Regional saturation (20% central) + 0.5 Hz spatial illumination gradient (Eq. 5)
    im_photo = base.astype(np.float32) + 45.0 * ((xx - cx) / cx)
    im_photo = np.clip(im_photo, 0, 255)
    # Central saturation patch
    sh, sw = int(H * 0.36), int(W * 0.36)
    y0, x0 = (H - sh) // 2, (W - sw) // 2
    im_photo[y0:y0 + sh, x0:x0 + sw] = 252.0
    im_photo = im_photo.astype(np.uint8)

    # (c) Gaussian low-pass / motion blur
    im_blur = np.array(Image.fromarray(base).filter(ImageFilter.GaussianBlur(radius=4.2)))

    # (d) Large-step shift (20 px) + lens-snow bokeh proxy
    im_incoh = warp_bilinear(base, xx - 22.0, yy)
    rng = np.random.default_rng(42)
    f_inc = im_incoh.astype(np.float32)
    # Soft bokeh haze discs
    for bx, by, br, alpha in [(95, 85, 34, 0.58), (255, 165, 42, 0.55), (175, 125, 28, 0.48), (65, 205, 26, 0.45)]:
        dist = np.sqrt((xx - bx) ** 2 + (yy - by) ** 2)
        w = np.clip(1.0 - (dist / br) ** 2, 0, 1) * alpha
        f_inc = f_inc * (1 - w) + 245.0 * w
    # Mild speckle
    sp = rng.random(base.shape) < 0.004
    f_inc[sp] = 250.0
    im_incoh = np.clip(f_inc, 0, 255).astype(np.uint8)

    # --- Row 2: Class C (Coherent 0.5 Hz Geometric Warps, Eqs. 6-9) ---
    # Exaggerated slightly visually for schematic clarity while showing exact vector fields
    # (e) Horizontal translation (Eq. 6)
    dx_tr = np.full_like(xx, 10.0)
    dy_tr = np.zeros_like(yy)
    im_tr = warp_bilinear(base, xx - dx_tr, yy)

    # (f) Radial zoom (Eq. 7)
    A_z = 0.08
    sx_z = cx + (xx - cx) / (1.0 + A_z)
    sy_z = cy + (yy - cy) / (1.0 + A_z)
    dx_z = xx - sx_z
    dy_z = yy - sy_z
    im_z = warp_bilinear(base, sx_z, sy_z)

    # (g) Row-dependent shear (Eq. 8)
    dx_sh = 14.0 * ((yy - cy) / cy)
    dy_sh = np.zeros_like(yy)
    im_sh = warp_bilinear(base, xx - dx_sh, yy)

    # (h) Depth-gradient parallax (Eq. 9)
    w_par = 0.25 + 0.75 * np.maximum(yy / (H - 1.0), np.abs(xx - cx) / cx) ** 2
    dx_pa = 14.0 * w_par
    dy_pa = np.zeros_like(yy)
    im_pa = warp_bilinear(base, xx - dx_pa, yy)

    # --- Build Figure ---
    fig = plt.figure(figsize=(11.6, 6.2))
    gs = fig.add_gridspec(3, 4, height_ratios=[1.0, 1.0, 0.34], hspace=0.28, wspace=0.12)

    row1 = [
        (base,     "(a) Reference frame $I(x,y)$",         "Clean geometry & $8\\times 8$ patches", True),
        (im_photo, "(b) Saturation & illum. grad.",        "Photometric (Eq. 4); null pose bias",   False),
        (im_blur,  "(c) Blur / Gaussian low-pass",         "Collapsed gradient $E_\\nabla$; inlier drop", False),
        (im_incoh, "(d) Large shift & lens-snow proxy",    "Outside capture radius; Class B null",  False),
    ]

    # Sample patch locations for panel (a)
    patches = [(46, 118), (94, 120), (154, 96), (206, 96), (262, 120), (312, 118), (154, 178), (206, 178)]

    for col, (im, title, sub, show_patches) in enumerate(row1):
        ax = fig.add_subplot(gs[0, col])
        ax.imshow(im, cmap="gray", vmin=0, vmax=255, aspect="equal")
        if show_patches:
            for px, py in patches:
                ax.add_patch(Rectangle((px - 5, py - 5), 10, 10, fill=False, edgecolor=C_GRN, lw=1.25))
        ax.set_title(title, fontsize=8.4, color=C_DARK, pad=4)
        ax.set_xlabel(sub, fontsize=7.2, color="#475569", labelpad=3)
        ax.set_xticks([]); ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_edgecolor("#94A3B8" if col == 0 else "#CBD5E1")
            sp.set_linewidth(1.1)

    # Row 2: Coherent 0.5 Hz geometric warps with displacement quiver fields
    row2 = [
        (im_tr, dx_tr, dy_tr, "(e) Horizontal translation (Eq. 5)", r"Uniform $\Delta x(t) = A\,s(t)$"),
        (im_z,  dx_z,  dy_z,  "(f) Radial zoom (Eq. 6)",            r"Isotropic scale about $(c_x, c_y)$"),
        (im_sh, dx_sh, dy_sh, "(g) Row-dependent shear",            r"Linear vertical $\Delta x(y,t)$"),
        (im_pa, dx_pa, dy_pa, "(h) Depth parallax",                 r"Peripheral-weighted $\Delta x(x,y,t)$"),
    ]

    qx = np.linspace(30, W - 30, 8).astype(int)
    qy = np.linspace(28, H - 28, 6).astype(int)
    QXX, QYY = np.meshgrid(qx, qy)

    for col, (im, dxf, dyf, title, sub) in enumerate(row2):
        ax = fig.add_subplot(gs[1, col])
        ax.imshow(im, cmap="gray", vmin=0, vmax=255, alpha=0.78, aspect="equal")
        u = dxf[QYY, QXX]
        v = dyf[QYY, QXX]
        ax.quiver(QXX, QYY, u, -v, color=C_RED, angles="xy", scale_units="xy", scale=0.45,
                  width=0.011, headwidth=3.8, headlength=4.5, zorder=4)
        ax.set_title(title, fontsize=8.4, color="#9A3412", pad=4)
        ax.set_xlabel(sub, fontsize=7.2, color="#475569", labelpad=3)
        ax.set_xticks([]); ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_edgecolor(C_RED)
            sp.set_linewidth(1.1)

    # Row headers on left margin
    fig.text(0.008, 0.74, "Class B\nIncoherent /\nPhotometric", ha="center", va="center",
             fontsize=8.3, fontweight="bold", color=C_BLUE, rotation=90)
    fig.text(0.008, 0.41, "Class C\nCoherent 0.5 Hz\nGeometric", ha="center", va="center",
             fontsize=8.3, fontweight="bold", color=C_RED, rotation=90)

    # Bottom strip: 0.5 Hz temporal modulation envelope s(t) = sin(pi(t-30))
    ax_s = fig.add_subplot(gs[2, :])
    t = np.linspace(26, 49, 600)
    s = np.where((t >= 30.0) & (t < 45.0), np.sin(np.pi * (t - 30.0)), 0.0)
    ax_s.axvspan(30, 45, color=C_YEL, alpha=0.14)
    ax_s.axhline(0, color="#94A3B8", lw=0.7, ls=":")
    ax_s.plot(t, s, color=C_RED, lw=1.6)
    ax_s.set_xlim(26, 49)
    ax_s.set_ylim(-1.28, 1.28)
    ax_s.set_yticks([-1, 0, 1])
    ax_s.set_ylabel(r"$s(t)$", fontsize=8.4)
    ax_s.set_xlabel(r"Sequence time $t$ (s) — Coherent temporal carrier $s(t) = \sin(\pi(t-30))$ on $[30, 45)$ s ($f_0 = 0.5$ Hz, 7.5 cycles)", fontsize=8.0)
    ax_s.spines["top"].set_visible(False)
    ax_s.spines["right"].set_visible(False)
    ax_s.text(28.0, 0.45, "Pass-through\n(unmodified)", ha="center", va="center", fontsize=7.0, color="#475569")
    ax_s.text(47.0, 0.45, "Pass-through\n(unmodified)", ha="center", va="center", fontsize=7.0, color="#475569")

    fig.subplots_adjust(left=0.045, right=0.99, top=0.95, bottom=0.08)
    fig.savefig(OUT_DIR / "Figure_stimuli_schematic.png", dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(OUT_DIR / "Figure_stimuli_schematic.pdf", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("[Saved] Figure_stimuli_schematic.png & Figure_stimuli_schematic.pdf")


if __name__ == "__main__":
    main()
