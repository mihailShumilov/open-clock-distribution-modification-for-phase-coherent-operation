#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Validation of the estimators on synthetic records. All configurations are here.


  python3 analysis/validate.py --out results/validation

The Monte Carlo runs use fs = 24 ksps and a +2 kHz tone, the same normalised tone
frequency (1/12) as the measurements (2.4 Msps, +200 kHz), so that they finish quickly.
"""
import argparse
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

import coherence_lib as cl

HERE = Path(__file__).resolve().parent
FS, TONE = 24e3, 2e3


def synth(d, tag, **kw):
    cmd = [sys.executable, str(HERE / "make_synthetic.py"), "--out", str(d), "--tag", tag]
    for k, v in {"sps": FS, "freq_offset": TONE, **kw}.items():
        cmd += ["--" + k.replace("_", "-"), str(v)]
    subprocess.run(cmd, check=True)
    meta = json.loads((Path(d) / f"{tag}.json").read_text())
    return cl.analyze_pair(Path(d) / f"{tag}_ch0.iq", Path(d) / f"{tag}_ch1.iq", kw.get("sps", FS)), meta


def write(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows([{k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()} for r in rows])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="results/validation")
    p.add_argument("--seeds", type=int, default=12)
    a = p.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    print("1. Small-offset response of the two beat estimators (noiseless, 2.4 Msps, 0.5 s block)")
    fs, rows = 2.4e6, []
    t = np.arange(int(fs * 0.5)) / fs
    for f in (0.0042, 0.0087, 0.05, 0.1, 0.2, 0.5, 1.0):
        x = np.exp(2j * np.pi * f * t)
        ph = np.degrees(np.unwrap(np.angle(x.reshape(5, -1).mean(axis=1))))
        rows.append(dict(true_hz=f, fft_peak_hz=cl.peak_freq(x, fs), phase_slope_hz=cl.slope_freq(ph, 0.1)[0]))
        print("   true %.4f  FFT peak %.6f  phase slope %.6f Hz" % tuple(rows[-1].values()))
    write(out / "beat_estimators.csv", rows)

    with tempfile.TemporaryDirectory() as d:
        print(f"2. Recovery of injected jitter ({a.seeds} seeds, 60 s, 30 dB per sample)")
        rows = []
        for j in (0.5, 1.5, 5.0):
            for s in range(a.seeds):
                m, meta = synth(d, "shared_run01", jitter=j, snr_db=30, len=60, seed=s)
                real = meta["synthetic_truth"]["realised_jitter_deg"]
                rows.append(dict(injected_deg=j, seed=s, realised_deg=real, pooled_deg=m["jitter_deg"],
                                 dof_corrected_deg=m["jitter_dof_deg"]))
            r = [x for x in rows if x["injected_deg"] == j]
            for k in ("pooled_deg", "dof_corrected_deg"):
                q = np.array([x[k] / x["realised_deg"] for x in r])
                print(f"   {j:5.2f} deg  {k:18s}/realised = {q.mean():.3f} +/- {q.std(ddof=1):.3f}")
        write(out / "jitter_recovery.csv", rows)

        print(f"3. White noise only, against the expected error and the bound ({a.seeds} seeds, 30 s)")
        rows = []
        for snr in (-10, 0, 10, 20):
            for s in range(a.seeds):
                m, _ = synth(d, "shared_run01", jitter=0, snr_db=snr, len=30, seed=100 + s)
                rows.append(dict(snr_per_sample_db=snr, seed=s, measured_band_snr_db=m["snr_a_db"],
                                 snr_converted_db=cl.band_to_sample_snr_db(m["snr_a_db"], FS),
                                 dof_corrected_deg=m["jitter_dof_deg"],
                                 crb_deg=cl.crb_phase_deg(snr, snr, int(FS * 0.1)),
                                 expected_deg=cl.white_noise_phase_deg(snr, snr, int(FS * 0.1))))
            r = [x for x in rows if x["snr_per_sample_db"] == snr]
            q = np.array([x["dof_corrected_deg"] / x["expected_deg"] for x in r])
            c = np.mean([x["snr_converted_db"] for x in r])
            print(f"   {snr:3d} dB per sample (recovered {c:5.1f}): measured/expected = {q.mean():.3f} +/- {q.std(ddof=1):.3f}, "
                  f"expected/bound = {r[0]['expected_deg'] / r[0]['crb_deg']:.3f}")
        write(out / "bound_check.csv", rows)

        print("4. Beat recovery from a complete 30 s record (20 dB per sample)")
        rows = []
        for f in (0.0, 0.0042, 0.0087, 0.1, -3.3):
            m, _ = synth(d, "shared_run01", jitter=0.05, snr_db=20, len=30, beat=f, seed=1)
            rows.append(dict(true_hz=f, median_fft_hz=m["beat_hz"], slope_hz=m["beat_slope_hz"]))
            print("   true %+.4f  median FFT %+.6f  slope %+.6f Hz" % tuple(rows[-1].values()))
        write(out / "beat_recovery.csv", rows)

        print("5. Lost samples: detection of a phase step (30 deg per sample at tone/fs = 1/12)")
        rows = []
        for k in (0, 1, 2, 6, 12):
            m, _ = synth(d, "shared_run01", jitter=0.05, snr_db=20, len=30, slip_at=12.345,
                         slip_samples=k, seed=2)
            rows.append(dict(lost_samples=k, n_steps=m["n_steps"], largest_step_deg=m["largest_step_deg"],
                             jitter_pooled_deg=m["jitter_deg"],
                             r1_filter_rejects=int(abs(m["beat_hz"]) > 1e4 or m["beat_wander_hz"] > 2e3)))
            print("   lost %2d: steps %d, largest %.1f deg, jitter %.3f deg, rejected by the R1 filter: %d"
                  % tuple(rows[-1].values()))
        write(out / "slip_detection.csv", rows)


if __name__ == "__main__":
    main()
