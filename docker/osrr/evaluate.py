#!/usr/bin/env python3
"""Joint-trajectory error of a multi-agent estimate, and loop errors, on EuRoC.

evaluate.py ate  GT.txt EST.txt [EST.txt ...]
evaluate.py loops GT.txt backend.log

GT is EuRoC format (stamp[ns], x, y, z, qw, qx, qy, qz, ...). EST is TUM format.
All agents get ONE common alignment, as in the paper's joint-trajectory test.
"""
import json
import re
import sys

import numpy as np

MAX_DIFF = 0.01  # s, the default of evo


def load_gt(path):
    data = np.array([[float(v) for v in line.replace(",", " ").split()[:8]]
                     for line in open(path) if line[0] not in "#%\n"])
    data = data[np.argsort(data[:, 0])]
    return data[:, 0] * 1e-9, data[:, 1:4], data[:, 4:8]


def nearest(stamps, query):
    right = np.clip(np.searchsorted(stamps, query), 1, len(stamps) - 1)
    index = np.where(query - stamps[right - 1] < stamps[right] - query, right - 1, right)
    return index, np.abs(stamps[index] - query) <= MAX_DIFF


def align(source, target, with_scale):
    """Umeyama: target = s * R * source + t."""
    mean_s, mean_t = source.mean(0), target.mean(0)
    cov = (target - mean_t).T @ (source - mean_s) / len(source)
    u, d, vt = np.linalg.svd(cov)
    sign = np.diag([1, 1, np.sign(np.linalg.det(u) * np.linalg.det(vt))])
    rot = u @ sign @ vt
    scale = np.trace(np.diag(d) @ sign) / ((source - mean_s) ** 2).sum(1).mean() if with_scale else 1.0
    return scale, rot, mean_t - scale * rot @ mean_s


def ate(gt_path, est_path):
    stamps, pos, _ = load_gt(gt_path)
    est = np.loadtxt(est_path)
    index, good = nearest(stamps, est[:, 0])
    est, ref = est[good], pos[index[good]]
    # The EuRoC sequences of one room are more than 90 s apart: split the agents at the time gaps.
    # (VINS sends no keyframes while the drone stands still, up to 24 s in MH01.)
    order = np.argsort(est[:, 0])
    est, ref = est[order], ref[order]
    groups = np.split(np.arange(len(est)), np.where(np.diff(est[:, 0]) > 60)[0] + 1)
    out = {"keyframes": int(good.size), "matched": int(good.sum()), "agents": len(groups)}
    for name, with_scale in (("sim3", True), ("se3", False)):
        scale, rot, trans = align(est[:, 1:4], ref, with_scale)
        err = np.linalg.norm(scale * est[:, 1:4] @ rot.T + trans - ref, axis=1)
        out[f"rmse_{name}"] = round(float(np.sqrt((err ** 2).mean())), 4)
        out[f"per_agent_{name}"] = [round(float(np.sqrt((err[g] ** 2).mean())), 4) for g in groups]
        if with_scale:
            out["scale"] = round(float(scale), 5)
    out["spans"] = [[round(float(est[g[0], 0]), 2), round(float(est[g[-1], 0]), 2), len(g)] for g in groups]
    return out


def rotation(quat_wxyz):
    w, x, y, z = quat_wxyz / np.linalg.norm(quat_wxyz)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def loops(gt_path, log_path):
    stamps, pos, quat = load_gt(gt_path)
    text = open(log_path, errors="replace").read()
    trans_err, rot_err, inter = [], [], 0
    pattern = r"\[stat\] loop match=(\d+):([\d.]+) query=(\d+):([\d.]+) t=(\S+) q_xyzw=(\S+)"
    for agent_m, stamp_m, agent_q, stamp_q, trans, quat_text in re.findall(pattern, text):
        index, good = nearest(stamps, np.array([float(stamp_m), float(stamp_q)]))
        if not good.all():
            continue
        inter += agent_m != agent_q
        rot_m, rot_q = rotation(quat[index[0]]), rotation(quat[index[1]])
        true_t = rot_m.T @ (pos[index[1]] - pos[index[0]])
        x, y, z, w = (float(v) for v in quat_text.split(","))
        est_t = np.array([float(v) for v in trans.split(",")])
        delta = (rot_m.T @ rot_q).T @ rotation(np.array([w, x, y, z]))
        trans_err.append(np.linalg.norm(est_t - true_t))
        rot_err.append(np.degrees(np.arccos(np.clip((np.trace(delta) - 1) / 2, -1, 1))))
    # two back-end threads can print at the same time: only whole lines count
    times = [float(v) for v in re.findall(r"loop_transform method=\w+ found=1 ms=(\d+(?:\.\d+)?(?:e[+-]?\d+)?)$", text, re.M)]
    failed = [float(v) for v in re.findall(r"loop_transform method=\w+ found=0 ms=(\d+(?:\.\d+)?(?:e[+-]?\d+)?)$", text, re.M)]
    out = {"loops": len(trans_err), "inter_agent": int(inter)}
    if trans_err:
        out.update(trans_mean=round(float(np.mean(trans_err)), 4), trans_std=round(float(np.std(trans_err)), 4),
                   rot_mean=round(float(np.mean(rot_err)), 3), rot_std=round(float(np.std(rot_err)), 3))
    if times:
        out.update(ms_mean=round(float(np.mean(times)), 1), ms_std=round(float(np.std(times)), 1))
    if failed:
        out.update(rejected=len(failed), rejected_ms_mean=round(float(np.mean(failed)), 1))
    return out


if __name__ == "__main__":
    if sys.argv[1] == "ate":
        for estimate in sys.argv[3:]:
            print(estimate, json.dumps(ate(sys.argv[2], estimate)))
    else:
        print(json.dumps(loops(sys.argv[2], sys.argv[3])))
