#!/bin/sh
# SPDX-License-Identifier: MIT
# Complete run without hardware: records -> series -> run table -> summary. The
# parameters of every record are stored in its .json. About 1 GB of scratch space.
#   sh run_synthetic_campaign.sh [output directory]
set -e
OUT=${1:-results/synthetic}
RAW=$(mktemp -d)
trap 'rm -r "$RAW"' EXIT
mkdir -p "$OUT"
S="python3 analysis/make_synthetic.py --out $RAW --len 10 --snr-db 13 --tone-fm 3 --tone-fm-period 8"
for i in 01 02 03; do
  W=1.2; [ $i = 03 ] && W=2.6   # frequency random walk, Hz per square root of second
  $S --tag baseline_run$i --beat -150 --jitter 0 --wander $W --seed 1$i
done
$S --tag shared_run01 --beat 0.0045 --jitter 0.02 --start-offset-ms 3.1 --seed 201
$S --tag shared_run02 --beat 0.0045 --jitter 0.02 --start-offset-ms -2.7 --seed 202
$S --tag shared_run03 --beat 0 --jitter 0.02 --start-offset-ms 0 --seed 203
$S --tag shared_run04 --jitter 0.02 --start-offset-ms 3.1 --slip-at 3.2 --slip-samples 5 --seed 204
$S --tag shared_run05 --jitter 0.02 --start-offset-ms -400 --seed 205
python3 analysis/extract_series.py --raw "$RAW" --out "$OUT/series"
python3 analysis/analyze_series.py --series "$OUT/series" --out "$OUT"
python3 analysis/aggregate_table.py "$OUT/run_table.csv" --out "$OUT"
python3 analysis/jitter_vs_snr_sweep.py --rec "$RAW/shared_run01" --align-ms 3.1 --secs 4 --repeats 2 --sigmas 0,8,32 --out "$OUT"
