# Headless COVINS-G demo on EuRoC, on top of the image of docker/Dockerfile.
#
# Build (from the repository root):
#   docker build -t covins --build-arg NR_JOBS=2 -f docker/Dockerfile .       # same as "make build" in docker/
#   docker build -t covins:demo --build-arg NR_JOBS=2 -f docker/osrr/Dockerfile .
# Run (needs MH_01_easy.bag, MH_02_easy.bag and MH_03_medium.bag in <data>, see docker/osrr/fetch_euroc.sh):
#   docker run --rm --cpus=3 -v <data>:/data:ro -v <out>:/out covins:demo
# Other settings: see docker/osrr/run_demo.sh and docker/osrr/run_scenario.py --help
ARG BASE=covins
FROM ${BASE}
ARG NR_JOBS=2
SHELL ["/bin/bash", "-c"]

# --- COVINS: measurement output (loop time, loop transforms, dropped images) and local server address
COPY docker/osrr/instrumentation.patch /tmp/instrumentation.patch
RUN cd ${CATKIN_WS}/src/covins \
 && patch -p1 < /tmp/instrumentation.patch \
 && sed -i "s/^sys.server_ip: .*/sys.server_ip: '127.0.0.1'/" covins_comm/config/config_comm.yaml \
 && cp covins_backend/config/config_backend.yaml covins_backend/config/config_backend.yaml.orig \
 && cd ${CATKIN_WS} && source devel/setup.bash \
 && catkin build --no-status -j${NR_JOBS} covins_backend ORB_SLAM3

# --- VINS front-end of the authors (built on the packages of the COVINS workspace;
#     CPLUS_INCLUDE_PATH is needed because package vins does not list vins_msgs in find_package; its CMakeLists.txt is not changed)
ARG VINS_COMMIT=257910c
RUN mkdir -p /root/vins_ws/src && cd /root/vins_ws/src \
 && git clone https://github.com/manthan99/VINS-COVINS-adaptation.git VINS-Fusion \
 && git -C VINS-Fusion checkout ${VINS_COMMIT} \
 && sed -i "s/^sys.server_ip: .*/sys.server_ip: '127.0.0.1'/" VINS-Fusion/covins_comm/config/config_comm.yaml \
 && mkdir -p /root/catkin_ws/src && ln -s /root/vins_ws/src/VINS-Fusion /root/catkin_ws/src/VINS-Fusion
RUN cd /root/vins_ws && catkin init \
 && catkin config --extend ${CATKIN_WS}/devel --cmake-args -DCMAKE_BUILD_TYPE=Release \
 && CPLUS_INCLUDE_PATH=/root/vins_ws/devel/include catkin build --no-status -j${NR_JOBS} vins loop_fusion

# --- OpenVINS (release from the time of the paper)
ARG OPENVINS_TAG=v2.6.2
RUN apt-get update && apt-get install -y --no-install-recommends libceres-dev libeigen3-dev && rm -rf /var/lib/apt/lists/*
RUN mkdir -p /root/ov_ws/src && cd /root/ov_ws/src \
 && git clone --depth 1 -b ${OPENVINS_TAG} https://github.com/rpng/open_vins.git \
 && cd /root/ov_ws && catkin init \
 && catkin config --extend /opt/ros/melodic --cmake-args -DCMAKE_BUILD_TYPE=Release \
 && catkin build --no-status -j${NR_JOBS} ov_msckf

# --- SVO-Pro (the fork named in docs/run_COVINS-G.md), without the global map
ARG SVO_COMMIT=1be5a69c1a672f74712601a7fdbf1779d849c942
RUN git config --global url.https://github.com/.insteadOf git@github.com: \
 && mkdir -p /root/svo_ws/src && cd /root/svo_ws/src \
 && git clone https://github.com/manthan99/rpg_svo_pro_open.git \
 && git -C rpg_svo_pro_open checkout ${SVO_COMMIT} \
 && sed -i -e '/rpg_trajectory_evaluation:/,$d' rpg_svo_pro_open/dependencies.yaml \
 && apt-get update && apt-get install -y --no-install-recommends python3-vcstool libblas-dev liblapack-dev && rm -rf /var/lib/apt/lists/* \
 && vcs import < rpg_svo_pro_open/dependencies.yaml \
 && touch minkindr/minkindr_python/CATKIN_IGNORE rpg_svo_pro_open/svo_global_map/CATKIN_IGNORE rpg_svo_pro_open/rqt_svo/CATKIN_IGNORE
RUN cd /root/svo_ws && catkin init \
 && catkin config --extend /opt/ros/melodic --cmake-args -DCMAKE_BUILD_TYPE=Release -DEIGEN3_INCLUDE_DIR=/usr/include/eigen3 \
 && catkin build --no-status -j${NR_JOBS} svo_ros

# --- numpy for the evaluation, ss for the traffic count
RUN apt-get update && apt-get install -y --no-install-recommends python3-numpy iproute2 && rm -rf /var/lib/apt/lists/*

COPY docker/osrr/ /opt/demo/
# OpenVINS publishes the pose of the IMU: use a copy of the configuration with this one value changed
RUN sed 's/^odom_in_imu_frame: 0/odom_in_imu_frame: 1/' ${CATKIN_WS}/src/covins/covins_frontend/config/EuRoC_openvins.yaml > /opt/demo/EuRoC_openvins_imu.yaml \
 && grep -q '^odom_in_imu_frame: 1' /opt/demo/EuRoC_openvins_imu.yaml
# All paths of COVINS are compiled in and lie below /root: open them to the demo user.
RUN useradd -m demo && chmod 755 /root \
 && mkdir -p /out ${CATKIN_WS}/src/covins/covins_backend/output \
 && chown -R demo /out ${CATKIN_WS}/src/covins/covins_backend/output ${CATKIN_WS}/src/covins/covins_backend/config \
 && chmod +x /opt/demo/*.sh /opt/demo/*.py
USER demo
ENV HOME=/home/demo
WORKDIR /out
CMD ["/opt/demo/run_demo.sh"]
