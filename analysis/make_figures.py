#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Data figures of the article, drawn only from tables on disk.

  python3 analysis/make_figures.py --data data --out figures

Reads run_table.csv, shared_run04_phase.csv, shared_run08_phase.csv,
floor_shared_run04.csv and jitter_vs_snr_shared_run08.csv. Prints the numbers quoted
in the text and writes them to <out>/figure_numbers.csv.
"""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import coherence_lib as cl

BLUE, RED, GREY = "#1f77b4", "#d62728", "#777777"
COLORS = {"04": BLUE, "08": "#e08214"}
DT, F0 = 0.1, 100e6
plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.alpha": 0.3, "legend.fontsize": 8,
                     "savefig.dpi": 300, "figure.constrained_layout.use": True})


def table(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="data")
    p.add_argument("--out", default="figures")
    a = p.parse_args()
    data, out = Path(a.data), Path(a.out)
    nums = []

    def note(name, value, unit):
        nums.append((name, f"{value:.5g}", unit))

    # Residual per record
    rows = table(data / "run_table.csv")
    fig, ax = plt.subplots(figsize=(6.2, 3.6))
    groups = [("baseline", "B", "Independent TCXOs\n(n = 12)"), ("shared", "S1", "Shared clock,\nsession S1 (n = 8)"),
              ("shared", "S2", "Shared clock, session S2\n(n = 9 + 3 excluded)")]
    for i, (cond, ses, _) in enumerate(groups):
        r = [x for x in rows if x["condition"] == cond and x["session"] == ses]
        x = i + np.linspace(-0.25, 0.25, len(r))
        y = np.array([float(q["jitter_deg"]) for q in r])
        inc = np.array([q["included"] == "1" for q in r])
        c = RED if cond == "baseline" else BLUE
        ax.plot(x[inc], y[inc], "o", color=c, ms=5)
        ax.plot(x[~inc], y[~inc], "o", mfc="none", color=GREY, ms=6,
                label="excluded by the R1 beat filter")
        ax.hlines(y[inc].mean(), i - 0.32, i + 0.32, color="k", lw=1.2, label="mean of included" if i == 0 else None)
    ax.set_yscale("log")
    ax.set_xticks(range(3), [g[2] for g in groups])
    ax.set_ylabel("Filtered phase residual, deg\n(100 ms windows, 0.5 s detrend)")
    h, lab = ax.get_legend_handles_labels()
    d = dict(zip(lab, h))
    ax.legend(d.values(), d.keys(), loc="upper right")
    fig.savefig(out / "fig_residual_per_record.png")
    plt.close(fig)

    # Phase of the two archived shared-clock records
    ph = {r: np.genfromtxt(data / f"shared_run{r}_phase.csv", delimiter=",", names=True)["phase_deg"]
          for r in COLORS}
    t = np.arange(300) * DT
    fig, axs = plt.subplots(2, 1, figsize=(6.2, 4.6), sharex=True)
    for r, y in ph.items():
        f, _ = cl.slope_freq(y, DT)
        det = y - np.polyval(np.polyfit(t, y, 1), t)
        axs[0].plot(t, y - y[:10].mean(), color=COLORS[r], label=f"record {r}: slope {f * 1e3:+.2f} mHz")
        axs[1].plot(t, det, color=COLORS[r], label=f"record {r}: rms {np.sqrt((det ** 2).sum() / 298):.2f} deg")
        fixed = y[10:] - y[:10].mean()
        note(f"run{r} slope", f * 1e3, "mHz")
        note(f"run{r} slope", f * 360, "deg/s")
        note(f"run{r} fixed calibration rms", np.sqrt(np.mean(fixed ** 2)), "deg")
        note(f"run{r} fixed calibration max", np.abs(fixed).max(), "deg")
        note(f"run{r} largest step between windows", np.abs(np.diff(y)).max(), "deg")
        for tau in (1, 5):
            note(f"run{r} Allan deviation at {tau} s", cl.allan_deviation(y, int(tau / DT), DT, F0), "")
        for lag in (0.1, 1, 5):
            note(f"run{r} lag rms at {lag} s", cl.lag_rms(y, int(round(lag / DT))), "deg")
    axs[0].set_ylabel("Phase relative to\nfirst second, deg")
    axs[1].set_ylabel("After one 30 s\nlinear fit, deg")
    axs[1].set_xlabel("Time, s")
    for x in axs:
        x.legend()
    fig.savefig(out / "fig_phase_timeseries.png")
    plt.close(fig)

    # Sensitivity to the detrending interval
    fig, ax = plt.subplots(figsize=(6.2, 3.4))
    ks = [5, 10, 20, 50, 100, 150, 300]
    for r, y in ph.items():
        v = [cl.pooled_std(cl.block_residuals(y, k)) for k in ks]
        ax.loglog([k * DT for k in ks], [q[1] for q in v], "o-", color=COLORS[r], label=f"record {r}, dof-corrected")
        ax.loglog([k * DT for k in ks], [q[0] for q in v], "x:", color=COLORS[r], label=f"record {r}, pooled SD as in R1")
        for k, q in zip(ks, v):
            note(f"run{r} detrend {k * DT:g} s pooled", q[0], "deg")
            note(f"run{r} detrend {k * DT:g} s dof-corrected", q[1], "deg")
    ax.set_xlabel("Detrending interval, s")
    ax.set_ylabel("Phase residual, deg")
    ax.legend()
    fig.savefig(out / "fig_detrend_sensitivity.png")
    plt.close(fig)

    # Residual versus integration window
    w = table(data / "floor_shared_run04.csv")
    x = np.array([float(q["win_ms"]) for q in w])
    y = np.array([float(q["jitter_pooled_deg"]) for q in w])
    s_all = np.polyfit(np.log10(x), np.log10(y), 1)[0]
    s_long = np.polyfit(np.log10(x[2:]), np.log10(y[2:]), 1)[0]
    note("window sweep slope 2-200 ms", s_all, "")
    note("window sweep slope 10-200 ms", s_long, "")
    fig, ax = plt.subplots(figsize=(6.2, 3.4))
    ax.loglog(x, y, "o-", color=BLUE, label=f"measured, record 04 (slope {s_all:.2f}; {s_long:.2f} from 10 ms)")
    ax.loglog(x, y[2] * np.sqrt(x[2] / x), "--", color=GREY, label="slope $-1/2$ through the 10 ms point")
    ax.set_xlabel("Integration window, ms")
    ax.set_ylabel("Phase residual, deg\n(5 s detrend)")
    ax.legend()
    fig.savefig(out / "fig_window_sweep.png")
    plt.close(fig)

    # Residual versus SNR with the absolute bound
    w = table(data / "jitter_vs_snr_shared_run08.csv")
    x = np.array([float(q["snr_8khz_db"]) for q in w])
    y = np.array([float(q["jitter_pooled_deg"]) for q in w])
    fs, n = 2.4e6, 240_000
    # The R1 estimator took the median noise bin for its mean and so read 1.59 dB high.
    median_bias = -10 * np.log10(np.log(2))

    def bound(snr, fn=cl.crb_phase_deg):
        rho = cl.band_to_sample_snr_db(snr - median_bias, fs)
        return fn(rho, rho, n) * cl.detrend_factor(5)

    e = np.array([bound(s, cl.white_noise_phase_deg) for s in x])
    b = np.array([bound(s) for s in x])
    for s, q, z, w1 in zip(x, y, b, e):
        note(f"SNR {s} dB measured/bound", q / z, "")
        note(f"SNR {s} dB measured/expected for white noise", q / w1, "")
    note("bound at native SNR", b[0], "deg")
    note("excess over white noise at native SNR, rss", np.sqrt(y[0] ** 2 - e[0] ** 2), "deg")
    note("SNR sweep slope, 40.8-24.3 dB", np.polyfit(x[:4], np.log10(y[:4]), 1)[0], "decade/dB")
    note("SNR sweep slope, 24.3-9.2 dB", np.polyfit(x[3:], np.log10(y[3:]), 1)[0], "decade/dB")
    fig, ax = plt.subplots(figsize=(6.2, 3.6))
    ax.semilogy(x, y, "o-", color=BLUE, label="measured, record 08 (one noise realisation)")
    xx = np.linspace(8, 42, 50)
    ax.semilogy(xx, [bound(s, cl.white_noise_phase_deg) for s in xx], "-", color=RED, lw=1,
                label="expected for white noise, this estimator")
    ax.semilogy(xx, [bound(s) for s in xx], "--", color=GREY, lw=1, label="Cramer-Rao bound")
    ax.set_xlabel("Tone SNR in 8 kHz as computed in R1, dB")
    ax.set_ylabel("Phase residual, deg\n(100 ms windows, 0.5 s detrend)")
    ax.legend()
    fig.savefig(out / "fig_snr_sweep.png")
    plt.close(fig)

    # Lag structure function
    fig, ax = plt.subplots(figsize=(6.2, 3.4))
    ms = np.unique(np.round(np.geomspace(1, 100, 16)).astype(int))
    for r, y in ph.items():
        det = y - np.polyval(np.polyfit(t, y, 1), t)
        ax.loglog(ms * DT, [cl.lag_rms(y, m) for m in ms], "o-", color=COLORS[r], label=f"record {r}")
        ax.loglog(ms * DT, [cl.lag_rms(det, m) for m in ms], "x:", color=COLORS[r],
                  label=f"record {r}, 30 s linear trend removed")
    ax.set_xlabel("Lag, s")
    ax.set_ylabel("RMS phase change, deg")
    ax.legend()
    fig.savefig(out / "fig_structure_function.png")
    plt.close(fig)

    for r in ("01", "02"):
        y = np.genfromtxt(data / f"baseline_run{r}_phase.csv", delimiter=",", names=True)["phase_deg"]
        note(f"baseline run{r}: windows with |step| > 90 deg", 100 * np.mean(np.abs(np.diff(y)) > 90), "%")
    with open(out / "figure_numbers.csv", "w", newline="") as f:
        csv.writer(f).writerows([("quantity", "value", "unit"), *nums])
    for q in nums:
        print("{:48s} {:>10s} {}".format(*q))


if __name__ == "__main__":
    main()
