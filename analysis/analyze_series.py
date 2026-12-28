#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Per-record table from the reduced series written by extract_series.py.

  python3 analysis/analyze_series.py --series data/series --out data/run_table.csv
"""
import argparse
import csv
import json
import re
from pathlib import Path

import numpy as np

import coherence_lib as cl


def block_phase(cross, k_sub=100, k_blk=500):
    """R1 processing on 1 ms means: block beat removed, 100 ms window phases."""
    n = len(cross) // k_blk
    t = np.arange(k_blk) * 1e-3
    out, beats = [], []
    for i in range(n):
        c = cross[i * k_blk:(i + 1) * k_blk]
        f = cl.peak_freq(c, 1000.0)
        beats.append(f)
        w = (c * np.exp(-2j * np.pi * f * t)).reshape(-1, k_sub).mean(1)
        out.append(np.degrees(np.unwrap(np.angle(w))))
    return np.concatenate(out), np.array(beats)


def tone_track(z):
    """Unwrapped tone phase [cycles] from 1 ms means, coarse frequency removed first."""
    n = len(z)
    f = cl.peak_freq(z, 1000.0)
    t = np.arange(n) * 1e-3
    return np.unwrap(np.angle(z * np.exp(-2j * np.pi * f * t))) / (2 * np.pi) + f * t


def aligned_phase(pa, pb, tau, lo, hi):
    """100 ms means of the inter-channel tone phase [deg] with record A read tau
    seconds later, using only samples whose index lies in [lo, hi) seconds."""
    t = np.arange(len(pa)) * 1e-3
    ok = (t >= lo) & (t < hi) & (t + tau >= lo) & (t + tau < hi)
    y = 360 * (np.interp(t[ok] + tau, t, pa) - pb[ok])
    return y[:len(y) // 100 * 100].reshape(-1, 100).mean(1)


def line_residual(y):
    """RMS about the best straight line [deg, 2 parameters] and the line slope [Hz]."""
    x = np.arange(len(y)) * 0.1
    c = np.polyfit(x, y, 1)
    return float((y - np.polyval(c, x)).std(ddof=2)), float(c[0] / 360)


def start_offset(pa, pb, lo=0.0, hi=30.0, span=1.0):
    """Start-time offset tau [s] of a shared-clock pair: pb(t) = pa(t + tau) + line.

    The two rtl_sdr processes do not start together, so a slow frequency change of the
    test tone, seen by both receivers, appears in the phase difference as
    360*tau*(f(t) - f(0)). tau is the value that leaves the smallest residual about a
    straight line. Constant frequency offsets do not affect it."""
    c, half = 0.0, span
    for step in (5e-3, 5e-4, 5e-5):
        g = c + np.arange(-half, half + step / 2, step)
        c = float(g[int(np.argmin([line_residual(aligned_phase(pa, pb, x, lo, hi))[0] for x in g]))])
        half = 4 * step
    return c


def longest_segment(steps, end=30.0, guard=0.1):
    """Longest stretch [s] without a phase step. steps: (index of 10 ms mean, deg)."""
    edges = [0.0] + [i * 0.01 for i, _ in steps] + [end]
    k = int(np.argmax(np.diff(edges)))
    return (edges[k] + (guard if k else 0.0),
            edges[k + 1] - (guard if k < len(edges) - 2 else 0.0))


def analyze(d):
    cross, fs = d["cross"], float(d["fs"])
    ph, beats = block_phase(cross)
    pooled, dof = cl.pooled_std(cl.block_residuals(ph, 5))
    pa, pb = tone_track(d["tone"][0]), tone_track(d["tone"][1])
    diff = 360 * (pa - pb)
    s = diff[:len(diff) // 100 * 100].reshape(-1, 100).mean(1)
    f, se = cl.slope_freq(s, 0.1)
    x = np.arange(len(s))
    det = s - np.polyval(np.polyfit(x, s, 1), x)
    ten = diff[:len(diff) // 10 * 10].reshape(-1, 10).mean(1)
    steps = cl.phase_steps(ten)
    fr = np.fft.fftfreq(len(d["psd"][0]), 1 / fs)
    snr = []
    for i in range(2):
        p_tone = np.mean(np.abs(d["tone"][i]) ** 2)
        noise = (d["power"][i].mean() - p_tone)
        off = (np.abs(fr - d["f0"]) > 20e3) & (np.abs(fr) > 20e3)
        snr.append((10 * np.log10(p_tone / noise),
                    10 * np.log10(p_tone / (np.median(d["psd"][i][off]) * 8000 / fs))))
    ftone = np.diff(pa[::100]) / 0.1
    return dict(jitter_deg=pooled, jitter_dof_deg=dof, beat_fft_median_hz=np.median(beats),
                beat_fft_sd_hz=beats.std(ddof=1), beat_slope_hz=f, beat_slope_se_hz=se,
                detrended_30s_deg=np.sqrt((det ** 2).sum() / (len(s) - 2)),
                fixed_cal_rms_deg=np.sqrt(np.mean((s[10:] - s[:10].mean()) ** 2)),
                snr8k_a_db=snr[0][1], snr8k_b_db=snr[1][1],
                tone_to_rest_a_db=snr[0][0], tone_to_rest_b_db=snr[1][0],
                clip_a=d["clip"][0].mean(), clip_b=d["clip"][1].mean(),
                tone_offset_hz=float(d["f0"]), tone_drift_hz=ftone[-10:].mean() - ftone[:10].mean(),
                n_steps=len(steps), largest_step_deg=max((abs(q) for _, q in steps), default=0.0))


def analyze_aligned(d):
    """Shared-clock records only: same statistics after removing the start offset."""
    pa, pb = tone_track(d["tone"][0]), tone_track(d["tone"][1])
    diff = 360 * (pa - pb)
    lo, hi = longest_segment(cl.phase_steps(diff[:len(diff) // 10 * 10].reshape(-1, 10).mean(1)))
    tau = start_offset(pa, pb, lo, hi)
    mid = (lo + hi) / 2
    halves = [start_offset(pa, pb, lo, mid), start_offset(pa, pb, mid, hi)]
    y = aligned_phase(pa, pb, tau, lo, hi)
    raw = aligned_phase(pa, pb, 0.0, lo, hi)
    res, slope = line_residual(y)
    return dict(segment_start_s=lo, segment_end_s=hi, start_offset_ms=tau * 1e3,
                start_offset_half1_ms=halves[0] * 1e3, start_offset_half2_ms=halves[1] * 1e3,
                segment_detrended_deg=line_residual(raw)[0], aligned_detrended_deg=res,
                aligned_slope_mhz=slope * 1e3,
                segment_jitter_deg=cl.pooled_std(cl.block_residuals(raw, 5))[0],
                aligned_jitter_deg=cl.pooled_std(cl.block_residuals(y, 5))[0])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--series", default="data/series")
    p.add_argument("--out", default="data/run_table.csv")
    a = p.parse_args()
    rows = []
    for f in sorted(Path(a.series).glob("*.npz")):
        d = np.load(f)
        cond, run = re.match(r"(\w+)_run(\d+)", f.stem).groups()
        meta = json.loads(str(d["meta"]))
        r = dict(condition=cond, run=run, timestamp=meta.get("timestamp", ""),
                 n_samples_a=int(d["n_samples"][0]), n_samples_b=int(d["n_samples"][1]))
        r.update(analyze(d))
        if cond == "shared":
            r.update(analyze_aligned(d))
        rows.append(r)
        print({k: (round(float(v), 5) if isinstance(v, (float, np.floating)) else v) for k, v in r.items()})
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        w.writerows([{k: (f"{v:.6g}" if isinstance(v, (float, np.floating)) else v) for k, v in r.items()}
                     for r in rows])


if __name__ == "__main__":
    main()
