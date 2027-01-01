#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Synthetic pair of records with known inter-channel phase, in rtl_sdr format.

  python3 analysis/make_synthetic.py --out raw_iq --tag shared_run01 --jitter 0.08 --snr-db 20

--jitter   std of an inter-channel phase that is constant within --win-ms and
           independent between windows: the INJECTED PROCESS value. The realised
           sample value for the given seed is stored in the .json.
--snr-db   per SAMPLE and channel (tone power / total complex noise power in fs).
--beat     constant inter-channel frequency offset, Hz.
--wander   random walk of that frequency, Hz per square root of second (smooth phase,
           as for independent oscillators).
--tone-fm  slow sinusoidal frequency change of the common test tone, Hz peak, period
           --tone-fm-period seconds.
--start-offset-ms  channel 1 starts this much later than channel 0.
--slip-at  time [s] at which channel 1 loses --slip-samples samples.
"""
import argparse
import json
from pathlib import Path

import numpy as np

AMPLITUDE = 40.0  # ADC counts


def to_u8(z):
    out = np.empty(2 * len(z), np.float32)
    out[0::2], out[1::2] = z.real * AMPLITUDE + 127.5, z.imag * AMPLITUDE + 127.5
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="raw_iq")
    p.add_argument("--tag", required=True)
    p.add_argument("--jitter", type=float, default=0.08)
    p.add_argument("--drift", type=float, default=0.0, help="deg/s")
    p.add_argument("--beat", type=float, default=0.0)
    p.add_argument("--wander", type=float, default=0.0)
    p.add_argument("--offset", type=float, default=5.9)
    p.add_argument("--snr-db", type=float, default=20.0)
    p.add_argument("--freq-offset", type=float, default=200e3)
    p.add_argument("--sps", type=float, default=2.4e6)
    p.add_argument("--len", type=float, default=5.0)
    p.add_argument("--win-ms", type=float, default=100.0)
    p.add_argument("--tone-fm", type=float, default=0.0)
    p.add_argument("--tone-fm-period", type=float, default=20.0)
    p.add_argument("--start-offset-ms", type=float, default=0.0)
    p.add_argument("--slip-at", type=float, default=None)
    p.add_argument("--slip-samples", type=int, default=1)
    p.add_argument("--session", default="synthetic")
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()

    rng = np.random.default_rng(a.seed)
    fs = a.sps
    n = int(fs * a.len)
    nwin = int(fs * a.win_ms / 1000)
    steps = a.jitter * rng.standard_normal(n // nwin + 1)
    nk = int(a.len * 100) + 2  # frequency random walk on a 10 ms grid
    walk = np.concatenate([[0.0], np.cumsum(a.wander * np.sqrt(0.01) * rng.standard_normal(nk - 1))])
    cyc = np.concatenate([[0.0], np.cumsum(0.5 * (walk[1:] + walk[:-1]) * 0.01)])
    sigma = np.sqrt(10 ** (-a.snr_db / 10) / 2)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    late = int(round(a.start_offset_ms * 1e-3 * fs))

    def tone(k):
        t = k / fs
        fm = a.tone_fm * a.tone_fm_period * (1 - np.cos(2 * np.pi * t / a.tone_fm_period))
        return 2 * np.pi * a.freq_offset * t + fm

    slip = None if a.slip_at is None else int(a.slip_at * fs)
    with open(out / f"{a.tag}_ch0.iq", "wb") as f0, open(out / f"{a.tag}_ch1.iq", "wb") as f1:
        for s in range(0, n, nwin):
            i = np.arange(s, min(s + nwin, n))
            j = i + late + (0 if slip is None else a.slip_samples * (i >= slip))
            t = i / fs
            phi = np.radians(a.offset + a.drift * t + steps[s // nwin]) + 2 * np.pi * a.beat * t
            if a.wander:
                q = np.minimum((t * 100).astype(int), nk - 2)
                u = t - q * 0.01
                phi += 2 * np.pi * (cyc[q] + walk[q] * u + (walk[q + 1] - walk[q]) * 50 * u ** 2)
            for f, z in ((f0, np.exp(1j * (tone(i) + phi))),
                         (f1, np.exp(1j * tone(j)))):
                noise = rng.standard_normal(len(i)) + 1j * rng.standard_normal(len(i))
                f.write(to_u8(z + sigma * noise).tobytes())
    used = steps[:n // nwin]
    meta = dict(timestamp="SYNTHETIC", session=a.session, condition=a.tag.split("_run")[0],
                run=a.tag.split("_run")[-1], tx_source="synthetic CW", sps=int(fs), len_s=a.len,
                synthetic_truth=dict(
                    injected_jitter_deg=a.jitter, realised_jitter_deg=float(used.std(ddof=1)),
                    drift_deg_per_s=a.drift, beat_hz=a.beat, wander_hz_per_sqrt_s=a.wander, snr_db_per_sample=a.snr_db,
                    freq_offset_hz=a.freq_offset, tone_fm_hz=a.tone_fm,
                    start_offset_ms=late / fs * 1e3, slip_at_s=a.slip_at,
                    slip_samples=a.slip_samples if slip is not None else 0, seed=a.seed))
    (out / f"{a.tag}.json").write_text(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
