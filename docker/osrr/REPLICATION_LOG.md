---
venue: ICRA
year: 2023
repo: v4rl-ucy__covins
url: https://github.com/v4rl-ucy/covins
commit: c5b180b
paper: "COVINS-G: A Generic Back-end for Collaborative Visual-Inertial SLAM"
languages: C++
ros: ROS 1 Melodic
upstream_docker: "yes (docker/Dockerfile, builds unchanged)"
replication_files: "docker/osrr/: Dockerfile, run_demo.sh, run_scenario.py, evaluate.py, instrumentation.patch, openvins_agent.launch, svo_agent.launch, fetch_euroc.sh, remote_zip.py"
base_image: osrf/ros:melodic-desktop-bionic
gpu_required: "no"
data: "EuRoC MAV rosbags MH_01 to MH_05 and V1_01 to V1_03 (1.5 to 2.6 GB each); the joint ground truth is in the repository"
demo: three ORB-SLAM3 agents (MH01-MH03, played in parallel at 0.4x) with the COVINS-G back-end; checks that the three maps merge and that the joint RMSE is at most 0.060 m
run_command: docker run --rm --cpus=3 -v <data>:/data:ro -v <out>:/out covins:demo
result: partial
result_detail: "Joint Sim(3) RMSE, mean of 2-3 runs, ours vs paper Table II (m): ORB-SLAM3 agents 0.049 / 0.057 / 0.035 vs 0.040 / 0.064 / 0.067 on MH01-03 / MH01-05 / V101-103 (MH01-05 with staggered starts, 6 other runs stopped); VINS 0.046 vs 0.081 on MH01-03; pre-written criterion FAIL: with the documented bag start VINS diverged on V102 (3 of 3 runs, 1.8 m) and MH05 (1 run, 6.1 m), with later starts 0.064 / 0.099 vs 0.095 / 0.090; mixed front-ends 0.051 / 0.080 / 0.054 vs 0.081 / 0.090 / 0.088; COVINS order confirmed with ORB-SLAM3, covariance gain and traffic reduction not; outdoor, T265 and SIFT not testable"
fixes: "upstream Dockerfile unchanged; include path for the VINS front-end; HTTPS for the SVO-Pro dependencies; odom_in_imu_frame 1 for OpenVINS; full SVO-Pro VIO instead of the documented front-end-only launch; bags at 0.25-0.5x; later bag starts for VINS and staggered starts for five ORB-SLAM3 agents; own joint-error, loop and traffic evaluation with a log-only patch (plus a switch for the no-covariance ablation)"
image_size: 12.3 GB
build_minutes: 65
work_minutes: 620
date: "2026-12-23"
---

## Summary

The upstream Dockerfile builds unchanged. COVINS-G merged the maps of three and five agents with ORB-SLAM3, VINS-Fusion and mixed front-ends, and
where all front-ends worked the joint error is close to or below the paper's (Table II, mean of our runs 0.035 to 0.099 m; paper
0.040 to 0.095 m). COVINS-G was better than COVINS without GBA with ORB-SLAM3, and COVINS with GBA was the best, as in the paper.

The criterion written before the runs is **not met**: with the documented start of the bags (from 0 s), the VINS front-end diverged on V1_02 in 3 of 3
runs and on MH_05 in the only five-agent run, which gives errors of metres. When those bags start 5 s (V1_02) or 15 to 45 s (MH) later, the same settings
give 0.099 m and 0.064 m, inside the limits. Five ORB-SLAM3 agents that start together stopped in 3 of 3 runs on our 3 CPUs and needed staggered starts.
The paper's outdoor, T265 and SIFT experiments use data that are not published. Result: `partial`.

## Repository

- `covins_backend/`: server; `placerec_gen_be.cpp` and `RelNonCentralPosSolver.cpp` are COVINS-G (17-point algorithm, sampled covariance),
  `placerec_be.cpp` and `Se3Solver.cpp` are COVINS (PnP on map points). `placerec.type` in `config_backend.yaml` selects one.
- `orb_slam3/`: ORB-SLAM3 front-end; `covins_frontend/`: ROS wrapper for any VIO. The VINS front-end is a second repository, `manthan99/VINS-COVINS-adaptation`
  (VINS-Fusion, mono + IMU), and SVO-Pro is the fork `manthan99/rpg_svo_pro_open`; both are named in `docs/run_COVINS-G.md`.
