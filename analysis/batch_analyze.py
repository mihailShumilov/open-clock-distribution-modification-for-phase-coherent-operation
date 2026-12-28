#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Analyse every pair of records of one condition.

  python3 analysis/batch_analyze.py --raw raw_iq --condition baseline --out results

Expects <condition>_run<NN>_ch0.iq / _ch1.iq and, if present, the .json written by
capture/record_campaign.py. Writes results/<condition>_metrics.csv with one line per
record, INCLUDING excluded records and the reason for each exclusion, and
results/phases/<condition>_run<NN>.csv with the windowed phase.
"""
import argparse
import csv
import json
import re
from pathlib import Path

import numpy as np

import coherence_lib as cl

FIELDS = ["condition", "session", "run", "included", "exclusion_reason", "jitter_deg",
          "jitter_dof_deg", "detrended_deg", "fixed_cal_deg", "beat_hz", "beat_wander_hz",
          "beat_slope_hz", "beat_slope_se_hz", "snr_a_db", "snr_b_db", "cw_offset_hz",
          "deg_per_lost_sample", "n_steps", "largest_step_deg", "n_blocks", "n_samples_a",
          "n_samples_b"]


def fmt(v):
    return f"{v:.6g}" if isinstance(v, float) else v


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--raw", default="raw_iq")
    p.add_argument("--condition", required=True)
    p.add_argument("--out", default="results")
    p.add_argument("--sps", type=float, default=None, help="default: from .json, else 2.4e6")
    p.add_argument("--win-ms", type=float, default=100.0)
    p.add_argument("--block-ms", type=float, default=500.0)
    a = p.parse_args()

    raw, out = Path(a.raw), Path(a.out)
    (out / "phases").mkdir(parents=True, exist_ok=True)
    rows = []
    for fa in sorted(raw.glob(f"{a.condition}_run*_ch0.iq")):
        name = re.sub(r"_ch0\.iq$", "", fa.name)
        fb = raw / f"{name}_ch1.iq"
        if not fb.exists():
            print(f"  {name}: channel 1 missing, skipped")
            continue
        jp = raw / f"{name}.json"
        meta = json.loads(jp.read_text()) if jp.exists() else {}
        fs = a.sps or float(meta.get("sps", 2.4e6))
        m = cl.analyze_pair(fa, fb, fs, a.win_ms, a.block_ms)
        na, nb = cl.iq_num_samples(fa), cl.iq_num_samples(fb)
        want = int(meta["len_s"] * fs) if "len_s" in meta else None
        why = cl.exclusion_reasons(m, na, nb, want, meta.get("lost_reports"))
        row = {k: m[k] for k in FIELDS if k in m}
        row.update(condition=a.condition, session=meta.get("session", ""),
                   run=name.split("_run")[-1], included=int(not why),
                   exclusion_reason=";".join(why), n_samples_a=na, n_samples_b=nb)
        rows.append(row)
        dt = a.win_ms / 1000
        t = np.arange(len(m["phase_total_deg"])) * dt
        np.savetxt(out / "phases" / f"{name}.csv",
                   np.column_stack([t, m["phase_deg"], m["phase_total_deg"]]), fmt="%.6f",
                   delimiter=",", header="time_s,phase_beat_tracked_deg,phase_total_deg",
                   comments="")
        print(f"  {name}: jitter {m['jitter_deg']:.4f} deg (dof-corrected "
              f"{m['jitter_dof_deg']:.4f}), beat {m['beat_slope_hz']:+.5f} Hz, "
              f"steps {m['n_steps']}" + (f"  EXCLUDED: {';'.join(why)}" if why else ""))
    if not rows:
        raise SystemExit(f"no {a.condition}_run*_ch0.iq in {raw}")
    f = out / f"{a.condition}_metrics.csv"
    with open(f, "w", newline="") as fh:
        w = csv.DictWriter(fh, FIELDS)
        w.writeheader()
        w.writerows([{k: fmt(v) for k, v in r.items()} for r in rows])
    print(f"-> {f} ({sum(r['included'] for r in rows)} of {len(rows)} included)")


if __name__ == "__main__":
    main()
