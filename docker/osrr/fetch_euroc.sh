#!/bin/bash
# Download EuRoC rosbags into a folder: fetch_euroc.sh <data> [MH_01_easy MH_02_easy ...]
# The bags are read with HTTP range requests from the archives of a public copy of the dataset on Hugging Face.
# EUROC_URL can point to any other server that holds machine_hall.zip and vicon_room1.zip. Needs python3 with requests.
set -e
OUT=${1:?usage: fetch_euroc.sh <data> [SEQUENCE ...]}; shift
URL=${EUROC_URL:-https://huggingface.co/datasets/GlowBond/EuRoC_MAV_Dataset/resolve/main}
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$OUT"
[ $# -gt 0 ] || set -- MH_01_easy MH_02_easy MH_03_medium
for SEQ in "$@"; do
  case $SEQ in
    MH_*) ROOM=machine_hall ;;
    V1_*) ROOM=vicon_room1 ;;
    *) echo "unknown sequence $SEQ"; exit 1 ;;
  esac
  [ -s "$OUT/$SEQ.bag" ] || python3 "$HERE/remote_zip.py" "$URL/$ROOM.zip" "$ROOM/$SEQ/$SEQ.bag" "$OUT/$SEQ.bag"
done
