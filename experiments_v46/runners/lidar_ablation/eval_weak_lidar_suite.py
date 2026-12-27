#!/usr/bin/env python3
"""
Comprehensive unified evaluator for weak-LiDAR stiffness & sparsity ablation cohorts.
Runs on nano VM (Python 3 + numpy).
Matches exact mathematical definitions of verify_stats_and_export_fig_data.py.
"""
import os, sys, math, csv, json
from itertools import combinations
import numpy as np

RUNS_H = "/home/nano/experiments/h_20261126/runs"
RUNS_WC = "/home/nano/experiments/h_20261126/lidar_ablation"
GT_PATH = "/home/nano/datasets/HILTI22/exp14_basement_2_imu.txt"

# Paraxial angular input for 2 px horizontal shift on HILTI22 cam0 (fx = 351.0 px -> atan(2/351) = 0.3265 deg)
PARAXIAL_2PX_DEG = math.degrees(math.atan2(2.0, 351.0))


def quat_to_R(q):
    x, y, z, w = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    n = np.sqrt(x * x + y * y + z * z + w * w)
    x, y, z, w = x / n, y / n, z / n, w / n
    R = np.empty(q.shape[:-1] + (3, 3))
    R[..., 0, 0] = 1 - 2 * (y * y + z * z)
    R[..., 0, 1] = 2 * (x * y - z * w)
    R[..., 0, 2] = 2 * (x * z + y * w)
    R[..., 1, 0] = 2 * (x * y + z * w)
    R[..., 1, 1] = 1 - 2 * (x * x + z * z)
    R[..., 1, 2] = 2 * (y * z - x * w)
    R[..., 2, 0] = 2 * (x * z - y * w)
    R[..., 2, 1] = 2 * (y * z + x * w)
    R[..., 2, 2] = 1 - 2 * (x * x + y * y)
    return R


def log_so3(R):
    tr = np.clip((R[:, 0, 0] + R[:, 1, 1] + R[:, 2, 2] - 1.0) / 2.0, -1.0, 1.0)
    theta = np.arccos(tr)
    w = np.stack(
        [R[:, 2, 1] - R[:, 1, 2], R[:, 0, 2] - R[:, 2, 0], R[:, 1, 0] - R[:, 0, 1]],
        axis=-1,
    )
    scale = np.where(
        theta < 1e-6, 0.5, theta / (2.0 * np.sin(np.where(theta < 1e-6, 1.0, theta)))
    )
    return w * scale[:, None]


def umeyama_se3(P, Q):
    muP, muQ = P.mean(axis=0), Q.mean(axis=0)
    H = (P - muP).T @ (Q - muQ)
    U, _, Vt = np.linalg.svd(H)
    R = Vt.T @ U.T
    if np.linalg.det(R) < 0:
        Vt[-1, :] *= -1
        R = Vt.T @ U.T
    return R, muQ - R @ muP


def load_tum(fp):
    arr = np.loadtxt(fp)
    return arr[:, 0], arr[:, 1:4], arr[:, 4:8]


def sturm_rpe(tr, p, eR, gp, gR, R_B, t_start, t_end, delta_t):
    mask = (tr >= t_start) & (tr < t_end)
    idx_list = np.where(mask)[0]
    errs = []
    n = len(tr)
    for i in idx_list:
        j = int(np.searchsorted(tr, tr[i] + delta_t))
        cand = []
        if j < n:
            cand.append(j)
        if j > 0:
            cand.append(j - 1)
        if not cand:
            continue
        best_j = min(cand, key=lambda idx: abs((tr[idx] - tr[i]) - delta_t))
        if abs((tr[best_j] - tr[i]) - delta_t) < 0.06:
            dp_e = eR[i].T @ (p[best_j] - p[i])
            dp_g = gR[i].T @ (gp[best_j] - gp[i])
            errs.append(np.linalg.norm(R_B.T @ dp_e - dp_g) * 1000.0)
    return float(np.sqrt(np.mean(np.square(errs)))) if errs else float("nan")


