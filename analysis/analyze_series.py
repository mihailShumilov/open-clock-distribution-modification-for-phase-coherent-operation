#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Per-record table from the reduced series written by extract_series.py.

  python3 analysis/analyze_series.py --series data/series --out data

Writes run_table.csv (all records, excluded ones with the reason) and phase/*.csv
(100 ms phase of every record, nothing subtracted; for shared-clock records also the
phase after removing the start offset, longest stretch without a phase step).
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


def step_list(pa, pb):
    d = 360 * (pa - pb)
    return cl.phase_steps(d[:len(d) // 10 * 10].reshape(-1, 10).mean(1))


def snr_from_series(d):
    """Tone SNR [dB] in 8 kHz per channel; noise floor = median over frequency
    of the averaged spectrum."""
    fs = float(d["fs"])
    fr = np.fft.fftfreq(d["psd"].shape[1], 1 / fs)
    away = (np.abs(fr - d["f0"]) > 20e3) & (np.abs(fr) > 20e3)
    out = []
    for i in range(2):
        noise = np.median(d["psd"][i][away])
        out.append(float(10 * np.log10(np.mean(np.abs(d["tone"][i]) ** 2) / (noise * 8000 / fs))))
    return out


def analyze(d, shared):
    """Three views of one record.

    residual_deg               statistic of the article as in release v1.0: product of the
                               wideband signals, whole record, no alignment
    segment_*, raw             tone phase only, longest stretch without a phase step
    aligned_*                  the same after removing the start offset (shared clock only)
    """
    fs = float(d["fs"])
    ph, beats = block_phase(d["cross"])
    pooled, dof = cl.pooled_std(cl.block_residuals(ph, 5))
    pa, pb = tone_track(d["tone"][0]), tone_track(d["tone"][1])
    end = len(pa) * 1e-3
    whole = aligned_phase(pa, pb, 0.0, 0.0, end)
    slope, se = cl.slope_freq(whole, 0.1)
    steps = step_list(pa, pb)
    lo, hi = longest_segment(steps, end)
    raw = aligned_phase(pa, pb, 0.0, lo, hi)
    snr = snr_from_series(d)
    seg = cl.pooled_std(cl.block_residuals(raw, 5))
    r = dict(residual_deg=pooled, residual_dof_deg=dof, beat_fft_median_hz=float(np.median(beats)),
             beat_fft_sd_hz=float(beats.std(ddof=1)), slope_hz=slope, slope_se_hz=se,
             detrended_30s_deg=line_residual(whole)[0],
             fixed_cal_rms_deg=float(np.sqrt(np.mean((whole[10:] - whole[:10].mean()) ** 2))),
             snr8k_a_db=snr[0], snr8k_b_db=snr[1], tone_offset_hz=float(d["f0"]),
             deg_per_lost_sample=360 * float(d["f0"]) / fs,
             clip_fraction=float(d["clip"].mean()), n_steps=len(steps),
             largest_step_deg=float(max((abs(q) for _, q in steps), default=0.0)),
             step_times_s=" ".join(f"{i * 0.01:.2f}" for i, _ in steps),
             segment_start_s=lo, segment_end_s=hi, segment_residual_deg=seg[0],
             segment_detrended_deg=line_residual(raw)[0])
    rho = [cl.band_to_sample_snr_db(x, fs) for x in snr]
    r["white_noise_residual_deg"] = cl.crb_phase_deg(*rho, int(fs * 0.1)) * cl.detrend_factor(5)
    phases = dict(time_s=np.arange(len(whole)) * 0.1, phase_deg=whole)
    if shared:
        tau = start_offset(pa, pb, lo, hi)
        mid = (lo + hi) / 2
        y = aligned_phase(pa, pb, tau, lo, hi)
        res, f = line_residual(y)
        r.update(start_offset_ms=tau * 1e3,
                 start_offset_first_half_ms=start_offset(pa, pb, lo, mid) * 1e3,
                 start_offset_second_half_ms=start_offset(pa, pb, mid, hi) * 1e3,
                 aligned_residual_deg=cl.pooled_std(cl.block_residuals(y, 5))[0],
                 aligned_detrended_deg=res, aligned_slope_mhz=f * 1e3)
        phases["aligned"] = (max(lo, lo - tau), y)
    return r, phases


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--series", default="data/series")
    p.add_argument("--out", default="data")
    a = p.parse_args()
    out = Path(a.out)
    (out / "phase").mkdir(parents=True, exist_ok=True)
    rows = []
    for f in sorted(Path(a.series).glob("*.npz")):
        d = np.load(f)
        cond, run = re.match(r"(\w+)_run(\d+)", f.stem).groups()
        meta = json.loads(str(d["meta"]))
        na, nb = (int(x) for x in d["n_samples"])
        m, ph = analyze(d, cond == "shared")
        want = int(meta["len_s"] * float(d["fs"])) if "len_s" in meta else None
        why = cl.exclusion_reasons(na, nb, want, m["n_steps"], min(m["snr8k_a_db"], m["snr8k_b_db"]),
                                   meta.get("lost_reports"), m.get("start_offset_ms"))
        rows.append(dict(condition=cond, session=meta.get("session") or meta.get("timestamp", "")[:10],
                         run=run, timestamp=meta.get("timestamp", ""), included=int(not why),
                         exclusion_reason=";".join(why), n_samples_a=na, n_samples_b=nb, **m))
        cols, head = [ph["time_s"], ph["phase_deg"]], "time_s,phase_deg"
        np.savetxt(out / "phase" / f"{f.stem}.csv", np.column_stack(cols), fmt="%.4f",
                   delimiter=",", header=head, comments="")
        if "aligned" in ph:
            t0, y = ph["aligned"]
            np.savetxt(out / "phase" / f"{f.stem}_aligned.csv",
                       np.column_stack([t0 + np.arange(len(y)) * 0.1, y]), fmt="%.4f",
                       delimiter=",", header=head, comments="")
        print(f"{f.stem}: residual {m['residual_deg']:.4f} deg"
              + (f", aligned {m['aligned_residual_deg']:.4f} deg, start offset "
                 f"{m['start_offset_ms']:+.2f} ms" if cond == "shared" else "")
              + (f"  EXCLUDED: {';'.join(why)}" if why else ""))
    if not rows:
        raise SystemExit(f"no .npz in {a.series}")
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(out / "run_table.csv", "w", newline="") as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        w.writerows([{k: (f"{v:.6g}" if isinstance(v, (float, np.floating)) else v) for k, v in r.items()}
                     for r in rows])


if __name__ == "__main__":
    main()
