#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Summary table from per-record tables.

  python3 analysis/aggregate_table.py results/baseline_metrics.csv results/shared_metrics.csv
  python3 analysis/aggregate_table.py data/run_table.csv --out results

Columns used: condition, session, run, included, jitter_deg.
Writes <out>/summary_table.csv and <out>/summary_table.md.
"""
import argparse
import csv
from pathlib import Path

import numpy as np

import coherence_lib as cl


def read(paths):
    rows = []
    for p in paths:
        with open(p, newline="") as f:
            rows += list(csv.DictReader(f))
    for r in rows:
        r["included"] = r["included"] == "1"
        r["jitter_deg"] = float(r["jitter_deg"])
    return rows


def main():
    p = argparse.ArgumentParser()
    p.add_argument("tables", nargs="+")
    p.add_argument("--out", default="results")
    a = p.parse_args()
    rows = read(a.tables)
    base = [r["jitter_deg"] for r in rows if r["condition"] == "baseline" and r["included"]]
    shared = [r for r in rows if r["condition"] == "shared"]
    subsets = [("baseline, included", base, None)]
    for s in sorted({r["session"] for r in shared if r["session"]}):
        subsets.append((f"shared, session {s}, included",
                        [r["jitter_deg"] for r in shared if r["included"] and r["session"] == s], None))
    inc = [r for r in shared if r["included"]]
    subsets.append(("shared, included", [r["jitter_deg"] for r in inc],
                    [r["session"] for r in inc]))
    subsets.append(("shared, no exclusions (sensitivity)", [r["jitter_deg"] for r in shared],
                    [r["session"] for r in shared]))
    out = []
    for name, v, strata in subsets:
        if not v:
            continue
        s = cl.summarize(v)
        d = dict(subset=name, n=s["n"], mean_deg=s["mean"], sd_deg=s["std"],
                 t_ci95_halfwidth_deg=s["ci95"], median_deg=s["median"])
        if name.startswith("shared") and base:
            for tag, st in (("mean", np.mean), ("median", np.median)):
                r, lo, hi = cl.ratio_ci(base, v, st, strata=strata)
                d.update({f"ratio_{tag}": r, f"ratio_{tag}_lo": lo, f"ratio_{tag}_hi": hi})
        out.append(d)
    keys = list(dict.fromkeys(k for d in out for k in d))
    Path(a.out).mkdir(parents=True, exist_ok=True)
    with open(Path(a.out) / "summary_table.csv", "w", newline="") as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        w.writerows([{k: (f"{v:.5g}" if isinstance(v, float) else v) for k, v in d.items()}
                     for d in out])
    md = ["| Subset | n | Mean, deg | SD, deg | 95% CI (Student t) | Median, deg "
          "| Baseline/subset ratio of means (95% bootstrap CI) |", "|---|---|---|---|---|---|---|"]
    for d in out:
        r = (f"{d['ratio_mean']:.1f} ({d['ratio_mean_lo']:.0f} to {d['ratio_mean_hi']:.0f})"
             if "ratio_mean" in d else "")
        md.append(f"| {d['subset']} | {d['n']} | {d['mean_deg']:.4f} | {d['sd_deg']:.4f} | "
                  f"+/-{d['t_ci95_halfwidth_deg']:.4f} | {d['median_deg']:.4f} | {r} |")
    (Path(a.out) / "summary_table.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
