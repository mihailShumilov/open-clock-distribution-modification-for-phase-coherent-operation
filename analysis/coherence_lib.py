#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Mykhailo Shumilov
"""Core analysis of the inter-channel phase of a pair of RTL-SDR records.

Definitions used throughout (and in Section 7.1 of the article)
----------------------------------------------------------------
window   Tw = 100 ms: one phase observation  phi_w = arg(mean(a * conj(b)))
block    Tb = 500 ms: K = 5 consecutive windows

R1 statistic, ``jitter_deg``:
    In every block the beat is estimated and removed, a straight line is fitted
    to the K phases, and the sample standard deviation (ddof=1) is taken over
    the residuals of ALL blocks pooled. Two parameters are fitted per block, so
    for white phase errors of standard deviation s the expected value is
    s * sqrt((K-2)/K) = 0.775 s for K = 5. It is also a high-pass filter: phase
    evolution slower than about one block is removed by construction. It is a
    filtered, short-term residual, not the total phase noise of the receivers.

``jitter_dof_deg`` divides the residual sum of squares by blocks*(K-2) instead,
    which is unbiased for white phase errors.

``detrended_deg`` and ``fixed_cal_deg`` keep the slow evolution: one straight
    line for the whole record, and no line at all (phase relative to the mean of
    the first second), respectively.
"""
import os

import numpy as np

CLIP_LOW, CLIP_HIGH = 0, 255


# -- input ---------------------------------------------------------------------
def load_iq_chunk(filename, start_sample, n_samples):
    """rtl_sdr format: interleaved uint8 I/Q with an offset of 127.5."""
    raw = np.memmap(filename, dtype=np.uint8, mode="r")
    seg = raw[start_sample * 2:(start_sample + n_samples) * 2].astype(np.float32) - 127.5
    return seg[0::2] + 1j * seg[1::2]


def iq_num_samples(filename):
    return os.path.getsize(filename) // 2


# -- frequency estimators --------------------------------------------------------
def peak_freq(prod, fs, max_hz=None):
    """FFT peak with parabolic interpolation of the magnitude [Hz].

    Only suitable for a COARSE beat. The rectangular-window parabola is strongly
    biased between bins: a 0.1 Hz tone in a 0.5 s block is reported as 0.0026 Hz.
    Use slope_freq() for any statement about a small offset.
    """
    spec = np.fft.fftshift(np.fft.fft(prod))
    freq = np.fft.fftshift(np.fft.fftfreq(len(prod), 1.0 / fs))
    mag = np.abs(spec)
    if max_hz is not None:
        mag = np.where(np.abs(freq) <= max_hz, mag, 0.0)
    k = int(np.argmax(mag))
    d = 0.0
    if 0 < k < len(spec) - 1:
        y0, y1, y2 = abs(spec[k - 1]), abs(spec[k]), abs(spec[k + 1])
        d = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2 + 1e-12)
    return float(freq[k] + d * (freq[1] - freq[0]))


def slope_freq(phase_deg, dt):
    """Frequency [Hz] from the least-squares slope of an unwrapped phase series,
    with its white-residual standard error (a lower limit if residuals are
    correlated, which they are in the measured records)."""
    y = np.asarray(phase_deg, float)
    x = np.arange(len(y)) * dt
    c = np.polyfit(x, y, 1)
    res = y - np.polyval(c, x)
    se = np.sqrt((res ** 2).sum() / (len(y) - 2) / ((x - x.mean()) ** 2).sum())
    return float(c[0] / 360.0), float(se / 360.0)


def estimate_beat(file_a, file_b, fs, secs=2.0):
    """Coarse beat [Hz] over the first `secs` seconds."""
    n = min(iq_num_samples(file_a), iq_num_samples(file_b), int(fs * secs))
    a, b = load_iq_chunk(file_a, 0, n), load_iq_chunk(file_b, 0, n)
    return peak_freq((a - a.mean()) * np.conj(b - b.mean()), fs)


def _guards(fs):
    """Half-width of the tone band and of the excluded zone around DC [Hz]:
    4 kHz and 5 kHz at 2.4 Msps, scaled with the sample rate."""
    return fs / 600.0, fs / 480.0


