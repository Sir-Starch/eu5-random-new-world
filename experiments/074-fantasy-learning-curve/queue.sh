#!/usr/bin/env bash
# The open runs of the curve in order, for the night: started again, it goes on where it stopped (a
# finished step is skipped, a stopped fold continues from its last thousand steps).
#
#   bash experiments/074-fantasy-learning-curve/queue.sh      # run (from the repository)
#   touch local_data/fantasy-curve/STOP                       # stop within about two minutes
#
# Night 1 (2026-12-01) ran the 64 px curve on the first batch: `fit` and `judged` of the counts
# all, 400, 200 and 100. Night 2 follows the owner's second batch (46 mostly fragmented masks):
# the harness's bands and gates with it, the point `plus` (both batches), the networks of `all`
# sampled again at the new fold sizes (the batch's A/B), the twins and the 128 px cascade. The
# daytime steps before it (ingest, folds, subsets, baselines, reduced masks, detector features)
# need no GPU and are in the README.
#
# A stage runs in a subshell: a failed one is logged and the next runs; STOP ends the queue after
# the stage it stopped. The native gate comes last, since nothing of tonight's judging reads it.
#
# Load: one GPU process at a time (2 threads), the harness's 12 workers when judging, all at nice 10.
set -uo pipefail
cd "$(dirname "$0")/../.."
T=experiments/074-fantasy-learning-curve
H=experiments/073-fantasy-harness
PY=local_data/fantasy-env/bin/python
CURVE=local_data/fantasy-curve
HARNESS=local_data/fantasy-harness
LOGS=$CURVE/logs
mkdir -p "$LOGS"
rm -f "$CURVE/STOP"

stopped() { [ -f "$CURVE/STOP" ]; }
gpu() { env OMP_NUM_THREADS=2 nice -n 10 $PY "$@"; }
cpu() { env OMP_NUM_THREADS=1 nice -n 10 $PY "$@"; }
must() { "$@" || { echo "failed: $*"; exit 1; }; }

levels_gate() {  # the coarse levels' bands and gates with every batch, the copy line's calibration
  local size
  for size in 64 128; do
    [ -f $HARNESS/register/band-$size.json ] || must cpu $H/levels.py floor $size
    [ -f $HARNESS/levels/$size/report/coarse.json ] ||
      must cpu $H/levels.py judge $size copy noise coarse
  done
  must cpu $H/levels.py report > /dev/null
  [ -f $CURVE/genuine-64.json ] || must cpu $T/curve.py genuine 64
  echo "levels judged"
}

native_gate() {  # the native harness's band, gate and probes with every batch (phase 3 needs it)
  [ -f $HARNESS/register/band.json ] || must cpu $H/harness.py floor
  [ -f $HARNESS/report/edge.json ] || must cpu $H/harness.py judge copy noise detail detail2 edge
  [ -f $HARNESS/report/probes/debranched.json ] || must cpu $H/harness.py probe
  must cpu $H/harness.py report > /dev/null
  echo "native harness judged"
}

fit() {  # fit KIND COUNT FOLD...: train these folds; a finished fold is skipped
  local kind=$1 count=$2 k status
  shift 2
  for k in "$@"; do
    gpu $T/train.py train "$kind" "$k" "$count" >> "$LOGS/$kind-n$count-fold$k.log" 2>&1
    status=$?
    if [ $status -eq 3 ] || stopped; then echo "stopped in $kind n$count fold $k"; exit 0; fi
    if [ $status -ne 0 ]; then echo "$kind n$count fold $k failed ($status)"; exit 1; fi
  done
}

judged() {  # judged KIND SIZE COUNT [--below SET]: sample the three checkpoints and judge them
  local kind=$1 size=$2 count=$3 s sets=()
  shift 3
  for s in 5 10 20; do
    if [ ! -f "$HARNESS/levels/$size/report/$kind-n$count-s${s}k.json" ]; then
      must gpu $T/train.py sample "$kind" "$count" "${s}000" "$@"
      sets+=("$kind-n$count-s${s}k")
    fi
  done
  if [ ${#sets[@]} -gt 0 ]; then
    must cpu $T/curve.py judge "$size" "${sets[@]}"
    must cpu $T/curve.py report > /dev/null
  fi
  echo "$kind n$count judged"
}

twins() {  # two networks on disjoint 200 masks of fold 0, sampled from the same noise
  fit base64 200b 0
  local s
  for s in 5 10; do
    if [ ! -f "$CURVE/twins/base64-n200-s${s}k+base64-n200b-s${s}k.json" ]; then
      must gpu $T/train.py sample base64 200 "${s}000" --folds 0
      must gpu $T/train.py sample base64 200b "${s}000" --folds 0
      must cpu $T/curve.py twins 64 "base64-n200-s${s}k" "base64-n200b-s${s}k"
    fi
  done
  echo "twins judged"
}

stage() {  # stage COMMAND...: one stage in a subshell; a failure is logged and the next stage runs
  ( "$@" )
  local status=$?
  if [ $status -ne 0 ]; then echo "stage $* failed ($status), going on"; fi
  if stopped; then echo "stopped after $*"; exit 0; fi
}

stage levels_gate
stage fit base64 plus 0 1 2 3 4
stage judged base64 64 plus
stage judged base64 64 all
stage twins
stage fit up128 plus 0 1 2 3 4
stage judged up128 128 plus --below base64-nplus-s10k
stage native_gate
echo "queue done"