def load_safety(run_dir):
    fp = os.path.join(run_dir, "safety_risk.csv")
    cols = ["t_vio", "photo_z", "lidar_res_med", "dpos", "drot_deg", "d2", "cov_tr_pos", "lidar_pts", "n_eff_pts"]
    data = {c: [] for c in cols}
    with open(fp) as f:
        for r in csv.DictReader(f):
            try:
                tv = float(r["t_vio"])
            except Exception:
                continue
            if not math.isfinite(tv):
                continue
            data["t_vio"].append(tv)
            for c in cols[1:]:
                try:
                    v = float(r[c])
                    data[c].append(v if math.isfinite(v) else float("nan"))
                except Exception:
                    data[c].append(float("nan"))
    for c in cols:
        data[c] = np.array(data[c], dtype=float)
    if len(data["t_vio"]) > 0 and data["t_vio"][0] > 1e6:
        data["t_vio"] -= data["t_vio"][0]
    data["dpos"] *= 1000.0
    data["lidar_res_med"] *= 1000.0
    return data


def spectral_feats(t, y):
    x = t - t[0]
    p = np.polyfit(x, y, 1)
    yd = y - np.polyval(p, x)
    freqs = np.arange(0.20, 4.501, 0.05)
    N = len(yd)
    amps = np.array([2.0 / N * np.abs(np.sum(yd * np.exp(-2j * np.pi * f * x))) for f in freqs])
    amp_1hz = float(2.0 / N * np.abs(np.sum(yd * np.exp(-2j * np.pi * 1.0 * x))))
    return amp_1hz, float(np.max(amps)), float(np.max(amps) / np.median(amps))


def extract_win_metrics(d, t0=30.0, W=15.0):
    m = (d["t_vio"] >= t0) & (d["t_vio"] < t0 + W)
    if np.sum(m) < 100:
        return None
    tw = d["t_vio"][m]
    pz = d["photo_z"][m]; pz = pz[np.isfinite(pz)]
    lr = d["lidar_res_med"][m]; lr = lr[np.isfinite(lr)]
    dp_m = np.isfinite(d["dpos"][m])
    dp = d["dpos"][m][dp_m]; tw_dp = tw[dp_m]
    dr_m = np.isfinite(d["drot_deg"][m])
    dr = d["drot_deg"][m][dr_m]; tw_dr = tw[dr_m]
    d2 = d["d2"][m]; d2 = d2[np.isfinite(d2)]
    ddp = np.abs(np.diff(dp))
    ddr = np.abs(np.diff(dr))
    dp_1hz, dp_blind, _ = spectral_feats(tw_dp, dp)
    _, dr_blind, dr_white = spectral_feats(tw_dr, dr)
    cov_p = d["cov_tr_pos"][m]; cov_p = cov_p[np.isfinite(cov_p)]
    lpts = d["lidar_pts"][m]; lpts = lpts[np.isfinite(lpts)]
    neff = d["n_eff_pts"][m]; neff = neff[np.isfinite(neff)]
    return {
        "n_frames": int(np.sum(m)),
        "frames": {"pz": pz, "lr": lr, "dr": dr, "ddr": ddr, "dp": dp, "ddp": ddp, "d2": d2},
        "run": {
            "pz_med": float(np.median(pz)),
            "lr_med": float(np.median(lr)),
            "ddp_med": float(np.median(ddp)),
            "dr_p95": float(np.percentile(dr, 95)),
            "d2_p95": float(np.percentile(d2, 95)),
            "d2_max": float(np.max(d2)),
            "dp_1hz": dp_1hz,
            "dp_blind": dp_blind,
            "dr_blind_mdeg": dr_blind * 1000.0,
            "dr_white": dr_white,
            "sigma_pos_mm": float(np.sqrt(np.median(cov_p) / 3.0) * 1000.0) if len(cov_p) else float("nan"),
            "lidar_pts_med": float(np.median(lpts)) if len(lpts) else float("nan"),
            "n_eff_pts_med": float(np.median(neff)) if len(neff) else float("nan"),
        },
    }


