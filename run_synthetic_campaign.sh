#!/bin/sh
# SPDX-License-Identifier: MIT
# Complete run without hardware: records -> metrics -> table. About 1 GB of scratch space.
#   sh run_synthetic_campaign.sh [output directory]
set -e
OUT=${1:-results/synthetic}
RAW=$(mktemp -d)
# baseline runs 01-03: frequency random walk typical of the measured records and 2x stronger
trap 'rm -r "$RAW"' EXIT
for i in 01 02 03; do
  W=1.2; [ $i = 03 ] && W=2.6
  python3 analysis/make_synthetic.py --out "$RAW" --tag baseline_run$i --session B --beat -150 --jitter 0 --wander $W --len 5 --seed 1$i
  python3 analysis/make_synthetic.py --out "$RAW" --tag shared_run$i --session S1 --beat 0.0042 --jitter 0.05 --len 5 --seed 2$i
done
python3 analysis/make_synthetic.py --out "$RAW" --tag shared_run04 --session S1 --jitter 0.05 --len 5 --slip-at 2.2 --seed 204
python3 analysis/batch_analyze.py --raw "$RAW" --condition baseline --out "$OUT"
python3 analysis/batch_analyze.py --raw "$RAW" --condition shared --out "$OUT"
python3 analysis/aggregate_table.py "$OUT/baseline_metrics.csv" "$OUT/shared_metrics.csv" --out "$OUT"
python3 analysis/characterize_floor.py --rec "$RAW/shared_run01" --out "$OUT" --block-ms 1000
python3 analysis/jitter_vs_snr_sweep.py --rec "$RAW/shared_run01" --secs 2 --repeats 2 --sigmas 0,16 --out "$OUT"
python3 analysis/export_phase.py --rec "$RAW/shared_run01" --out "$OUT"
