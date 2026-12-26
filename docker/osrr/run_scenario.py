#!/usr/bin/env python3
"""Run one collaborative EuRoC scenario headless inside the container.

All processes (roscore, back-end, one front-end per agent, one rosbag player
per agent) run in this container; the agents reach the back-end by TCP on
127.0.0.1. Result: OUT/result.json, the trajectories and all process logs.
"""
import argparse
import glob
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time

import evaluate

WS = os.environ.get("CATKIN_WS", "/root/covins_ws")
REPO = f"{WS}/src/covins"
BACKEND_CFG = f"{REPO}/covins_backend/config/config_backend.yaml"
BACKEND_OUT = f"{REPO}/covins_backend/output"
HERE = os.path.dirname(os.path.abspath(__file__))
SETUP = {"covins": f"{WS}/devel/setup.bash", "vins": "/root/vins_ws/devel/setup.bash",
         "openvins": "/root/ov_ws/devel/setup.bash", "svo": "/root/svo_ws/devel/setup.bash"}
# bag name and start offset [s]; ORB-SLAM3 and SVO need the offsets of docs/run_COVINS-G.md
SEQ = {"MH01": ("MH_01_easy", 45), "MH02": ("MH_02_easy", 35), "MH03": ("MH_03_medium", 15),
       "MH04": ("MH_04_difficult", 15), "MH05": ("MH_05_difficult", 15),
       "V101": ("V1_01_easy", 0), "V102": ("V1_02_medium", 0), "V103": ("V1_03_difficult", 0)}


