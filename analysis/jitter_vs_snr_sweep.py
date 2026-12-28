#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Residual versus SNR: independent white noise added to one shared-clock record.

  python3 analysis/jitter_vs_snr_sweep.py --rec raw_iq/shared_run08 --out results

Every noise level is repeated with independent noise seeds. For each level the
absolute bound (measured per-sample SNR, two channels, two parameters fitted per
block) and the expected value of this estimator in white noise are written beside the
measured value. If the measured value exceeds the expected one at the native SNR, a
contribution other than white noise is present there.

--align-ms removes the start-time offset of the pair (start_offset_ms in
data/run_table_raw.csv, column definition in analyze_series.py) before the analysis.
"""
import argparse
import csv
import tempfile
from pathlib import Path

import numpy as np

import coherence_lib as cl


def noisy_copy(src, dst, first, n, sigma, rng):
    raw = np.memmap(src, dtype=np.uint8, mode="r")[2 * first:2 * (first + n)]
    with open(dst, "wb") as f:
        for i in range(0, 2 * n, 1 << 22):
            x = raw[i:i + (1 << 22)].astype(np.float32)
            if sigma > 0:
                x += rng.standard_normal(len(x), dtype=np.float32) * sigma
            f.write(np.clip(np.rint(x), 0, 255).astype(np.uint8).tobytes())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--rec", required=True, help="path without _ch0.iq")
    p.add_argument("--sps", type=float, default=2.4e6)
    p.add_argument("--secs", type=float, default=30.0)
    p.add_argument("--sigmas", default="0,2,4,8,16,32,48", help="added rms per I and Q, ADC counts")
    p.add_argument("--repeats", type=int, default=5)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--align-ms", type=float, default=0.0)
    p.add_argument("--out", default="results")
    a = p.parse_args()
    fa, fb = a.rec + "_ch0.iq", a.rec + "_ch1.iq"
    shift = int(round(a.align_ms * 1e-3 * a.sps))
    ia, ib = max(shift, 0), max(-shift, 0)
    n = min(cl.iq_num_samples(fa) - ia, cl.iq_num_samples(fb) - ib, int(a.sps * a.secs))
    nwin = int(a.sps * 0.1)
    rows = []
    with tempfile.TemporaryDirectory() as d:
        ta, tb = Path(d) / "a.iq", Path(d) / "b.iq"
        for s in [float(x) for x in a.sigmas.split(",")]:
            for r in range(a.repeats if s > 0 else 1):
                rng = np.random.default_rng([a.seed, int(s * 1000), r])
                noisy_copy(fa, ta, ia, n, s, rng)
                noisy_copy(fb, tb, ib, n, s, rng)
                m = cl.analyze_pair(ta, tb, a.sps)
                ps = [cl.band_to_sample_snr_db(m[k], a.sps) for k in ("snr_a_db", "snr_b_db")]
                rows.append(dict(record=Path(a.rec).name, align_ms=a.align_ms, seed=a.seed,
                                 added_rms_counts=s, repeat=r, snr_a_db=m["snr_a_db"],
                                 snr_b_db=m["snr_b_db"], jitter_deg=m["jitter_deg"],
                                 jitter_dof_deg=m["jitter_dof_deg"],
                                 expected_white_deg=cl.white_noise_phase_deg(*ps, nwin),
                                 crb_deg=cl.crb_phase_deg(*ps, nwin)))
                print(f"  +{s:4.0f} counts #{r}: SNR {m['snr_a_db']:.1f}/{m['snr_b_db']:.1f} dB (8 kHz)"
                      f"  dof-corrected {m['jitter_dof_deg']:.4f}  expected for white noise "
                      f"{rows[-1]['expected_white_deg']:.4f} deg")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    f = Path(a.out) / "jitter_vs_snr.csv"
    with open(f, "w", newline="") as fh:
        w = csv.DictWriter(fh, rows[0])
        w.writeheader()
        w.writerows([{k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()} for r in rows])
    print("->", f)


if __name__ == "__main__":
    main()