def eval_single_run(run_dir, gt_t, gt_p, gt_q):
    traj_fp = os.path.join(run_dir, "exp14.txt")
    if not os.path.exists(traj_fp):
        return None
    rj_fp = os.path.join(run_dir, "run.json")
    rj = json.load(open(rj_fp)) if os.path.exists(rj_fp) else {}

    t, p, q = load_tum(traj_fp)
    tr = t - t[0]
    valid = (t >= gt_t[0]) & (t <= gt_t[-1])
    t, tr, p, q = t[valid], tr[valid], p[valid], q[valid]
    gp = np.column_stack([np.interp(t, gt_t, gt_p[:, i]) for i in range(3)])
    idx_gt = np.clip(np.searchsorted(gt_t, t), 0, len(gt_t) - 1)
    gR = quat_to_R(gt_q[idx_gt])
    eR = quat_to_R(q)

    m20 = (tr >= 20.0) & (tr < 30.0)
    R_al, t_al = umeyama_se3(p[m20], gp[m20])
    p_al = (R_al @ p.T).T + t_al

    m30 = (tr >= 30.0) & (tr < 45.0)
    ew = p_al[m30] - gp[m30]
    eb = np.einsum("nji,nj->ni", gR[m30], ew)
    tw = tr[m30] - 30.0
    cb = []
    for a in range(3):
        coef = np.polyfit(tw, eb[:, a], 1)
        ed = eb[:, a] - np.polyval(coef, tw)
        cb.append(2.0 / len(ed) * np.sum(ed * np.exp(-2j * np.pi * 0.5 * tw)) * 1000.0)
    cb = np.array(cb)

    R_al_e = np.einsum("ij,njk->nik", R_al, eR)
    R_diff_20 = np.einsum("nji,njk->nik", R_al_e[m20], gR[m20])
    U, _, Vt = np.linalg.svd(R_diff_20.mean(axis=0))
    R_B = U @ Vt
    if np.linalg.det(R_B) < 0:
        U[:, -1] *= -1
        R_B = U @ Vt
    R_err = np.einsum("nji,njk->nik", gR[m30], np.einsum("nij,jk->nik", R_al_e[m30], R_B))
    rotvec_deg = log_so3(R_err) * (180.0 / np.pi)
    ca = []
    for a in range(3):
        coef = np.polyfit(tw, rotvec_deg[:, a], 1)
        ed = rotvec_deg[:, a] - np.polyval(coef, tw)
        ca.append(2.0 / len(ed) * np.sum(ed * np.exp(-2j * np.pi * 0.5 * tw)))
    ca = np.array(ca)

    ape30 = float(np.sqrt(np.mean(np.sum(ew ** 2, axis=1))) * 1000.0)
    ape20 = float(np.sqrt(np.mean(np.sum((p_al[m20] - gp[m20]) ** 2, axis=1))) * 1000.0)
    rpe_placebo_05 = sturm_rpe(tr, p, eR, gp, gR, R_B, 20.0, 30.0, 0.5)
    rpe_placebo_10 = sturm_rpe(tr, p, eR, gp, gR, R_B, 20.0, 30.0, 1.0)
    sturm05 = sturm_rpe(tr, p, eR, gp, gR, R_B, 30.0, 45.0, 0.5)
    sturm20 = sturm_rpe(tr, p, eR, gp, gR, R_B, 30.0, 45.0, 2.0)

    saf = load_safety(run_dir)
    wm30 = extract_win_metrics(saf, 30.0, 15.0)

    # Sliding window (t0 = 10..55 s, 1 s stride)
    t0_grid = list(range(10, 56, 1))
    slide_dr_white = []
    slide_ddp_med = []
    for t0 in t0_grid:
        wm = extract_win_metrics(saf, float(t0), 15.0)
        slide_dr_white.append(wm["run"]["dr_white"] if wm else float("nan"))
        slide_ddp_med.append(wm["run"]["ddp_med"] if wm else float("nan"))

    return {
        "valid": rj.get("valid", True),
        "rows": len(t),
        "injection_events": rj.get("injection_events", None),
        "n_frames_30_45": wm30["n_frames"] if wm30 else 0,
        "ape20_mm": ape20,
        "ape30_mm": ape30,
        "rpe_placebo_05_mm": rpe_placebo_05,
        "rpe_placebo_10_mm": rpe_placebo_10,
        "sturm05_mm": sturm05,
        "sturm20_mm": sturm20,
        "cb_mm": cb,
        "ca_deg": ca,
        "wm30": wm30,
        "slide_dr_white": slide_dr_white,
        "slide_ddp_med": slide_ddp_med,
    }


