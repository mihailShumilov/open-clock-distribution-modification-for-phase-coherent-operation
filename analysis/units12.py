#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Single early record of receivers #1 and #2 on the shared clock.

  python3 analysis/units12.py

data/units12_shared.npz is the 1 ms reduction of a 25.6 s pair recorded on 2026-06-08 with
FM broadcast signals only (no test tone). Its strongest line (f0) is a spurious product at a
fixed fraction of the sampling rate, i.e. locked to the shared clock. It is removed here,
so that the phase below is that of the received broadcast signals.
"""
import numpy as np

import coherence_lib as cl

d = np.load("data/units12_shared.npz")
rest = d["cross"] - d["tone"][0] * np.conj(d["tone"][1])
v = rest[:len(rest) // 100 * 100].reshape(-1, 100).mean(1)
ph = np.degrees(np.unwrap(np.angle(v)))
f, se = cl.slope_freq(ph, 0.1)
print(f"{len(ph) / 10:.1f} s, slope {f * 1e3:+.2f} mHz (white-noise s.e. {se * 1e3:.2f}), "
      f"filtered residual {cl.pooled_std(cl.block_residuals(ph, 5))[0]:.2f} deg")
