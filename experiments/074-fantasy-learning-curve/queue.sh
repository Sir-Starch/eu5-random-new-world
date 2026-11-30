#!/usr/bin/env bash
# The runs of the learning curve in order, for the night: started again, it goes on where it
# stopped (finished folds are skipped, a stopped fold continues from its last thousand steps).
#
#   bash experiments/074-fantasy-learning-curve/queue.sh      # run (from the repository)
#   touch local_data/fantasy-curve/STOP                       # stop within about two minutes
#
# Load: one training process on the GPU (2 threads), the harness's 12 workers when judging, all at
# nice 10.
set -uo pipefail
cd "$(dirname "$0")/../.."
T=experiments/074-fantasy-learning-curve
PY=local_data/fantasy-env/bin/python
CURVE=local_data/fantasy-curve
LOGS=$CURVE/logs
REPORT=local_data/fantasy-harness/levels/64/report
mkdir -p "$LOGS"
rm -f "$CURVE/STOP"

stopped() { [ -f "$CURVE/STOP" ]; }

point() {  # a count of the 64 px curve: train the five folds, sample its checkpoints, judge them
  local count=$1 k s sets=()
  for k in 0 1 2 3 4; do
    env OMP_NUM_THREADS=2 nice -n 10 $PY $T/train.py train base64 "$k" "$count" \
      >> "$LOGS/base64-n$count-fold$k.log" 2>&1
    local status=$?
    if [ $status -eq 3 ] || stopped; then echo "stopped in base64 n$count fold $k"; exit 0; fi
    if [ $status -ne 0 ]; then echo "base64 n$count fold $k failed ($status)"; exit 1; fi
  done
  for s in 5 10 20; do
    if [ ! -f "$REPORT/base64-n$count-s${s}k.json" ]; then
      env OMP_NUM_THREADS=2 nice -n 10 $PY $T/train.py sample base64 "$count" "${s}000" || exit 1
      sets+=("base64-n$count-s${s}k")
    fi
  done
  if [ ${#sets[@]} -gt 0 ]; then
    env OMP_NUM_THREADS=1 nice -n 10 $PY $T/curve.py judge 64 "${sets[@]}" || exit 1
    env OMP_NUM_THREADS=1 nice -n 10 $PY $T/curve.py report > /dev/null || exit 1
  fi
  echo "base64 n$count judged"
  if stopped; then exit 0; fi
}

point all
point 400
point 200
point 100
echo "queue done"