def auroc(pos, neg):
    pos, neg = np.asarray(pos, dtype=float), np.asarray(neg, dtype=float)
    pos, neg = pos[np.isfinite(pos)], neg[np.isfinite(neg)]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    return float(sum(np.sum(p > neg) + 0.5 * np.sum(p == neg) for p in pos) / (len(pos) * len(neg)))


def perm_scalar_twosided(pos, neg):
    pos, neg = np.asarray(pos, dtype=float), np.asarray(neg, dtype=float)
    all_v = np.concatenate([pos, neg])
    n_p, n_c = len(pos), len(neg)
    obs = abs(float(np.mean(pos) - np.mean(neg)))
    tot = ge = 0
    s_all = float(np.sum(all_v))
    for idx in combinations(range(len(all_v)), n_p):
        tot += 1
        sp = float(np.sum(all_v[list(idx)]))
        diff = abs(sp / n_p - (s_all - sp) / n_c)
        if diff >= obs - 1e-12:
            ge += 1
    return ge / tot


def perm_vector_mean_diff(pos_vecs, neg_vecs):
    """Exact permutation test on raw complex vectors: T = ||mean(P) - mean(C)||_2."""
    P = np.asarray(pos_vecs)
    C = np.asarray(neg_vecs)
    if P.ndim == 1:
        P = P[:, None]
        C = C[:, None]
    X = np.vstack([P, C])
    n_p, n_c, n = len(P), len(C), len(X)
    obs = float(np.linalg.norm(P.mean(axis=0) - C.mean(axis=0)))
    tot = ge = 0
    X_sum = X.sum(axis=0)
    for idx in combinations(range(n), n_p):
        tot += 1
        p_sum = X[list(idx)].sum(axis=0)
        c_sum = X_sum - p_sum
        stat = float(np.linalg.norm(p_sum / n_p - c_sum / n_c))
        if stat >= obs - 1e-12:
            ge += 1
    return ge / tot, obs


def perm_inside_loo_diff(pos_vecs, neg_vecs):
    """Exact permutation test where control mean subtraction is recomputed inside every permutation draw."""
    P = np.asarray(pos_vecs)
    C = np.asarray(neg_vecs)
    if P.ndim == 1:
        P = P[:, None]
        C = C[:, None]
    X = np.vstack([P, C])
    n_p, n_c, n = len(P), len(C), len(X)
    if n_c < 2:
        return float("nan"), float("nan")
    def calc_stat(p_idx):
        p_mask = np.zeros(n, dtype=bool)
        p_mask[list(p_idx)] = True
        Xp, Xc = X[p_mask], X[~p_mask]
        c_mean = Xc.mean(axis=0)
        dp = np.linalg.norm(Xp - c_mean[None, :], axis=1).mean()
        dc = (n_c / (n_c - 1.0)) * np.linalg.norm(Xc - c_mean[None, :], axis=1).mean()
        return float(dp - dc)
    obs = calc_stat(range(n_p))
    tot = ge = 0
    for idx in combinations(range(n), n_p):
        tot += 1
        if calc_stat(idx) >= obs - 1e-12:
            ge += 1
    return ge / tot, obs