- Evaluation: the docs give an `evo_ape euroc ... -vas` command, and ORB-SLAM3's `evaluate_ate_scale.py` is in the repository. There is no script for the
  joint error of several agents, for Table I or for Table III, so `docker/osrr/evaluate.py` is ours.
- Branches `devel` and `versions/nothreadfix` are behind `master`. Related issues: #49 and #54 (back-end stops when an ORB-SLAM3 map resets),
  #71 (map resets), #75 (results differ between runs), #53 and PR #61 (Docker build; it worked here).

## Steps

1. Built `docker/Dockerfile` unchanged with `NR_JOBS=2` and a 3-CPU quota (43 min).
2. Added a second Dockerfile (`docker/osrr/Dockerfile` in this branch) on top: VINS front-end, OpenVINS v2.6.2, SVO-Pro, log output and the headless demo (about 22 min).
3. `instrumentation.patch` adds log lines (loop time, loop transform, images dropped by the ORB-SLAM3 node) and the environment switch
   `COVINS_FIXED_LOOP_WEIGHT=1`, off by default, for the ablation "Ours w/o covariance". The paper does not give its fixed weights; the switch uses the ones the code has for COVINS.
4. Data: MH_01 to MH_05, V1_01 and V1_02 were available from earlier work (lengths, topics and ground truth checked). V1_03 (1.6 GB) came from a public
   copy on Hugging Face, with its CRC checked. Our five MH bags are conversions with the camera and IMU topics only.
5. All runs: 3 CPUs, 24 GB of memory, no GPU, one container at a time, bags at 0.25x to 0.5x (0.1x and 0.2x in two failed runs). Other jobs shared the computer.
6. Checked `evaluate.py` against evo 1.38.0 on five runs: same Sim(3) and SE(3) RMSE to 4 decimals (for example 0.0463 and 0.0475 m for `orb_mh123_g_r1`).

### Fixes

- **VINS front-end did not compile** next to COVINS: `vins_msgs/preintegration_msg.h: No such file`. The `CMakeLists.txt` of package `vins` does not list `vins_msgs` in `find_package`; its `package.xml` does. Fixed here with `CPLUS_INCLUDE_PATH`; see "Test of this branch" for the change in `CMakeLists.txt`.
- **SVO-Pro**: dependencies are fetched by SSH, changed to HTTPS; `rqt_svo`, `minkindr_python` and the global map are not built.
- **OpenVINS pose frame**: `covins_frontend/config/EuRoC_openvins.yaml` line 49 has `odom_in_imu_frame: 0`, but `/ov_msckf/odomimu` is the IMU pose. We use a copy with 1.
- **SVO-Pro launch file**: the one named in the docs (`euroc_stereo_frontend_imu.launch`) runs only the visual front-end (`use_ceres_backend: false`). See "Mixed front-ends".

### Pass criterion (written 2026-12-23 05:15, before the first run)

Metric: RMSE of the joint trajectory of all agents (keyframes of all agents in one file against the joined EuRoC ground truth),
after one alignment for all agents. Main value: Sim(3) alignment, the command that `docs/run_COVINS-G.md` gives
(`evo_ape euroc ... -vas`). The SE(3) value is reported next to it. Each setting is run at least 3 times (paper: 5) and the mean counts.
A run where a front-end or the back-end stops early, or where the agents are not all merged, is reported as a failed run and is not in the mean.

PASS needs all of these means within 1.5 times the "Ours" rows of Table II:

| Front-end | MH01-MH03 | MH01-MH05 | V101-V103 |
| --- | --- | --- | --- |
| ORB-SLAM3 | 0.040 -> 0.060 m | 0.064 -> 0.096 m | 0.067 -> 0.1005 m |
| VINS | 0.081 -> 0.1215 m | 0.095 -> 0.1425 m | 0.090 -> 0.135 m |

Also reported, not part of PASS: the order COVINS-G < COVINS without GBA, COVINS with GBA, COVINS-G without covariance, mixed front-ends, Table I and Table III.

Added 06:18, still before the first run: the value that counts is the full keyframe trajectory written by the authors' service
`covins_gba 0 100` (one more PGO, then all keyframes are written). The back-end itself writes a file only every 50 keyframes and after each loop,
so its last own file can miss the end of the trajectories; it is reported as "last written".