def find_cw_offset(filename, fs, search=1 << 20):
    """Offset of the dominant tone from the receiver centre [Hz]."""
    _, dc_guard = _guards(fs)
    a = load_iq_chunk(filename, 0, min(iq_num_samples(filename), search))
    n = len(a)
    mag = np.abs(np.fft.fft((a - a.mean()) * np.hanning(n)))
    freq = np.fft.fftfreq(n, 1.0 / fs)
    mag[np.abs(freq) < dc_guard] = 0.0
    return float(freq[int(np.argmax(mag))])


# -- SNR and the absolute bound ----------------------------------------------------
def tone_snr_db(a, fs):
    """Tone power over noise power inside +/-bw around the tone [dB].

    The reference bandwidth is 2*bw = 8 kHz at 2.4 Msps. Use band_to_sample_snr_db() before
    comparing with a per-sample SNR such as that of make_synthetic.py.
    """
    bw, dc_guard = _guards(fs)
    a = a - a.mean()
    n = len(a)
    psd = np.abs(np.fft.fft(a * np.hanning(n))) ** 2
    freq = np.fft.fftfreq(n, 1.0 / fs)
    masked = np.where(np.abs(freq) < dc_guard, 0.0, psd)
    f0 = freq[int(np.argmax(masked))]
    sig = np.abs(freq - f0) < bw
    noise = ~sig & (np.abs(freq) > dc_guard)
    # median of exponentially distributed bins is ln(2) times their mean
    noise_in_band = np.median(psd[noise]) / np.log(2.0) * sig.sum()
    if noise_in_band <= 0:
        return float("inf")
    return float(10 * np.log10(max(psd[sig].sum() - noise_in_band, 1e-12) / noise_in_band))


def estimate_snr_db(filename, fs, search=1 << 20):
    return tone_snr_db(load_iq_chunk(filename, 0, min(iq_num_samples(filename), search)), fs)


def band_to_sample_snr_db(snr_band_db, fs):
    bw, _ = _guards(fs)
    return snr_band_db + 10 * np.log10(2 * bw / fs)


def crb_phase_deg(snr_a_db, snr_b_db, n_samples):
    """Cramer-Rao bound [deg] of the phase difference between two channels, per
    window of n_samples. Per-sample SNRs; independent circular white Gaussian
    noise in the two channels, constant amplitude, frequency known."""
    ra, rb = 10 ** (snr_a_db / 10), 10 ** (snr_b_db / 10)
    return float(np.degrees(np.sqrt((1 / ra + 1 / rb) / (2 * n_samples))))


def white_noise_phase_deg(snr_a_db, snr_b_db, n_samples):
    """Expected phase-difference error [deg] of arg(mean(a*conj(b))) in white noise.
    Exceeds the bound at low SNR because the product also contains noise times noise."""
    ra, rb = 10 ** (snr_a_db / 10), 10 ** (snr_b_db / 10)
    return float(np.degrees(np.sqrt((1 / ra + 1 / rb + 1 / (ra * rb)) / (2 * n_samples))))


def detrend_factor(k):
    """Expected ratio of the pooled residual to the true std, white errors."""
    return float(np.sqrt((k - 2) / k))


# -- phase statistics ----------------------------------------------------------
def block_residuals(phase_deg, k):
    y = np.asarray(phase_deg, float)
    nb = len(y) // k
    x = np.arange(k)
    out = np.empty((nb, k))
    for i in range(nb):
        seg = y[i * k:(i + 1) * k]
        out[i] = seg - np.polyval(np.polyfit(x, seg, 1), x)
    return out


def pooled_std(resid):
    """(R1 definition, degrees-of-freedom corrected) from block residuals."""
    nb, k = resid.shape
    if nb == 0 or k < 3:
        return float("nan"), float("nan")
    return (float(resid.std(ddof=1)),
            float(np.sqrt((resid ** 2).sum() / (nb * (k - 2)))))


def lag_rms(phase_deg, m):
    """First-difference RMS phase structure function at a lag of m windows.
    This is NOT the Allan deviation: a constant frequency offset contributes."""
    y = np.asarray(phase_deg, float)
    return float(np.sqrt(np.mean((y[m:] - y[:-m]) ** 2)))