def summarize_cohort(name, root, c_tags, t_tags, gt_t, gt_p, gt_q, meta=None):
    c_runs = []
    t_runs = []
    for tag in c_tags:
        r = eval_single_run(os.path.join(root, tag), gt_t, gt_p, gt_q)
        if r is not None:
            r["tag"] = tag
            c_runs.append(r)
    for tag in t_tags:
        r = eval_single_run(os.path.join(root, tag), gt_t, gt_p, gt_q)
        if r is not None:
            r["tag"] = tag
            t_runs.append(r)

    if not c_runs or not t_runs:
        return None

    print(f"\n==================== {name} ({len(t_runs)} vs {len(c_runs)}) ====================")
    for grp, lst in [("CTRL", c_runs), ("2PX ", t_runs)]:
        for r in lst:
            wm = r["wm30"]["run"]
            print(
                f"  [{grp}] {r['tag']:22s} | valid={str(r['valid']):5s} "
                f"ev={str(r['injection_events']):>3s} n30={r['n_frames_30_45']:3d} "
                f"| sigP={wm['sigma_pos_mm']:4.2f}mm lpts={wm['lidar_pts_med']:5.0f} "
                f"| plac05={r['rpe_placebo_05_mm']:4.2f} APE30={r['ape30_mm']:6.2f}mm S05={r['sturm05_mm']:5.2f}mm "
                f"| pz={wm['pz_med']:4.2f} d2max={wm['d2_max']:6.1f} drW={wm['dr_white']:4.2f}"
            )

    cb_c = np.array([r["cb_mm"] for r in c_runs])
    cb_t = np.array([r["cb_mm"] for r in t_runs])
    ca_c = np.array([r["ca_deg"] for r in c_runs])
    ca_t = np.array([r["ca_deg"] for r in t_runs])

    mc_cb = cb_c.mean(axis=0)
    mc_ca = ca_c.mean(axis=0)
    dcb_t = cb_t - mc_cb[None, :]
    dca_t = ca_t - mc_ca[None, :]

    n_c = len(c_runs)
    if n_c >= 2:
        y_ctrl = [float(abs(cb_c[i, 1] - (cb_c[:, 1].sum() - cb_c[i, 1]) / (n_c - 1))) for i in range(n_c)]
        yaw_ctrl_mdeg = [
            float(abs(ca_c[i, 2] - (ca_c[:, 2].sum() - ca_c[i, 2]) / (n_c - 1)) * 1000.0)
            for i in range(n_c)
        ]
    else:
        y_ctrl, yaw_ctrl_mdeg = [], []

    y_pert = [float(abs(v)) for v in dcb_t[:, 1]]
    yaw_pert_mdeg = [float(abs(v) * 1000.0) for v in dca_t[:, 2]]

    coh_y_mm = float(abs(np.mean(dcb_t[:, 1])))
    coh_body_mm = float(np.linalg.norm(np.mean(dcb_t, axis=0)))
    coh_yaw_deg = float(abs(np.mean(dca_t[:, 2])))
    coh_att_deg = float(np.linalg.norm(np.mean(dca_t, axis=0)))
    R_y = float(abs(np.mean(dcb_t[:, 1] / np.abs(dcb_t[:, 1]))))
    R_yaw = float(abs(np.mean(dca_t[:, 2] / np.abs(dca_t[:, 2]))))
    transfer_pct = float(coh_yaw_deg / PARAXIAL_2PX_DEG * 100.0)
    atten_x = float(PARAXIAL_2PX_DEG / coh_yaw_deg) if coh_yaw_deg > 1e-9 else float("nan")

    sig_all = [r["wm30"]["run"]["sigma_pos_mm"] for r in c_runs + t_runs]
    lpts_all = [r["wm30"]["run"]["lidar_pts_med"] for r in c_runs + t_runs]
    sigma_pos_med = float(np.median(sig_all))
    lidar_pts_med = float(np.median(lpts_all))

    # Permutation tests (when n >= 2 each)
    if len(c_runs) >= 2 and len(t_runs) >= 2:
        p_vec_y, _ = perm_vector_mean_diff(cb_t[:, 1], cb_c[:, 1])
        p_loo_y, _ = perm_inside_loo_diff(cb_t[:, 1], cb_c[:, 1])
        p_vec_yaw, _ = perm_vector_mean_diff(ca_t[:, 2], ca_c[:, 2])
        p_loo_yaw, _ = perm_inside_loo_diff(ca_t[:, 2], ca_c[:, 2])
        p_ape = perm_scalar_twosided([r["ape30_mm"] for r in t_runs], [r["ape30_mm"] for r in c_runs])
        p_plac = perm_scalar_twosided(
            [r["rpe_placebo_05_mm"] for r in t_runs],
            [r["rpe_placebo_05_mm"] for r in c_runs],
        )
    else:
        p_vec_y = p_loo_y = p_vec_yaw = p_loo_yaw = p_ape = p_plac = float("nan")

    # 7 single-frame / lag-1 AUROCs
    f1_keys = ["pz", "lr", "dr", "ddr", "dp", "ddp", "d2"]
    f1_auroc = {}
    for k in f1_keys:
        neg = np.concatenate([r["wm30"]["frames"][k] for r in c_runs])
        pos = np.concatenate([r["wm30"]["frames"][k] for r in t_runs])
        f1_auroc[k] = auroc(pos, neg)

    # 15s aligned & online RunMax AUROCs
    run_keys = ["ddp_med", "dr_p95", "d2_p95", "dp_1hz", "dr_blind_mdeg", "dr_white"]
    run_auroc = {}
    for k in run_keys:
        neg = [r["wm30"]["run"][k] for r in c_runs]
        pos = [r["wm30"]["run"][k] for r in t_runs]
        run_auroc[k] = auroc(pos, neg)

    c_rm_white = [float(np.nanmax(r["slide_dr_white"])) for r in c_runs]
    t_rm_white = [float(np.nanmax(r["slide_dr_white"])) for r in t_runs]
    c_rm_ddp = [float(np.nanmax(r["slide_ddp_med"])) for r in c_runs]
    t_rm_ddp = [float(np.nanmax(r["slide_ddp_med"])) for r in t_runs]
    online_rm_white = auroc(t_rm_white, c_rm_white)
    online_rm_ddp = auroc(t_rm_ddp, c_rm_ddp)

    # Clean q95 threshold on this cohort's own clean sliding windows
    all_c_white = np.concatenate([np.array(r["slide_dr_white"], dtype=float) for r in c_runs])
    all_c_white = all_c_white[np.isfinite(all_c_white)]
    q95_white_self = float(np.percentile(all_c_white, 95))
    # Active-window [30, 45) dr_white median & min
    t_al_white = [r["wm30"]["run"]["dr_white"] for r in t_runs]
    c_al_white = [r["wm30"]["run"]["dr_white"] for r in c_runs]
    d2_max_pert = float(max(r["wm30"]["run"]["d2_max"] for r in t_runs))
    d2_max_ctrl = float(max(r["wm30"]["run"]["d2_max"] for r in c_runs))

    print(
        f"  -> sigma_pos={sigma_pos_med:.3f}mm | lpts={lidar_pts_med:.0f} | "
        f"coh_Y={coh_y_mm:.3f}mm (R={R_y:.4f}, p_vec={p_vec_y:.4f}, p_loo={p_loo_y:.4f}) | "
        f"coh_body={coh_body_mm:.3f}mm"
    )
    print(
        f"  -> coh_Yaw={coh_yaw_deg:.5f}deg ({coh_yaw_deg*1000:.2f}mdeg, R={R_yaw:.4f}, p_vec={p_vec_yaw:.4f}) | "
        f"transfer={transfer_pct:.2f}% (atten={atten_x:.1f}x) | APE_p={p_ape:.4f} Plac_p={p_plac:.4f}"
    )
    print(
        "  -> 1-frame AUROC: "
        + " ".join(f"{k}={f1_auroc[k]:.3f}" for k in f1_keys)
        + f" | range=[{min(f1_auroc.values()):.3f}, {max(f1_auroc.values()):.3f}]"
        + f" | d2_max(pert/ctrl)={d2_max_pert:.1f}/{d2_max_ctrl:.1f}"
    )
    print(
        f"  -> 15s aligned dr_white: ctrl_med={np.median(c_al_white):.2f} "
        f"vs pert_med={np.median(t_al_white):.2f} (AUROC={run_auroc['dr_white']:.3f}) | "
        f"Online RunMax AUROC: dr_white={online_rm_white:.3f}, "
        f"ddp_med={online_rm_ddp:.3f} (self q95={q95_white_self:.2f})"
    )

    return {
        "name": name,
        "meta": meta or {},
        "n_pert": len(t_runs),
        "n_ctrl": len(c_runs),
        "sigma_pos_mm": sigma_pos_med,
        "sigma_pos_per_run": sig_all,
        "lidar_pts_med": lidar_pts_med,
        "ape30_ctrl_mean_mm": float(np.mean([r["ape30_mm"] for r in c_runs])),
        "ape30_pert_mean_mm": float(np.mean([r["ape30_mm"] for r in t_runs])),
        "ape30_ctrl_runs_mm": [r["ape30_mm"] for r in c_runs],
        "ape30_pert_runs_mm": [r["ape30_mm"] for r in t_runs],
        "placebo05_ctrl_mean_mm": float(np.mean([r["rpe_placebo_05_mm"] for r in c_runs])),
        "placebo05_pert_mean_mm": float(np.mean([r["rpe_placebo_05_mm"] for r in t_runs])),
        "sturm05_ctrl_mean_mm": float(np.mean([r["sturm05_mm"] for r in c_runs])),
        "sturm05_pert_mean_mm": float(np.mean([r["sturm05_mm"] for r in t_runs])),
        "coh_y_mm": coh_y_mm,
        "coh_body_mm": coh_body_mm,
        "coh_yaw_deg": coh_yaw_deg,
        "coh_yaw_mdeg": coh_yaw_deg * 1000.0,
        "coh_att_deg": coh_att_deg,
        "R_y": R_y,
        "R_yaw": R_yaw,
        "transfer_pct": transfer_pct,
        "atten_x": atten_x,
        "y_ctrl": y_ctrl,
        "y_pert": y_pert,
        "yaw_ctrl_mdeg": yaw_ctrl_mdeg,
        "yaw_pert_mdeg": yaw_pert_mdeg,
        "p_vec_y": p_vec_y,
        "p_loo_y": p_loo_y,
        "p_vec_yaw": p_vec_yaw,
        "p_loo_yaw": p_loo_yaw,
        "p_ape": p_ape,
        "p_plac": p_plac,
        "f1_auroc": f1_auroc,
        "d2_max_pert": d2_max_pert,
        "d2_max_ctrl": d2_max_ctrl,
        "run_auroc": run_auroc,
        "dr_white_ctrl_aligned": c_al_white,
        "dr_white_pert_aligned": t_al_white,
        "online_rm_white_auroc": online_rm_white,
        "online_rm_ddp_auroc": online_rm_ddp,
        "q95_white_self": q95_white_self,
        "c_tags": [r["tag"] for r in c_runs],
        "t_tags": [r["tag"] for r in t_runs],
    }