The start offsets and the staggered start described below were added after failures. They are deviations from the setting the criterion was written for.

## Result

### COVINS-G against the criterion (joint RMSE, m)

| Setting | Runs: Sim(3) RMSE | Mean Sim(3) | Mean SE(3) | Paper, Table II | Limit | Within limit |
| --- | --- | --- | --- | --- | --- | --- |
| ORB-SLAM3, MH01-03, 0.4x | 0.0463, 0.0470, 0.0529 | 0.049 | 0.050 | 0.040 | 0.060 | yes |
| ORB-SLAM3, MH01-05, all start together, 0.25x / 0.2x / 0.1x | 3 failed runs | none | none | 0.064 | 0.096 | no value |
| ORB-SLAM3, MH01-05, start every 80 s, 0.25x | 0.0805, 0.0882, 3 failed runs | 0.084 | 0.111 | 0.064 | 0.096 | yes, only 2 runs |
| ORB-SLAM3, MH01-05, start every 50 s, 0.4x | 0.0538, 0.0544, 0.0627 | 0.057 | 0.068 | 0.064 | 0.096 | yes, changed start |
| ORB-SLAM3, V101-103, 0.4x | 0.0312, 0.0319, 0.0407 | 0.035 | 0.039 | 0.067 | 0.1005 | yes |
| VINS, MH01-03, 0.5x | 0.0416, 0.0492, 0.0462 | 0.046 | 0.048 | 0.081 | 0.1215 | yes |
| VINS, MH01-05, bags from 0 s, 0.35x | 6.079 (MH05 diverged) | 6.079 | 1367 | 0.095 | 0.1425 | **no** (1 run) |
| VINS, MH01-05, start 45/35/15/15/15 s, 0.35x | 0.0666, 0.0604, 0.0652 | 0.064 | 0.079 | 0.095 | 0.1425 | yes, changed start |
| VINS, V101-103, bags from 0 s, 0.5x | 1.761, 1.803, 1.803 (V102 diverged) | 1.789 | 580 | 0.090 | 0.135 | **no** |
| VINS, V101-103, V102 from 5 s, 0.5x | 0.0901, 0.1096, 0.0963 | 0.099 | 0.100 | 0.090 | 0.135 | yes, changed start |

Overall: **FAIL** of the pre-written criterion, because of the VINS rows with the documented start. The "last written" values differ from these by at most 0.002 m.

**VINS divergence.** The raw VINS odometry already diverges, before the back-end (V102: 2455 m from the origin; MH05: 7978 m). On MH05 alone, two identical runs gave
7.27 m and 0.090 m, so it is not deterministic. V102 alone from 5, 10 and 15 s gave 0.091, 0.026 and 0.031 m. VINS prints "IMU excitation not enouth!" at its
start and goes on (the `return false` is commented out, `estimator.cpp` line 612), but it also prints this in good runs. Is a bad scale at initialization the cause? We did not prove it.
The docs give start offsets for the ORB-SLAM3 front-end and for the mixed example. For VINS alone they say that the entire bag file can be used.

**ORB-SLAM3 with five agents.** All six failed runs stop in the same way: agent 0 (MH01), at the end of its second inertial BA ("VIBA 2"), prints "Map Reset after
Communication to Server was started - not permitted, exiting" because the gap between two tracked images is over `orb.imu_stamp_max_diff` = 2 s (gaps: 2.95, 2.45, 4.35,
2.05, 2.25 and 2.45 s). The BA holds the map lock, and agent 0 loses about 30 images there in every run, also with three agents. Slower playback made it worse, not better; perhaps
because more keyframes make the BA longer. Staggered starts at 0.4x worked in 3 of 3 runs, but the ORB-SLAM3 node then dropped 9 to 15 % of the images. We did not change the 2 s limit.

### COVINS baseline and ablation (joint Sim(3) RMSE, m)