def allan_deviation(phase_deg, m, dt, f0):
    """Overlapping Allan deviation of the fractional frequency difference at
    tau = m*dt, from the phase difference at carrier f0. A constant frequency
    offset cancels."""
    x = np.asarray(phase_deg, float) / 360.0 / f0
    d = x[2 * m:] - 2 * x[m:-m] + x[:-2 * m]
    return float(np.sqrt(np.mean(d ** 2) / 2.0) / (m * dt))


# -- analysis of one pair ----------------------------------------------------------
def tracked_phase(file_a, file_b, fs, sub_ms=10.0, block_ms=500.0, max_beat_hz=10e3):
    """Beat-tracked inter-channel phase at `sub_ms` resolution.

    Returns (phase_deg, phase_total_deg, vec, beats). phase_deg has the
    block-wise beat removed with a continuous rotation, so a jump in it is a
    jump of the signal, not of the processing. phase_total_deg contains the beat.
    vec holds the complex sub-window means after derotation. The beat is searched only
    within +/- max_beat_hz: the product of the two wideband signals also contains lines at
    the difference between the test tone and any other strong carrier, and the unrestricted
    search of release v1.0 occasionally locked to one of them.
    """
    n = min(iq_num_samples(file_a), iq_num_samples(file_b))
    nsub = int(round(fs * sub_ms / 1000.0))
    per = int(round(block_ms / sub_ms))
    nblk = nsub * per
    vec, rot_sub, beats = [], [], []
    acc = 0.0
    t = np.arange(nblk) / fs
    for bi in range(n // nblk):
        a = load_iq_chunk(file_a, bi * nblk, nblk)
        b = load_iq_chunk(file_b, bi * nblk, nblk)
        prod = (a - a.mean()) * np.conj(b - b.mean())
        fb = peak_freq(prod, fs, max_beat_hz)
        rot = acc + 2 * np.pi * fb * t
        vec.append((prod * np.exp(-1j * rot)).reshape(per, nsub).mean(axis=1))
        rot_sub.append(rot.reshape(per, nsub).mean(axis=1))
        acc += 2 * np.pi * fb * nblk / fs
        beats.append(fb)
    if not beats:
        raise ValueError("record shorter than one block")
    vec, rot_sub = np.concatenate(vec), np.concatenate(rot_sub)
    ph = np.degrees(np.unwrap(np.angle(vec)))
    return ph, ph + np.degrees(rot_sub), vec, np.asarray(beats)


def phase_steps(phase_deg, threshold_deg=15.0, span=2):
    """Indices and sizes of abrupt phase steps: the level after minus the level
    before (medians over `span` sub-windows), minus the local trend. Pass the phase
    that still contains the beat: a constant beat cancels in the trend term, while the
    block-wise beat estimate would add its own small rate changes at block edges."""
    y = np.asarray(phase_deg, float)
    hits = []
    for i in range(2 * span, len(y) - 2 * span + 1):
        left, right = y[i - span:i], y[i:i + span]
        step = np.median(right) - np.median(left)
        trend = 0.5 * ((np.median(left) - np.median(y[i - 2 * span:i - span]))
                       + (np.median(y[i + span:i + 2 * span]) - np.median(right)))
        hits.append(step - trend)
    mag = np.abs(np.asarray(hits))
    out = []
    while len(mag) and mag.max() > threshold_deg:
        m = int(np.argmax(mag))
        out.append((m + 2 * span, float(hits[m])))
        mag[max(0, m - 3 * span):m + 3 * span + 1] = 0.0  # echo of the same step
    return sorted(out)


def analyze_pair(file_a, file_b, fs, win_ms=100.0, block_ms=500.0, sub_ms=10.0):
    per_win = int(round(win_ms / sub_ms))
    k = int(round(block_ms / win_ms))
    ph_sub, total_sub, vec, beats = tracked_phase(file_a, file_b, fs, sub_ms, block_ms)
    nw = len(vec) // per_win
    v = vec[:nw * per_win].reshape(nw, per_win).mean(axis=1)
    ph = np.degrees(np.unwrap(np.angle(v)))
    dt = win_ms / 1000.0
    j_r1, j_dof = pooled_std(block_residuals(ph, k))

    # Whole-record quantities use the phase that still contains the beat.
    total = total_sub[:nw * per_win].reshape(nw, per_win).mean(axis=1)
    f_slope, f_se = slope_freq(total, dt)
    x = np.arange(nw) * dt
    det = total - np.polyval(np.polyfit(x, total, 1), x)
    ncal = max(1, int(round(1.0 / dt)))
    fixed = total[ncal:] - total[:ncal].mean()
    f_cw = find_cw_offset(file_a, fs)
    steps = phase_steps(total_sub)
    snr_a, snr_b = estimate_snr_db(file_a, fs), estimate_snr_db(file_b, fs)
    return {
        "jitter_deg": j_r1,
        "jitter_dof_deg": j_dof,
        "beat_hz": float(np.median(beats)),
        "beat_wander_hz": float(beats.std(ddof=1)) if len(beats) > 1 else 0.0,
        "beat_slope_hz": f_slope,
        "beat_slope_se_hz": f_se,
        "detrended_deg": float(np.sqrt((det ** 2).sum() / max(nw - 2, 1))),
        "fixed_cal_deg": float(np.sqrt(np.mean(fixed ** 2))) if len(fixed) else float("nan"),
        "n_blocks": int(len(beats)),
        "n_steps": len(steps),
        "largest_step_deg": max((abs(s) for _, s in steps), default=0.0),
        "cw_offset_hz": f_cw,
        "deg_per_lost_sample": abs(360.0 * f_cw / fs),
        "snr_a_db": snr_a,
        "snr_b_db": snr_b,
        "phase_deg": ph,
        "phase_total_deg": total,
    }


# Quality criteria. None of them uses the phase residual. They were written for revision
# R2, after the June 2026 records had been taken and inspected, and replace the filter of
# release v1.0 (|beat| > 10 kHz or beat scatter > 2 kHz).
CRITERIA = {
    "max_steps": 0,               # no abrupt phase step > 15 deg within 10 ms
    "max_start_offset_ms": 100.0,  # shared-clock pairs only; not observable otherwise
    "min_snr_db": 20.0,           # 8 kHz reference bandwidth, both channels
}


def exclusion_reasons(n_a, n_b, n_expected, n_steps, snr_db, lost=None, start_offset_ms=None):
    r = []
    if n_a != n_b or (n_expected and n_a < n_expected):
        r.append("incomplete_record")
    if lost:
        r.append("driver_reported_loss")
    if n_steps > CRITERIA["max_steps"]:
        r.append("phase_step")
    if start_offset_ms is not None and abs(start_offset_ms) > CRITERIA["max_start_offset_ms"]:
        r.append("start_offset")
    if snr_db < CRITERIA["min_snr_db"]:
        r.append("low_snr")
    return r


# -- statistics over records -----------------------------------------------------
def _t975(df):
    """Two-sided 95 % Student-t quantile (Cornish-Fisher; table below df = 5)."""
    small = {1: 12.7062, 2: 4.3027, 3: 3.1824, 4: 2.7764}
    if df < 1:
        return float("nan")
    if df in small:
        return small[df]
    z = 1.959964
    return (z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)
            + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * df ** 3))


