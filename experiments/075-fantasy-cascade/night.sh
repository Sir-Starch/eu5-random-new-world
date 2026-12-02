#!/usr/bin/env bash
# The cascade's one night: every stage trained on all the owner's masks, then 48 new masks.
# Started again, it goes on where it stopped: a trained stage is skipped, a stopped one continues
# from its last thousand steps.
#
#   bash experiments/075-fantasy-cascade/night.sh     # run (from the repository)
#   touch local_data/fantasy-cascade/STOP             # stop within about two minutes
#
# Load: one GPU process at a time (2 threads), at nice 10.
set -uo pipefail
cd "$(dirname "$0")/../.."
X=experiments/075-fantasy-cascade/cascade.py
PY=local_data/fantasy-env/bin/python
ROOT=local_data/fantasy-cascade
LOGS=$ROOT/logs
mkdir -p "$LOGS"
rm -f "$ROOT/STOP"

gpu() { env OMP_NUM_THREADS=2 nice -n 10 $PY "$@"; }

if [ ! -f $ROOT/data/1254.npy ]; then
  env OMP_NUM_THREADS=1 nice -n 10 $PY $X prepare >> "$LOGS/prepare.log" 2>&1 ||
    { echo "failed: prepare"; exit 1; }
fi
for stage in base64 up128 up256 up512 native; do
  [ -f "$ROOT/STOP" ] && { echo "stopped before $stage"; exit 3; }
  gpu $X train $stage >> "$LOGS/$stage.log" 2>&1
  status=$?
  [ $status -eq 3 ] && { echo "stopped in $stage"; exit 3; }
  [ $status -ne 0 ] && { echo "failed: $stage (exit $status)"; exit 1; }
  echo "$(date +%H:%M) $stage trained"
done
gpu $X make 48 --seed 1 >> "$LOGS/make.log" 2>&1 || { echo "failed: make"; exit 1; }
echo "$(date +%H:%M) night done"