| Setting | MH01-03 | MH01-05 | V101-103 |
| --- | --- | --- | --- |
| ORB-SLAM3 + COVINS, no GBA, ours | 0.098, 0.264 | 0.124, 0.265 (start every 80 s) | 0.063, 2 failed runs |
| same, paper | 0.075 | 0.119 | 0.130 |
| ORB-SLAM3 + COVINS, GBA, ours | 0.020, 0.020 | 0.031, 0.032 | 0.025 |
| same, paper | 0.024 | 0.036 | 0.042 |
| VINS + COVINS, ours | not merged (2 of 2 runs) | not merged (2 of 2) | not merged (2 of 2) |
| same, paper, no GBA / GBA | 0.259 / 0.261 | 0.305 / 0.321 | 0.183 / 0.183 |
| VINS + COVINS-G without covariance, ours | 0.061, 0.048 | 0.072, 0.071 | 0.094, 0.082 |
| same, paper | 0.092 | 0.110 | 0.117 |
| VINS + COVINS-G with covariance, ours (mean) | 0.046 | 0.064 | 0.099 |
| same, paper | 0.081 | 0.095 | 0.090 |

VINS rows use the changed starts for MH01-05 and V101-103.

- COVINS-G beats COVINS without GBA with ORB-SLAM3 on all three sets, and COVINS with GBA is the best: same order as the paper.
- VINS + COVINS found 0, 0, 1, 2, 0 and 0 loops with the released thresholds and never merged all agents. The paper reports that it "only detects and closes few loops", but gives a joint error.
- **The gain from the covariance is not confirmed.** It is lower on MH (0.046 against 0.055 and 0.064 against 0.071) but higher on V1 (0.099 against 0.088), with 2 to 3 runs per setting. The paper has a gain on all three.
- The two failed V1 runs are back-end stops after an ORB-SLAM3 map reset (`orb_v1_c_r1`: "Cannot find Ref-KF22|1 for KF 23|1", `keyframe_be.cpp` line 620), the problem of issues #49 and #54.

### Mixed front-ends with COVINS-G (joint Sim(3) RMSE, m)

| Agents | Runs | Mean | Paper |
| --- | --- | --- | --- |
| MH01-03: OpenVINS, VINS, ORB-SLAM3 | 0.0498, 0.0523 | 0.051 | 0.081 |
| MH01-05: OpenVINS, VINS, ORB-SLAM3, SVO-Pro (documented launch file), VINS | 1.006, 1.074, 1.033 | 1.038 | 0.090 |
| MH01-05: same with SVO-Pro's full stereo VIO | 0.0736, 0.0845, 0.0819 | 0.080 | 0.090 |
| V101-103: OpenVINS, VINS, ORB-SLAM3, bags from 0 s | 1.869 (VINS diverged on V102) | 1.869 | 0.088 |
| V101-103: same, V102 from 5 s | 0.0373, 0.0713 | 0.054 | 0.088 |

SVO-Pro with the documented launch file drifts alone on MH04 (1.73 m); with the parameters of its own `euroc_vio_stereo.launch`, without its loop closing, it gives 0.12 m. The paper does not say which one it used.
In `mix_mh5_g_r1` OpenVINS started at 45 s; in the other runs it got the whole bag.

### Table I: accuracy of the loop transforms (five agents, MH)

| Front-end, method | Loops, ours per run | Loops, paper | Transl. error, ours (m) | Paper (m) | Rot. error, ours (deg) | Paper (deg) |
| --- | --- | --- | --- | --- | --- | --- |
| VINS, 17-point | 240, 250, 239 | 1823 | 0.13±0.24, 0.12±0.18, 0.10±0.18 | 0.10±0.17 | 1.06, 1.01, 1.04 | 1.09±1.25 |
| ORB-SLAM3, 17-point | 98, 101, 58, 58, 59 | 406 | 0.07±0.11, 0.07±0.09, 0.09±0.24, 0.06±0.07, 0.06±0.04 | 0.07±0.12 | 0.92, 0.89, 0.93, 0.91, 0.92 | 1.01±0.9 |
| ORB-SLAM3, PnP | 38, 54 | 505 | 0.06±0.08, 0.19±0.41 | 0.23±0.92 | 0.78, 0.96 | 1.56±3.7 |
| VINS, PnP | 1, 2 | 852 | 0.07, 0.07 | 0.69±0.6 | 1.26, 1.39 | 3.44±3.5 |

The 17-point errors agree with the paper. The advantage over PnP is seen in only one of the two ORB-SLAM3 runs, and VINS + PnP gives too few loops to compare.
We count the loops that the running system accepts; the paper has 4 to 8 times more. Did it test every candidate pair, without the distance of 10 keyframes between loops?

### Table III: loops, time and traffic (five ORB-SLAM3 agents, MH)

