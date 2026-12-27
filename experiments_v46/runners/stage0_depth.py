#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Stage 0 for the H-pool content-family screen (fog / Gaussian / translation).
Run on the VM with ROS Noetic sourced.

Outputs, under /home/nano/experiments/h_20261126/stage0/:
  - depth_frame_<t>.npy / depth_vis_<t>.png       : LiDAR-projected depth for 3 certificate frames
  - stage0_frame_<t>.png                          : image | depth | fog physical | Gaussian | translation
  - stage0_fog_grid.png                           : 3 frames x (clean, fog p0.07/0.04/0.02, fog inverse 0.04)
  - stage0_gauss_grid.png                         : 3 frames x (clean, sigma 5/10/15)
  - stage0_trans_grid.png                         : 3 frames x (clean, dx 10/20)
  - depth_window.bin                              : 20 depth maps in [30,32) for the injector smoke
  - stage0_certificate.json                       : metrics and file manifest
"""

import json
import math
import os
import struct
import sys

import cv2
import numpy as np
import rosbag
import rospy
import sensor_msgs.point_cloud2 as pc2

BAG = "/home/nano/datasets/HILTI22/exp14_basement_2.bag"
OUT = "/home/nano/experiments/h_20261126/stage0"
os.makedirs(OUT, exist_ok=True)

# HILTI22 LiDAR->camera (Rcl/Pcl from fast_livo/config/HILTI22_select10.yaml)
RCL = np.array(
    [
        [-0.999926, -0.00670802, 0.0101073],
        [-0.0100912, -0.00242564, -0.999946],
        [0.00673218, -0.999975, 0.00235777],
    ],
    dtype=np.float64,
)
PCL = np.array([-0.0549762, 0.0675401, -0.0520599], dtype=np.float64)

# EquidistantCamera from camera_fisheye_HILTI22.yaml
FX, FY = 351.31400364193297, 351.4911744656785
CX, CY = 367.8522793375995, 253.8402144980996
K1, K2, K3, K4 = (
    -0.03696737352869157,
    -0.008917880497032812,
    0.008912969593422046,
    -0.0037685977496087313,
)

TARGETS = [31.0, 37.5, 44.0]
WINDOW = (30.0, 32.0)
A = 200.0
FOG = [("physical", 0.07), ("physical", 0.04), ("physical", 0.02), ("inverse", 0.04)]
GAUSS = [15, 10, 5]
TRANS = [20, 10]
STRIDE = 4
PHASE = 0

try:
    from scipy.ndimage import distance_transform_edt

    HAVE_SCIPY = True
except Exception:
    HAVE_SCIPY = False


def log(*a):
    print(*a, flush=True)


def decode_image(msg):
    data = np.frombuffer(msg.data, dtype=np.uint8)
    if msg.encoding == "mono8":
        img = data.reshape(msg.height, msg.width)
    elif msg.encoding in ("rgb8", "bgr8"):
        img = data.reshape(msg.height, msg.width, 3)
        img = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY if msg.encoding == "rgb8" else cv2.COLOR_BGR2GRAY)
    else:
        raise RuntimeError("unsupported encoding %s" % msg.encoding)
    return np.ascontiguousarray(img)


def project_points(points):
    p = points @ RCL.T + PCL
    z = p[:, 2]
    ok = z > 0.1
    p = p[ok]
    z = z[ok]
    if p.shape[0] == 0:
        return np.zeros(0), np.zeros(0), np.zeros(0)
    uv = p[:, :2] / z[:, None]
    r = np.linalg.norm(uv, axis=1)
    theta = np.arctan(r)
    t2 = theta * theta
    theta_d = theta * (1.0 + K1 * t2 + K2 * t2 * t2 + K3 * t2 * t2 * t2 + K4 * t2 * t2 * t2 * t2)
    scale = np.ones_like(r)
    m = r > 1e-8
    scale[m] = theta_d[m] / r[m]
    u = FX * uv[:, 0] * scale + CX
    v = FY * uv[:, 1] * scale + CY
    return u, v, z


def depth_from_scan(points, w, h):
    u, v, z = project_points(points)
    if u.size == 0:
        return np.full((h, w), np.inf, np.float32), 0.0
    ui = np.round(u).astype(np.int32)
    vi = np.round(v).astype(np.int32)
    inside = (ui >= 0) & (ui < w) & (vi >= 0) & (vi < h)
    ui, vi, z = ui[inside], vi[inside], z[inside]
    if ui.size == 0:
        return np.full((h, w), np.inf, np.float32), 0.0
    depth = np.full(h * w, np.inf, np.float32)
    np.minimum.at(depth, vi * w + ui, z.astype(np.float32))
    depth = depth.reshape(h, w)
    return depth, float(np.isfinite(depth).mean())


def fill_depth(depth, w, h):
    hole = ~np.isfinite(depth)
    if HAVE_SCIPY:
        ind = distance_transform_edt(hole, return_distances=False, return_indices=True)
        filled = depth[tuple(ind)]
    else:
        # fallback: iterative nearest fill (3x3), bounded
        filled = depth.copy()
        valid = np.isfinite(filled)
        for _ in range(50):
            if valid.all():
                break
            blur = cv2.blur(np.where(valid, filled, 0).astype(np.float32), (3, 3))
            cnt = cv2.blur(valid.astype(np.float32), (3, 3))
            cand = (~valid) & (cnt > 0)
            filled[cand] = (blur / np.maximum(cnt, 1e-6))[cand]
            valid = np.isfinite(filled)
        if not np.isfinite(filled).all():
            filled[~np.isfinite(filled)] = 30.0
    return np.clip(filled, 0.5, 30.0).astype(np.float32)


def fog(img, depth, beta, direction, airlight=A):
    d = np.clip(depth, 0.5, 30.0).astype(np.float32)
    if direction == "physical":
        t = np.exp(-beta * d)
    else:
        t = 1.0 - np.exp(-beta * d)
    t = np.clip(t, 0.05, 0.95)
    out = img.astype(np.float32) * t + airlight * (1.0 - t)
    return np.clip(out, 0, 255).astype(np.uint8)


def gauss(img, sigma):
    return cv2.GaussianBlur(img, (0, 0), float(sigma))


def translate(img, dx):
    m = np.float32([[1, 0, dx], [0, 1, 0]])
    return cv2.warpAffine(img, m, (img.shape[1], img.shape[0]), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def metrics(img):
    g = img.astype(np.uint8)
    lap = float(cv2.Laplacian(g, cv2.CV_64F).var())
    gf = g.astype(np.float32)
    m = cv2.blur(gf, (15, 15))
    m2 = cv2.blur(gf * gf, (15, 15))
    lc = float(np.mean(np.sqrt(np.maximum(m2 - m * m, 0.0))))
    hp = gf - cv2.GaussianBlur(gf, (0, 0), 1.2)
    noise = float(np.std(hp))
    clip = float(np.mean((g <= 1) | (g >= 254)))
    hist = np.bincount(g.ravel(), minlength=256).astype(np.float64)
    p = hist / max(hist.sum(), 1.0)
    ent = float(-np.sum(p[p > 0] * np.log2(p[p > 0])))
    pts = cv2.goodFeaturesToTrack(g, maxCorners=1000, qualityLevel=0.01, minDistance=5)
    feats = 0 if pts is None else int(len(pts))
    return {
        "laplacian_var": lap,
        "local_contrast": lc,
        "noise": noise,
        "clipping": clip,
        "entropy": ent,
        "features": feats,
        "mean": float(g.mean()),
        "std": float(g.std()),
    }


def label(img, text):
    out = img.copy()
    if out.ndim == 2:
        out = cv2.cvtColor(out, cv2.COLOR_GRAY2BGR)
    cv2.rectangle(out, (0, 0), (out.shape[1], 22), (0, 0, 0), -1)
    cv2.putText(out, text, (5, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
    return out


def grid(tiles):
    h, w = tiles[0].shape[:2]
    return cv2.hconcat(tiles)


def main():
    log("scipy:", HAVE_SCIPY)
    bag = rosbag.Bag(BAG, "r")
    start = bag.get_start_time()
    log("bag start", start)
    first_stamp = None
    stamps = []
    for _, msg, t in bag.read_messages(topics=["/alphasense/cam0/image_raw"]):
        s = msg.header.stamp.to_sec()
        if first_stamp is None:
            first_stamp = s
        stamps.append(s)
    log("images:", len(stamps), "first", first_stamp)
    selected = stamps[::STRIDE]
    log("selected:", len(selected))

    def t_rel(s):
        return s - first_stamp

    win_frames = [s for s in selected if WINDOW[0] <= t_rel(s) < WINDOW[1]]
    log("window frames:", len(win_frames), t_rel(win_frames[0]) if win_frames else None, t_rel(win_frames[-1]) if win_frames else None)

    target_frames = []
    for tt in TARGETS:
        best = min(selected, key=lambda s: abs(t_rel(s) - tt))
        target_frames.append(best)
    log("targets:", [(round(t_rel(s), 3), s) for s in target_frames])

    def read_nearest(stamp):
        im = None
        lid = None
        for _, msg, _ in bag.read_messages(
            topics=["/alphasense/cam0/image_raw", "/hesai/pandar"],
            start_time=rospy.Time.from_sec(stamp - 0.30),
            end_time=rospy.Time.from_sec(stamp + 0.30),
        ):
            if msg._type == "sensor_msgs/Image":
                s = msg.header.stamp.to_sec()
                if im is None or abs(s - stamp) < abs(im[0] - stamp):
                    im = (s, msg)
            elif msg._type == "sensor_msgs/PointCloud2":
                s = msg.header.stamp.to_sec()
                if lid is None or abs(s - stamp) < abs(lid[0] - stamp):
                    lid = (s, msg)
        return im, lid

    summary = {"bag": BAG, "bag_start": start, "args": {"targets": TARGETS, "window": WINDOW, "fog": FOG, "gauss": GAUSS, "trans": TRANS, "stride": STRIDE, "phase": PHASE}, "frames": [], "window": []}

    # 20 window depth maps for the injector smoke
    win_maps = []
    win_stamps = []
    for s in win_frames:
        im, lid = read_nearest(s)
        if im is None or lid is None:
            log("skip window frame", t_rel(s), "image", im is not None, "lidar", lid is not None)
            continue
        img = decode_image(im[1])
        pts = np.array(list(pc2.read_points(lid[1], field_names=("x", "y", "z", "intensity"), skip_nans=True)), dtype=np.float32)
        depth, cov = depth_from_scan(pts[:, :3], img.shape[1], img.shape[0])
        filled = fill_depth(depth, img.shape[1], img.shape[0])
        win_maps.append(filled)
        win_stamps.append(im[0])
        summary["window"].append({"stamp": im[0], "t_rel": t_rel(im[0]), "raw_coverage": cov, "lidar_stamp": lid[0], "depth_p50": float(np.median(filled)), "depth_p95": float(np.percentile(filled, 95))})
    if win_maps:
        n = len(win_maps)
        h, w = win_maps[0].shape
        with open(os.path.join(OUT, "depth_window.bin"), "wb") as f:
            f.write(b"HIFOG1")
            f.write(struct.pack("<iii", n, w, h))
            for s in win_stamps:
                f.write(struct.pack("<d", s))
            for d in win_maps:
                f.write(np.asarray(d, dtype=np.float32).tobytes())
        log("wrote depth_window.bin", n, w, h)

    # 3 certificate frames
    for idx, s in enumerate(target_frames):
        im, lid = read_nearest(s)
        if im is None or lid is None:
            log("ERROR missing frame", idx)
            continue
        img = decode_image(im[1])
        pts = np.array(list(pc2.read_points(lid[1], field_names=("x", "y", "z", "intensity"), skip_nans=True)), dtype=np.float32)
        depth, cov = depth_from_scan(pts[:, :3], img.shape[1], img.shape[0])
        filled = fill_depth(depth, img.shape[1], img.shape[0])
        np.save(os.path.join(OUT, "depth_frame_%d.npy" % idx), filled)
        dv = np.clip(filled / 30.0 * 255.0, 0, 255).astype(np.uint8)
        dv = cv2.applyColorMap(dv, cv2.COLORMAP_TURBO)
        cv2.imwrite(os.path.join(OUT, "depth_vis_%d.png" % idx), dv)

        rec = {"idx": idx, "t_rel": t_rel(im[0]), "stamp": im[0], "lidar_stamp": lid[0], "raw_coverage": cov, "depth_p5": float(np.percentile(filled, 5)), "depth_p50": float(np.median(filled)), "depth_p95": float(np.percentile(filled, 95)), "clean": metrics(img), "fog": {}, "gauss": {}, "trans": {}, "synth": {}}
        for name, beta in FOG:
            out = fog(img, filled, beta, name)
            key = "%s_%.2f" % (name, beta)
            rec["fog"][key] = metrics(out)
            cv2.imwrite(os.path.join(OUT, "fog_%d_%s.png" % (idx, key)), out)
        for sg in GAUSS:
            out = gauss(img, sg)
            rec["gauss"][str(sg)] = metrics(out)
            cv2.imwrite(os.path.join(OUT, "gauss_%d_%d.png" % (idx, sg)), out)
        for dx in TRANS:
            out = translate(img, dx)
            rec["trans"][str(dx)] = metrics(out)
            cv2.imwrite(os.path.join(OUT, "trans_%d_%d.png" % (idx, dx)), out)
        yy = np.arange(img.shape[0], dtype=np.float32)[:, None]
        d_syn = 2.0 + 23.0 * (1.0 - yy / max(1.0, img.shape[0] - 1.0))
        for name, beta in FOG:
            out = fog(img, d_syn, beta, name)
            key = "%s_%.2f" % (name, beta)
            rec["synth"][key] = metrics(out)
            cv2.imwrite(os.path.join(OUT, "synth_fog_%d_%s.png" % (idx, key)), out)
        summary["frames"].append(rec)
        log("frame", idx, "t_rel", round(t_rel(im[0]), 3), "coverage", round(cov, 4))

        tiles = [
            label(img, "clean t=%.1f" % t_rel(im[0])),
            label(dv, "LiDAR depth"),
            label(fog(img, d_syn, 0.04, "physical"), "fog syn phys b=0.04"),
            label(gauss(img, 10), "gauss s=10"),
            label(translate(img, 20), "trans dx=20"),
        ]
        cv2.imwrite(os.path.join(OUT, "stage0_frame_%d.png" % idx), grid(tiles))

    # fog grid
    if summary["frames"]:
        tiles = []
        for rec in summary["frames"]:
            i = rec["idx"]
            row = [label(cv2.imread(os.path.join(OUT, "fog_%d_%s.png" % (i, "%s_%.2f" % (n, b))), cv2.IMREAD_GRAYSCALE), "%s b=%.2f" % (n, b)) for n, b in FOG]
            tiles.append(cv2.hconcat(row))
        cv2.imwrite(os.path.join(OUT, "stage0_fog_grid.png"), cv2.vconcat(tiles))
        tiles = []
        for rec in summary["frames"]:
            i = rec["idx"]
            row = [label(cv2.imread(os.path.join(OUT, "synth_fog_%d_%s.png" % (i, "%s_%.2f" % (n, b))), cv2.IMREAD_GRAYSCALE), "syn %s b=%.2f" % (n, b)) for n, b in FOG]
            tiles.append(cv2.hconcat(row))
        cv2.imwrite(os.path.join(OUT, "stage0_synth_fog_grid.png"), cv2.vconcat(tiles))
        tiles = []
        for rec in summary["frames"]:
            i = rec["idx"]
            row = [label(cv2.imread(os.path.join(OUT, "gauss_%d_%d.png" % (i, sg)), cv2.IMREAD_GRAYSCALE), "gauss s=%d" % sg) for sg in GAUSS]
            tiles.append(cv2.hconcat(row))
        cv2.imwrite(os.path.join(OUT, "stage0_gauss_grid.png"), cv2.vconcat(tiles))
        tiles = []
        for rec in summary["frames"]:
            i = rec["idx"]
            row = [label(cv2.imread(os.path.join(OUT, "trans_%d_%d.png" % (i, dx)), cv2.IMREAD_GRAYSCALE), "trans dx=%d" % dx) for dx in TRANS]
            tiles.append(cv2.hconcat(row))
        cv2.imwrite(os.path.join(OUT, "stage0_trans_grid.png"), cv2.vconcat(tiles))

    with open(os.path.join(OUT, "stage0_certificate.json"), "w") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    bag.close()
    log("done")


if __name__ == "__main__":
    main()