class Runner:
    def __init__(self, out):
        self.out = out
        self.procs = []

    def start(self, name, command, env="covins"):
        log = open(f"{self.out}/{name}.log", "w")
        full = f"source {SETUP[env]} && exec {command}"
        proc = subprocess.Popen(["bash", "-c", full], stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        self.procs.append((name, proc))
        return proc

    def text(self, name):
        with open(f"{self.out}/{name}.log", errors="replace") as handle:
            return handle.read()

    def wait_text(self, name, pattern, timeout):
        limit = time.time() + timeout
        while time.time() < limit:
            if re.search(pattern, self.text(name)):
                return
            time.sleep(0.5)
        raise SystemExit(f"[demo] {name}: no '{pattern}' within {timeout} s")

    def stop_all(self):
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            for _, proc in reversed(self.procs):
                if proc.poll() is None:
                    os.killpg(proc.pid, sig)
            time.sleep(3)


def write_backend_config(backend, out):
    """Put the wanted back-end type in the config that is read at start-up."""
    source = open(BACKEND_CFG + ".orig").read()
    source = re.sub(r"placerec\.type: '\w+'", f"placerec.type: '{backend}'", source)
    for path in (BACKEND_CFG, f"{out}/config_backend.yaml"):
        with open(path, "w") as handle:
            handle.write(source)


def tcp_bytes():
    """Bytes received so far by the back-end from each agent (port 9033)."""
    text = subprocess.run(["ss", "-tinH", "sport", "=", ":9033"], stdout=subprocess.PIPE, universal_newlines=True).stdout
    return sorted(int(v) for v in re.findall(r"bytes_received:(\d+)", text))


def service(name, *values):
    command = f"source {SETUP['covins']} && timeout 900 rosservice call /{name} {' '.join(str(v) for v in values)}"
    return subprocess.run(["bash", "-c", command], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          universal_newlines=True).returncode


def front_end(run, kind, agent, image_topic):
    name = f"agent{agent}_{kind}"
    if kind == "orb":
        run.start(name, f"roslaunch --wait ORB_SLAM3 launch_docker_ros_euroc.launch ag_n:={agent}")
    elif kind == "vins":
        run.start(name, f"roslaunch --wait vins vins_covins.launch ag_n:={agent}", "vins")
    elif kind == "openvins":
        run.start(name + "_vio", f"roslaunch --wait {HERE}/openvins_agent.launch ag_n:={agent}", "openvins")
        run.start(name, "roslaunch --wait covins_frontend openvins_euroc_agent.launch "
                  f"ag_n:={agent} cam_topic:={image_topic} odom_topic:=/ov{agent}/odomimu "
                  f"config_file:={HERE}/EuRoC_openvins_imu.yaml")
    elif kind in ("svo", "svovio"):
        run.start(name + "_vio", f"roslaunch --wait {HERE}/svo_agent.launch ag_n:={agent} "
                  f"vio:={str(kind == 'svovio').lower()}", "svo")
        run.start(name, "roslaunch --wait covins_frontend svo_euroc_agent.launch "
                  f"ag_n:={agent} odom_topic:=/svo{agent}/odometry")
    return name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seqs", required=True, help="e.g. MH01,MH02,MH03")
    parser.add_argument("--front", default="orb", help="one of orb, vins, openvins, svo, svovio; or a comma list, one per agent")
    parser.add_argument("--backend", default="COVINS_G", choices=["COVINS_G", "COVINS"])
    parser.add_argument("--rate", type=float, default=1.0, help="playback speed of the bags")
    parser.add_argument("--skip-start", action="store_true",
                        help="use the start offsets also for vins (default: only for orb and svo)")
    parser.add_argument("--start", action="append", default=[], metavar="SEQ=SECONDS",
                        help="start offset of one sequence, for any front-end (example: V102=5)")
    parser.add_argument("--stagger", type=float, default=0,
                        help="seconds (wall time) between the starts of the agents (default: all start together)")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    seqs = args.seqs.split(",")
    fronts = args.front.split(",")
    fronts = fronts * len(seqs) if len(fronts) == 1 else fronts
    data = os.environ.get("DATA", "/data").split(":")
    os.makedirs(args.out, exist_ok=True)
    for old in glob.glob(f"{BACKEND_OUT}/*"):
        os.remove(old)
    write_backend_config(args.backend, args.out)
    gt_path = f"{REPO}/orb_slam3/evaluation/Ground_truth/EuRoC_imu/{'MH' if seqs[0][0] == 'M' else 'V1'}_GT.txt"
    result = {"args": vars(args), "fixed_loop_weight": "COVINS_FIXED_LOOP_WEIGHT" in os.environ}

    run = Runner(args.out)
    try:
        run.start("roscore", "roscore")
        time.sleep(4)
        backend = run.start("backend", "stdbuf -oL rosrun covins_backend covins_backend_node")
        run.wait_text("backend", "Vocabulary loaded", 180)
        time.sleep(3)
        names = []
        for agent, (seq, kind) in enumerate(zip(seqs, fronts)):
            names.append(front_end(run, kind, agent, f"/cam0/image_raw{agent}"))
            run.wait_text(names[-1], r"client (id|ID):", 240)
        time.sleep(5)

        start = time.time()
        players = []
        for agent, (seq, kind) in enumerate(zip(seqs, fronts)):
            name, offset = SEQ[seq]
            bag = next(p for p in (f"{d}/{name}.bag" for d in data) if os.path.exists(p))
            # OpenVINS initializes while the drone stands still: always give it the whole bag
            offset = offset if kind in ("orb", "svo", "svovio") or (args.skip_start and kind != "openvins") else 0
            offset = dict(s.split("=") for s in args.start).get(seq, offset)
            if agent:
                time.sleep(args.stagger)
            topics = "/cam0/image_raw /imu0" + (" /cam1/image_raw" if kind.startswith("svo") else "")
            players.append(run.start(f"bag{agent}", f"rosbag play --quiet -r {args.rate} --start {offset} "
                                     f"/cam0/image_raw:=/cam0/image_raw{agent} /cam1/image_raw:=/cam1/image_raw{agent} "
                                     f"/imu0:=/imu{agent} --topics {topics} --bags {bag}"))
        failed = []
        while any(p.poll() is None for p in players):
            time.sleep(2)
            alive = {n: p.poll() is None for n, p in run.procs}
            died = [n for n in ["backend"] + names if not alive[n] or "process has died" in run.text(n)
                    or "Map Reset after Communication" in run.text(n)]
            if died:
                failed = died
                break
        result["play_seconds"] = round(time.time() - start, 1)
        result["received_bytes"] = tcp_bytes()
        if not failed:
            # let the front-ends and the place recognition empty their queues
            size, quiet = -1, 0
            while quiet < 15 and time.time() - start < result["play_seconds"] + 600:
                time.sleep(2)
                now = len(run.text("backend"))
                quiet = quiet + 2 if now == size else 0
                size = now
            result["received_bytes"] = tcp_bytes()
        result["failed_processes"] = failed
        joint = f"{BACKEND_OUT}/stamped_traj_estimate.txt"

        def snapshot(label):
            """Join the per-agent files (all agents of the merged map are written)."""
            target = f"{args.out}/traj_{label}.txt"
            if label == "last_written":
                if os.path.exists(joint):
                    shutil.copy(joint, target)
            else:
                with open(target, "w") as handle:
                    for path in sorted(glob.glob(f"{BACKEND_OUT}/KF_*_ftum.csv")):
                        handle.write(open(path).read())
            if os.path.exists(target) and os.path.getsize(target):
                result[label] = evaluate.ate(gt_path, target)

        if backend.poll() is None and not failed:
            snapshot("last_written")
            for path in glob.glob(f"{BACKEND_OUT}/KF_*"):
                os.remove(path)
            result["pgo_service"] = service("covins_gba", 0, 100)
            snapshot("final")
            result["merged_agents"] = result.get("final", {}).get("agents", 0)
            if args.backend == "COVINS":
                result["gba_service"] = service("covins_gba", 0, 1)
                snapshot("gba")
        log = run.text("backend")
        result["loop_stats"] = evaluate.loops(gt_path, f"{args.out}/backend.log")
        result["fusions"] = len(re.findall(r"MAPS MERGED", log))
        result["images"] = {n: (re.findall(r"images received=(\d+) dropped=(\d+)", run.text(n)) or [None])[-1] for n in names}
        result["map_resets"] = {n: len(re.findall(r"[Rr]eseting", run.text(n))) for n in names}
        durations = [float(s[1] - s[0]) for s in result.get("final", {}).get("spans", [])]
        if durations and result["received_bytes"]:
            result["kB_per_s_per_agent"] = round(sum(result["received_bytes"]) / 1000 / sum(durations), 1)
        result["complete"] = not failed and result.get("merged_agents") == len(seqs)
    finally:
        run.stop_all()
    with open(f"{args.out}/result.json", "w") as handle:
        json.dump(result, handle, indent=1)
    short = {k: result[k]["rmse_sim3"] for k in ("last_written", "final", "gba") if k in result}
    print(f"[run] {args.seqs} {args.front} {args.backend} rate {args.rate}: complete={result['complete']} "
          f"RMSE sim3 {short} loops {result['loop_stats'].get('loops')}", flush=True)
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    sys.exit(main())