| | Loops | Time per loop (ms) | Traffic per agent (kB/s of bag time) |
| --- | --- | --- | --- |
| COVINS-G, ours, 0.25x | 98, 101 | 361±298, 317±266 | 524, 569 |
| COVINS-G, ours, 0.4x | 58, 58, 59 | 455±296, 431±325, 462±322 | 339, 347, 339 |
| COVINS-G, paper | 75 | 213±171 | 179.74 |
| COVINS, ours, 0.25x | 38, 54 | 117±117, 92±78 | 589, 591 |
| COVINS, paper | 57 | 35±23 | 486.41 |

More loops and more time per loop with COVINS-G, as in the paper. Times are only indicative (3 shared CPUs). The traffic reduction is **not reproduced**: at the same playback speed COVINS-G used
only 4 to 11 % less, because the released ORB-SLAM3 front-end sends its map points also for COVINS-G. We found no switch for it.

### Default demo

`docker run --rm --cpus=3 ... osrr/v4rl-ucy__covins:demo` with the first version of the demo, as the non-root user; this run is not in the means above:

```
[run] MH01,MH02,MH03 orb COVINS_G rate 0.4: complete=True RMSE sim3 {'last_written': 0.0404, 'final': 0.0407} loops 46
[demo] agents merged: 3, loops: 46, joint RMSE Sim(3): 0.0407 m (limit 0.060 m), SE(3): 0.0407 m
[demo] RESULT: PASS
```

This PASS is only for the ORB-SLAM3 MH01-03 row, not for the whole criterion.

## How to reproduce

```bash
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/v4rl-ucy__covins.git
cd v4rl-ucy__covins
docker build -t covins:upstream --build-arg NR_JOBS=2 -f docker/Dockerfile .
docker build -t osrr/v4rl-ucy__covins:demo --build-arg BASE=covins:upstream --build-arg NR_JOBS=2 -f docker/Dockerfile.demo .

# (in the osrr-docker branch the same files are in docker/osrr/, see "Test of this branch")

# EuRoC bags (needs python3 with requests)
docker/demo/fetch_euroc.sh <data> MH_01_easy MH_02_easy MH_03_medium

mkdir -p <out> && chmod 777 <out>
docker run --rm --cpus=3 -v <data>:/data:ro -v <out>:/out osrr/v4rl-ucy__covins:demo     # about 8 min, ends with [demo] RESULT

# other rows, for example (the bags of the sequences must be in <data>)
docker run --rm --cpus=3 -v <data>:/data:ro -v <out>:/out osrr/v4rl-ucy__covins:demo \
  python3 /opt/demo/run_scenario.py --seqs V101,V102,V103 --front vins --rate 0.5 --start V102=5 --out /out
# five ORB-SLAM3 agents:  --seqs MH01,MH02,MH03,MH04,MH05 --front orb --rate 0.4 --stagger 50
# five VINS agents:       --seqs MH01,MH02,MH03,MH04,MH05 --front vins --rate 0.35 --skip-start
# mixed, five agents:     --front openvins,vins,orb,svovio,vins --rate 0.3 --skip-start
# COVINS baseline:        --backend COVINS        ablation: docker run -e COVINS_FIXED_LOOP_WEIGHT=1 ...
```

## Limitations / notes

- 2 to 3 runs per setting (paper: 5), slower than real time, on 3 CPUs, with all agents and the server in one container. The paper used one NUC per agent, a laptop as server, and real-time playback.
- The VINS front-end is VINS-Fusion in mono + IMU mode, the one the authors released; the paper says VINS-mono.
- Rows of Table II for ORB-SLAM3 and VINS-mono multi-session, which do not use this repository, were not run.
- Not tested, no public data: outdoor flight with 4 agents (Fig. 4), T265 with D455 (Fig. 5), SIFT features. Also not tested: the covariance consistency (NEES about 30) and the AWS deployment.
- The paper gives at least 30 inliers for the pre-filter; the released config has `placerec.rel_pose.min_inliers: 20`. We kept the released value.
- The run `vins_mh5_c_s2` was evaluated again from its saved files after our log parser failed on a line that two threads had mixed; the parser is fixed.

## Reviewer note (2026-12-23)

