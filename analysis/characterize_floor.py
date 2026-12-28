#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Residual versus integration window, next to the ABSOLUTE white-noise bound.

  python3 analysis/characterize_floor.py --rec raw_iq/shared_run04 --out results

The bound uses the per-sample SNR measured in each channel (see coherence_lib).
A measured value above the bound means that something other than white measurement
noise contributes; a slope near -1/2 alone does not show the opposite.
"""
import argparse
import csv
from pathlib import Path

import numpy as np

import coherence_lib as cl


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--rec", required=True, help="path without _ch0.iq")
    p.add_argument("--sps", type=float, default=2.4e6)
    p.add_argument("--wins", default="2,5,10,20,50,100,200", help="ms")
    p.add_argument("--block-ms", type=float, default=5000.0)
    p.add_argument("--out", default="results")
    a = p.parse_args()
    fa, fb = a.rec + "_ch0.iq", a.rec + "_ch1.iq"
    wins = [float(x) for x in a.wins.split(",")]
    base = 1.0
    _, _, vec, _ = cl.tracked_phase(fa, fb, a.sps, sub_ms=base, block_ms=500.0)
    snr = [cl.band_to_sample_snr_db(cl.estimate_snr_db(f, a.sps), a.sps) for f in (fa, fb)]
    rows = []
    for w in wins:
        m = int(round(w / base))
        nw = len(vec) // m
        ph = np.degrees(np.unwrap(np.angle(vec[:nw * m].reshape(nw, m).mean(axis=1))))
        k = min(int(round(a.block_ms / w)), nw)
        pooled, dof = cl.pooled_std(cl.block_residuals(ph, k))
        rows.append(dict(win_ms=w, windows_per_block=k, jitter_pooled_deg=pooled,
                         jitter_dof_deg=dof,
                         crb_deg=cl.crb_phase_deg(*snr, int(a.sps * w / 1000))))
    print(f"per-sample SNR: {snr[0]:.1f} / {snr[1]:.1f} dB")
    for r in rows:
        print(f"{r['win_ms']:7.0f} ms  measured {r['jitter_dof_deg']:.4f}  bound {r['crb_deg']:.4f} deg"
              f"  ratio {r['jitter_dof_deg'] / r['crb_deg']:.2f}")
    x = np.log10([r["win_ms"] for r in rows])
    print("log-log slope:", round(np.polyfit(x, np.log10([r["jitter_dof_deg"] for r in rows]), 1)[0], 3))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    f = out / f"floor_{Path(a.rec).name}.csv"
    with open(f, "w", newline="") as fh:
        w = csv.DictWriter(fh, rows[0])
        w.writeheader()
        w.writerows([{k: f"{v:.6g}" for k, v in r.items()} for r in rows])
    print("->", f)


if __name__ == "__main__":
    main()