def main():
    gt_t, gt_p, gt_q = load_tum(GT_PATH)
    out_json = sys.argv[1] if len(sys.argv) > 1 else "/tmp/weak_lidar_suite.json"

    cohorts = [
        (
            "nom_1x_6v8",
            RUNS_H,
            [f"h_exp14_ctrl_aa_r{i}" for i in range(1, 9)],
            [f"h_exp14_tosc15_2_b{i}" for i in range(4, 10)],
            {"group": "cov", "mult": 1.0, "pfn": 1, "dept": 0.02, "beam": 0.05},
        ),
        (
            "nom_1x_9v8",
            RUNS_H,
            [f"h_exp14_ctrl_aa_r{i}" for i in range(1, 9)],
            [f"h_exp14_tosc15_2_b{i}" for i in range(1, 10)],
            {"group": "cov", "mult": 1.0, "pfn": 1, "dept": 0.02, "beam": 0.05},
        ),
        (
            "cov_2p5x",
            RUNS_WC,
            [f"wc2p5_exp14_ctrl_r{i}" for i in range(1, 5)],
            [f"wc2p5_exp14_tosc2_b{i}" for i in range(1, 5)],
            {"group": "cov", "mult": 2.5, "pfn": 1, "dept": 0.05, "beam": 0.125},
        ),
        (
            "cov_5x",
            RUNS_WC,
            [f"wc_exp14_ctrl_r{i}" for i in range(1, 5)],
            [f"wc_exp14_tosc2_b{i}" for i in range(1, 5)],
            {"group": "cov", "mult": 5.0, "pfn": 1, "dept": 0.10, "beam": 0.25},
        ),
        (
            "cov_10x",
            RUNS_WC,
            [f"wc10_exp14_ctrl_r{i}" for i in range(1, 5)],
            [f"wc10_exp14_tosc2_b{i}" for i in range(1, 5)],
            {"group": "cov", "mult": 10.0, "pfn": 1, "dept": 0.20, "beam": 0.50},
        ),
        (
            "cov_20x",
            RUNS_WC,
            [f"wc20_exp14_ctrl_r{i}" for i in range(1, 5)],
            [f"wc20_exp14_tosc2_b{i}" for i in range(1, 5)],
            {"group": "cov", "mult": 20.0, "pfn": 1, "dept": 0.40, "beam": 1.00},
        ),
        (
            "sp_pfn2",
            RUNS_WC,
            [f"sp2_exp14_ctrl_r{i}" for i in range(1, 5)],
            [f"sp2_exp14_tosc2_b{i}" for i in range(1, 5)],
            {"group": "sparsity", "mult": 1.0, "pfn": 2, "dept": 0.02, "beam": 0.05},
        ),
        (
            "sp_pfn4",
            RUNS_WC,
            [f"sp4_exp14_ctrl_r{i}" for i in range(1, 5)],
            [f"sp4_exp14_tosc2_b{i}" for i in range(1, 5)],
            {"group": "sparsity", "mult": 1.0, "pfn": 4, "dept": 0.02, "beam": 0.05},
        ),
        (
            "sp_pfn8",
            RUNS_WC,
            [f"sp8_exp14_ctrl_r{i}" for i in range(1, 5)],
            [f"sp8_exp14_tosc2_b{i}" for i in range(1, 5)],
            {"group": "sparsity", "mult": 1.0, "pfn": 8, "dept": 0.02, "beam": 0.05},
        ),
    ]

    results = {}
    for name, root, ct, tt, meta in cohorts:
        res = summarize_cohort(name, root, ct, tt, gt_t, gt_p, gt_q, meta)
        if res is not None:
            results[name] = res

    with open(out_json, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nSaved {out_json} ({len(results)} cohorts).")


if __name__ == "__main__":
    main()