def summarize(values):
    v = np.asarray([x for x in values if np.isfinite(x)], float)
    n = len(v)
    if n == 0:
        return dict(mean=np.nan, std=np.nan, ci95=np.nan, median=np.nan, n=0)
    s = float(v.std(ddof=1)) if n > 1 else float("nan")
    return dict(mean=float(v.mean()), std=s, median=float(np.median(v)), n=n,
                ci95=float(_t975(n - 1) * s / np.sqrt(n)) if n > 1 else float("nan"))


def ratio_ci(num, den, stat=np.mean, n_boot=20000, seed=0, strata=None):
    """Ratio stat(num)/stat(den) with a 95 % percentile bootstrap interval over
    records. `strata` (labels for `den`) resamples within acquisition session."""
    rng = np.random.default_rng(seed)
    num, den = np.asarray(num, float), np.asarray(den, float)
    groups = ([den] if strata is None else
              [den[np.asarray(strata) == s] for s in sorted(set(strata))])
    bn = stat(num[rng.integers(0, len(num), (n_boot, len(num)))], axis=1)
    bd = stat(np.concatenate([g[rng.integers(0, len(g), (n_boot, len(g)))] for g in groups],
                             axis=1), axis=1)
    lo, hi = np.percentile(bn / bd, [2.5, 97.5])
    return float(stat(num) / stat(den)), float(lo), float(hi)