- **All joint errors were computed again** from the saved trajectories with a separate script (another alignment method, ground truth of the repository). The Sim(3) and SE(3) values of all trajectory files (final and after GBA) agree with the run table to 4 decimals, including the diverged runs.
- The criterion was written at 05:15 and the first run started at 06:26. It is **not met**, because of the VINS rows with the documented start. The later starts were chosen after the failures. The result stays **partial**.
- In all six failed five-agent runs the log of agent 0 has the quoted "not permitted, exiting" message. The comment in `config_comm.yaml` says that the 2 s limit was enough for the authors; our runs had 3 shared CPUs, so this may be a limit of our setup.
- OpenVINS setting: `openvins_euroc_agent.launch` subscribes to `/ov_msckf/odomimu`, and the comment in the configuration says "1 if Odometry is published in IMU frame". The value there is 0, so 1 looks right for this topic.
- Not computed again: the loop errors of Table I, the times and the traffic.

## Test of this branch (2026-12-25)

- **Files**: the demo files moved to `docker/osrr/`, because the repository has its own `docker/` folder. `EuRoC_openvins_imu.yaml` is now made in the Dockerfile from the authors' file, with one value changed. `run_demo.sh` was rewritten: it can run the six rows of the pass criterion, with the same limits. `FULL=1` runs all rows and its exit code covers the three rows that worked before (ORB-SLAM3 MH01-03 and V101-103, VINS MH01-03); `STRICT=1` asks for all six.
- **Build**: `docker/osrr/Dockerfile` was built from a fresh clone of this branch without the build cache (28 minutes, 3 jobs, slow network). The image of the authors' `docker/Dockerfile` was the one built on 2026-12-23 from the same commit; it was not built again.
- **Default demo**: PASS, three agents merged, 55 loops, joint RMSE 0.0463 m (7 minutes; system load 7 at the start and 13 at the end, shared with other jobs).
- **`STRICT=1`**, all rows once with the documented bag starts, 40 minutes, exit code 1 (system load 4 to 28):

| Row | Joint RMSE Sim(3) (m) | Limit (m) | |
| --- | --- | --- | --- |
| ORB-SLAM3, MH01-03 | 0.0778 | 0.060 | **FAIL** |
| ORB-SLAM3, V101-103 | 0.0413 | 0.1005 | PASS |
| VINS, MH01-03 | 0.0557 | 0.1215 | PASS |
| ORB-SLAM3, MH01-05, all start together | agent 0 stopped (gap of 2.85 s) | 0.096 | **FAIL** |
| VINS, MH01-05, entire bags | 0.0788 | 0.1425 | PASS |
| VINS, V101-103, entire bags | 1.8037 (V102 diverged) | 0.135 | **FAIL** |

The six runs that we now have of ORB-SLAM3 on MH01-03 with COVINS-G are between 0.041 and 0.078 m (mean 0.052 m). VINS on MH01-05 did not diverge this time, so with entire bags MH05 diverged in 1 of 2 runs with five agents. These runs are not in the tables above.

- **Joint errors**: all saved trajectories were evaluated again with evo 1.38.0 (`evo_ape euroc ... -vas` and `-va`). All values of the tables agree, after rounding.
- **OpenVINS configuration**: MH01-03 with OpenVINS, VINS and ORB-SLAM3, one run with the authors' value `odom_in_imu_frame: 0`: 0.601 m. With 1: 0.050 and 0.052 m before. In the new image one run with 1 failed (the back-end stopped after a map reset of ORB-SLAM3, as in issues #49 and #54, while the computer was busy and 230 of 600 images were dropped), and the second one gave 0.050 m. OpenVINS v2.6.2 publishes the state of the IMU on `odomimu` (`ROS1Visualizer.cpp`, `child_frame_id = "imu"`), and the wrapper multiplies by the camera extrinsics when the value is 0 (`frontend_wrapper.cpp`, line 220).
- **`vins_msgs`**: in a second workspace on top of COVINS the unmodified package `vins` fails, and with `vins_msgs` in its `find_package` it builds without `CPLUS_INCLUDE_PATH`. With the Ceres and OpenCV wrapper packages in the same workspace and a merged devel space it builds unmodified; with a linked devel space it does not (wrappers replaced by stubs). The authors' own VINS Docker image was not built.
- **Network traffic**: in issue #46 the authors explain that they added up the sizes of the messages, one for each keyframe. Table III above counts all TCP bytes that the server receives, with the map points. The two numbers are not the same measurement.
