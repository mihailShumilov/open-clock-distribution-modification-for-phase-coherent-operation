#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Data figures of the article (Figures 6 to 10), drawn only from files in data/.

  python3 analysis/make_figures.py --data data --out figures

Needs data/run_table.csv, data/series/*.npz and data/snr_sweep_shared_run08.csv. The
numbers quoted in the text are written to <out>/figure_numbers.csv.
"""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import analyze_series as an
import coherence_lib as cl

BLUE, ORANGE, GREY = "#0072B2", "#D55E00", "#6b6b6b"
plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.alpha": 0.25, "legend.fontsize": 8,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "savefig.dpi": 300, "figure.constrained_layout.use": True})


def table(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def detrended(y):
    x = np.arange(len(y))
    return y - np.polyval(np.polyfit(x, y, 1), x)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="data")
    p.add_argument("--out", default="figures")
    a = p.parse_args()
    data, out = Path(a.data), Path(a.out)
    rows = table(data / "run_table.csv")
    base = [r for r in rows if r["condition"] == "baseline"]
    shared = [r for r in rows if r["condition"] == "shared"]
    clean = [r for r in shared if r["included"] == "1"]
    nums = []

    def note(name, value, unit=""):
        nums.append((name, f"{value:.4g}", unit))

    tracks = {}
    for r in rows:
        name = f"{r['condition']}_run{r['run']}"
        d = np.load(data / "series" / f"{name}.npz")
        tracks[r["condition"], r["run"]] = [an.tone_track(z) for z in d["tone"]]

    def phase(r, tau_ms=0.0):
        return an.aligned_phase(*tracks[r["condition"], r["run"]], tau_ms * 1e-3,
                                float(r["segment_start_s"]), float(r["segment_end_s"]))

    raw = {r["run"]: phase(r) for r in shared}
    ali = {r["run"]: phase(r, float(r["start_offset_ms"])) for r in shared}

    # Figure 6: residual of every record
    fig, ax = plt.subplots(figsize=(6.2, 3.7))
    sets = [(base, "residual_deg", ORANGE), (shared, "residual_deg", BLUE), (shared, "aligned_residual_deg", BLUE)]
    for i, (rr, col, c) in enumerate(sets):
        y = np.array([float(r[col]) for r in rr])
        ok = np.array([r["included"] == "1" for r in rr]) if i == 1 else np.ones(len(rr), bool)
        x = i + np.linspace(-0.27, 0.27, len(rr))
        ax.plot(x[ok], y[ok], "o", color=c, ms=5)
        if i == 1:
            ax.plot(x[~ok], y[~ok], "o", mfc="none", color=GREY, ms=6, label="excluded (phase step or start offset)")
            for q, v, r in zip(x[~ok], y[~ok], np.array([r["run"] for r in rr])[~ok]):
                ax.annotate(r, (q, v), xytext=(0, -11), textcoords="offset points", ha="center", fontsize=7, color=GREY)
        ax.hlines(y[ok].mean(), i - 0.34, i + 0.34, color="k", lw=1.2, label="mean" if i == 0 else None)
    b = np.array([float(r["white_noise_residual_deg"]) for r in shared])
    ax.hlines(b.mean(), 1.66, 2.34, color=GREY, ls="--", lw=1, label="white-noise bound, mean of 12")
    ax.set_yscale("log")
    ax.set_xticks(range(3), ["Independent oscillators\nas recorded, n = 12", "Shared clock\nas recorded, n = 9 + 3",
                             "Shared clock, start offset\nremoved, n = 12"])
    ax.set_ylabel("Filtered phase residual, deg\n(100 ms windows, 0.5 s detrend)")
    ax.set_ylim(bottom=0.007)
    ax.legend(loc="lower left")
    fig.savefig(out / "fig_residual_per_record.png")
    plt.close(fig)

    # Figure 7: phase over the whole record
    fig, axs = plt.subplots(3, 1, figsize=(6.2, 6.2), sharex=True)
    for r in base:
        y = detrended(phase(r))
        axs[0].plot(float(r["segment_start_s"]) + np.arange(len(y)) * 0.1, y / 360, lw=0.8, color=ORANGE, alpha=0.6)
    for r in clean:
        y, z = detrended(raw[r["run"]]), detrended(ali[r["run"]])
        axs[1].plot(np.arange(len(y)) * 0.1, y, lw=0.8, color=BLUE, alpha=0.7)
        axs[2].plot(np.arange(len(z)) * 0.1, z, lw=0.8, color=BLUE, alpha=0.7)
    axs[0].set_ylabel("Phase, cycles")
    axs[1].set_ylabel("Phase, deg")
    axs[2].set_ylabel("Phase, deg")
    axs[2].set_ylim(axs[1].get_ylim())
    for x, s in zip(axs, ("(a) independent oscillators, 12 records", "(b) shared clock, 9 records, as recorded",
                          "(c) the same 9 records after removing the start offset")):
        x.set_title(s, fontsize=9, loc="left")
    axs[2].set_xlabel("Time, s")
    fig.savefig(out / "fig_phase_timeseries.png")
    plt.close(fig)

    # Figure 8: integration window
    wins = np.array([1, 2, 5, 10, 20, 50, 100, 200])
    fig, ax = plt.subplots(figsize=(6.2, 3.6))
    for run, c, m in (("04", BLUE, "o"), ("08", ORANGE, "s")):
        r = next(q for q in shared if q["run"] == run)
        pa, pb = tracks["shared", run]
        t = np.arange(len(pa)) * 1e-3
        tau = float(r["start_offset_ms"]) * 1e-3
        ok = (t + tau >= 0) & (t + tau <= t[-1])
        for lab, d, ls in (("as recorded", 360 * (pa - pb), ":"),
                           ("start offset removed", 360 * (np.interp(t[ok] + tau, t, pa) - pb[ok]), "-")):
            v = [cl.pooled_std(cl.block_residuals(d[:len(d) // w * w].reshape(-1, w).mean(1), 1000 // w))[1] for w in wins]
            ax.loglog(wins, v, m + ls, color=c, ms=4, mfc=c if ls == "-" else "none", label=f"record {run}, {lab}")
            for w, q in zip(wins, v):
                note(f"record {run}, {lab}, window {w} ms, 1 s detrend", q, "deg")
            note(f"record {run}, {lab}, log-log slope 10 to 200 ms", np.polyfit(np.log10(wins[3:]), np.log10(v[3:]), 1)[0])
        if run == "08":
            rho = [cl.band_to_sample_snr_db(float(r[k]), 2.4e6) for k in ("snr8k_a_db", "snr8k_b_db")]
            bound = [cl.crb_phase_deg(*rho, int(2400 * w)) for w in wins]
            ax.loglog(wins, bound, "--", color=GREY, lw=1, label="white-noise bound, record 08")
            for w, q in zip(wins, bound):
                note(f"record 08, white-noise bound, window {w} ms", q, "deg")
    ax.set_xlabel("Integration window, ms")
    ax.set_ylabel("Phase residual, deg\n(1 s detrend, corrected for 2 fitted parameters)")
    ax.legend()
    fig.savefig(out / "fig_window_sweep.png")
    plt.close(fig)

    # Figure 9: noise added to one record, 10 realisations per level
    w = [q for q in table(data / "snr_sweep_shared_run08.csv") if float(q["align_ms"]) != 0]
    lv = sorted({float(q["added_rms_counts"]) for q in w})
    k = cl.detrend_factor(5)
    ms, sd, ex, bd, sn = [], [], [], [], []
    for s in lv:
        q = [z for z in w if float(z["added_rms_counts"]) == s]
        v = np.array([float(z["jitter_deg"]) for z in q])
        ms.append(v.mean())
        sd.append(v.std(ddof=1) if len(v) > 1 else 0)
        ex.append(k * np.mean([float(z["expected_white_deg"]) for z in q]))
        bd.append(k * np.mean([float(z["crb_deg"]) for z in q]))
        ga, gb = (np.mean([10 ** (-float(z[c]) / 10) for z in q]) for c in ("snr_a_db", "snr_b_db"))
        sn.append(-10 * np.log10((ga + gb) / 2))
        note(f"added {s:g} counts: SNR in 8 kHz", sn[-1], "dB")
        note(f"added {s:g} counts: residual, mean of {len(v)}", ms[-1], "deg")
        note(f"added {s:g} counts: residual, SD", sd[-1], "deg")
        note(f"added {s:g} counts: measured/expected for white noise", ms[-1] / ex[-1])
    note("excess over white noise at native SNR, rss", np.sqrt(ms[0] ** 2 - ex[0] ** 2), "deg")
    un = next(float(z["jitter_deg"]) for z in table(data / "snr_sweep_shared_run08.csv") if float(z["align_ms"]) == 0)
    fig, ax = plt.subplots(figsize=(6.2, 3.6))
    ax.errorbar(sn, ms, sd, fmt="o", color=BLUE, ms=5, capsize=2, label="measured, record 08, start offset removed")
    ax.plot(sn[0], un, "o", mfc="none", color=BLUE, ms=5, label="as recorded, no added noise")
    ax.plot(sn, ex, "-", color=ORANGE, lw=1, label="expected for white noise, this estimator")
    ax.plot(sn, bd, "--", color=GREY, lw=1, label="white-noise bound")
    ax.set_yscale("log")
    ax.set_xlabel("Tone SNR in 8 kHz, dB (harmonic mean of the two channels)")
    ax.set_ylabel("Filtered phase residual, deg\n(100 ms windows, 0.5 s detrend)")
    ax.legend()
    fig.savefig(out / "fig_snr_sweep.png")
    plt.close(fig)

    # Figure 10: detrending interval and lag
    fig, axs = plt.subplots(1, 2, figsize=(7.0, 3.5), sharey=False)
    ks = np.array([5, 10, 20, 50, 100, 150, 290])
    ls_ = np.unique(np.round(np.geomspace(1, 100, 13)).astype(int))
    groups = [("independent", [phase(r) for r in base], ORANGE, "o-"),
              ("shared, as recorded", [raw[r["run"]] for r in clean], BLUE, "s:"),
              ("shared, offset removed", [ali[r["run"]] for r in clean], BLUE, "o-")]
    for lab, ys, c, f in groups:
        ys = [y[:290] if len(y) >= 290 else y for y in ys]
        v = np.array([[cl.pooled_std(cl.block_residuals(y, q))[1] if len(y) >= q else np.nan for q in ks] for y in ys])
        u = np.array([[cl.lag_rms(y - y[0], q) if len(y) > q + 5 else np.nan for q in ls_] for y in ys])
        for x, xx, m in ((axs[0], ks * 0.1, v), (axs[1], ls_ * 0.1, u)):
            med = np.nanmedian(m, 0)
            x.loglog(xx, med, f, color=c, ms=4, mfc="none" if ":" in f else c, label=lab)
            x.fill_between(xx, np.nanmin(m, 0), np.nanmax(m, 0), color=c, alpha=0.10, lw=0)
        for q, e, lo, hi in zip(ks, np.nanmedian(v, 0), np.nanmin(v, 0), np.nanmax(v, 0)):
            note(f"{lab}: detrend {q * 0.1:g} s, median", e, "deg")
            note(f"{lab}: detrend {q * 0.1:g} s, min", lo, "deg")
            note(f"{lab}: detrend {q * 0.1:g} s, max", hi, "deg")
        for q, e in zip(ls_, np.nanmedian(u, 0)):
            note(f"{lab}: RMS change at lag {q * 0.1:g} s, median", e, "deg")
    axs[0].set_xlabel("Detrending interval, s")
    axs[0].set_ylabel("Phase residual, deg")
    axs[0].set_title("(a)", loc="left", fontsize=9)
    axs[1].set_xlabel("Lag, s")
    axs[1].set_ylabel("RMS phase change, deg (nothing removed)")
    axs[1].set_title("(b)", loc="left", fontsize=9)
    axs[0].legend(loc="upper left")
    axs[0].set_ylim(top=3e6)
    fig.savefig(out / "fig_detrend_and_lag.png")
    plt.close(fig)

    with open(out / "figure_numbers.csv", "w", newline="") as f:
        csv.writer(f).writerows([("quantity", "value", "unit"), *nums])


if __name__ == "__main__":
    main()
