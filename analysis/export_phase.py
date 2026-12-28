#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Export the windowed inter-channel phase of one pair of records.

  python3 analysis/export_phase.py --rec raw_iq/shared_run04 --out results

phase_total_deg contains the complete phase evolution; nothing is subtracted from it.
"""
import argparse
from pathlib import Path

import numpy as np

import coherence_lib as cl

p = argparse.ArgumentParser()
p.add_argument("--rec", required=True, help="path without _ch0.iq")
p.add_argument("--sps", type=float, default=2.4e6)
p.add_argument("--win-ms", type=float, default=100.0)
p.add_argument("--out", default="results")
g = p.parse_args()
m = cl.analyze_pair(g.rec + "_ch0.iq", g.rec + "_ch1.iq", g.sps, g.win_ms)
y = m["phase_total_deg"]
f = Path(g.out) / (Path(g.rec).name + "_phase.csv")
f.parent.mkdir(parents=True, exist_ok=True)
np.savetxt(f, np.column_stack([np.arange(len(y)) * g.win_ms / 1000, y]), fmt="%.6f",
           delimiter=",", header="time_s,phase_deg", comments="")
print(f"-> {f} ({len(y)} points, beat {m['beat_slope_hz']:+.6f} Hz)")
