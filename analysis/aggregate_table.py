#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Summary table from run_table.csv.

  python3 analysis/aggregate_table.py data/run_table.csv --out data [--session1 data/r1_values.csv]

Writes <out>/summary_table.csv and .md. --session1 adds the eight values of the first
shared-clock session, for which no raw records exist.
"""
import argparse
import csv
from pathlib import Path

import numpy as np

import coherence_lib as cl


def table(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("table")
    p.add_argument("--session1")
    p.add_argument("--out", default="data")
    a = p.parse_args()
    rows = table(a.table)
    for r in rows:
        r["ok"] = r["included"] == "1"

    def pick(cond, col, ok=None):
        return [float(r[col]) for r in rows if r["condition"] == cond and (ok is None or r["ok"] == ok)]

    whole, seg, ali = "residual_deg", "segment_residual_deg", "aligned_residual_deg"
    sets = [("A. Statistic of v1.0, all baseline records", pick("baseline", whole), None),
            ("A. Statistic of v1.0, shared, included", pick("shared", whole, True), 0),
            ("B. Statistic of v1.0, baseline without phase steps", pick("baseline", whole, True), None),
            ("B. Statistic of v1.0, shared, included", pick("shared", whole, True), 2),
            ("C. Statistic of v1.0, shared, no exclusions", pick("shared", whole), 0),
            ("D. Uninterrupted segment, all baseline records", pick("baseline", seg), None),
            ("D. Uninterrupted segment, start offset removed, all shared records", pick("shared", ali), 5)]
    if a.session1:
        first = [float(r["jitter_deg"]) for r in table(a.session1) if r["session"] == "S1"]
        sets.append(("E. First shared session (values only, no raw records)", first, 0))
    out = []
    for name, v, ref in sets:
        s = cl.summarize(v)
        d = dict(subset=name, n=s["n"], mean_deg=s["mean"], sd_deg=s["std"],
                 t_ci95_halfwidth_deg=s["ci95"], median_deg=s["median"],
                 min_deg=min(v, default=np.nan), max_deg=max(v, default=np.nan))
        if ref is not None and v and sets[ref][1]:
            for tag, st in (("mean", np.mean), ("median", np.median)):
                d[f"ratio_{tag}"], d[f"ratio_{tag}_lo"], d[f"ratio_{tag}_hi"] = cl.ratio_ci(sets[ref][1], v, st)
        out.append(d)
    keys = list(dict.fromkeys(k for d in out for k in d))
    Path(a.out).mkdir(parents=True, exist_ok=True)
    with open(Path(a.out) / "summary_table.csv", "w", newline="") as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        w.writerows([{k: (f"{v:.5g}" if isinstance(v, float) else v) for k, v in d.items()} for d in out])
    md = ["| Subset | n | Mean, deg | SD, deg | 95% CI (Student t) | Median, deg | Range, deg "
          "| Baseline/subset ratio of means (95% bootstrap CI) |", "|---|---|---|---|---|---|---|---|"]
    for d in out:
        r = (f"{d['ratio_mean']:.1f} ({d['ratio_mean_lo']:.0f} to {d['ratio_mean_hi']:.0f})"
             if "ratio_mean" in d else "")
        md.append(f"| {d['subset']} | {d['n']} | {d['mean_deg']:.4f} | {d['sd_deg']:.4f} | "
                  f"+/-{d['t_ci95_halfwidth_deg']:.4f} | {d['median_deg']:.4f} | "
                  f"{d['min_deg']:.3f} to {d['max_deg']:.3f} | {r} |")
    (Path(a.out) / "summary_table.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
