#!/bin/bash
# Demo of COVINS-G on EuRoC: all agents of a row run in parallel, with the bag starts of docs/run_COVINS-G.md.
#   default    three ORB-SLAM3 agents, MH01-MH03 (about 8 minutes with 3 CPUs)
#   FULL=1     the six rows of the pass criterion in REPLICATION_LOG.md, one run each (needs MH_01-MH_05 and V1_01-V1_03)
#   STRICT=1   as FULL=1, and the exit code asks for all six rows (default: only for the working rows)
# The limits are 1.5 times the "Ours" values of Table II (m, joint RMSE after Sim(3) alignment).
set -u
OUT=${OUT:-/out}
STRICT=${STRICT:-0}
FULL=${FULL:-$STRICT}
[ "$STRICT" = 1 ] && FULL=1
# name, sequences, front-end, playback rate, limit, working row (counts for the default exit code)
ROWS="orb_mh123 MH01,MH02,MH03 orb 0.4 0.060 1
orb_v1 V101,V102,V103 orb 0.4 0.1005 1
vins_mh123 MH01,MH02,MH03 vins 0.5 0.1215 1
orb_mh5 MH01,MH02,MH03,MH04,MH05 orb 0.25 0.096 0
vins_mh5 MH01,MH02,MH03,MH04,MH05 vins 0.35 0.1425 0
vins_v1 V101,V102,V103 vins 0.5 0.135 0"

SUMMARY="" STATUS=0
while read -r name seqs front rate limit working; do
  if [ "$name" != orb_mh123 ] && [ "$FULL" != 1 ]; then
    SUMMARY+="[demo] $name (limit $limit m): not run (FULL=1)"$'\n'
    continue
  fi
  rm -f "$OUT/$name/result.json"
  python3 /opt/demo/run_scenario.py --seqs "$seqs" --front "$front" --rate "$rate" --out "$OUT/$name" < /dev/null
  line=$(python3 - "$OUT/$name/result.json" "$name" "$limit" <<'PY'
import json
import os
import sys

path, name, limit = sys.argv[1:]
result = json.load(open(path)) if os.path.exists(path) else {}
final = result.get("final", {})
rmse = final.get("rmse_sim3")
passed = bool(result.get("complete")) and rmse is not None and rmse <= float(limit)
agents = len(result["args"]["seqs"].split(",")) if result else "?"
print(f"[demo] {name}: stopped early: {result.get('failed_processes', 'no result')}, "
      f"agents in one map: {result.get('merged_agents', 0)} of {agents}, loops: {result.get('loop_stats', {}).get('loops')}, "
      f"joint RMSE Sim(3): {rmse} m (limit {limit} m), SE(3): {final.get('rmse_se3')} m: {'PASS' if passed else 'FAIL'}")
PY
  )
  echo "$line"
  SUMMARY+="$line"$'\n'
  case $line in
    *": PASS") ;;
    *) if [ "$working" = 1 ] || [ "$STRICT" = 1 ]; then STATUS=1; fi ;;
  esac
done <<< "$ROWS"

echo "[demo] ---- summary (one run for each row; the criterion of the log uses the mean of three or more) ----"
printf '%s' "$SUMMARY"
SCOPE="working rows only"
[ "$STRICT" = 1 ] && SCOPE="all six rows"
echo "[demo] RESULT ($SCOPE): $([ $STATUS = 0 ] && echo PASS || echo FAIL)"
exit $STATUS
