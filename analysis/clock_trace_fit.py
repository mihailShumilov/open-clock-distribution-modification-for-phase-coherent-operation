#!/usr/bin/env python3
"""Fit two sinusoids to the traces of journal/clock_check/screen_50ns_per_div.jpg.

The picture is the 14 x 8 division graticule at 100 px per division (50 ns and 1 V per division).
Requires Pillow in addition to requirements.txt.
"""
import os
import numpy as np
from PIL import Image
from scipy.optimize import least_squares

PICTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                       "journal", "clock_check", "screen_50ns_per_div.jpg")


def trace(mask):
    """Mean row of the coloured trace in every column -> time (us), voltage (V, arbitrary zero)."""
    t, v = [], []
    for col in range(40, 1350):              # skip the channel and trigger markers
        rows = np.flatnonzero(mask[:, col])
        if len(rows) > 1:
            t.append(col * 0.5e-3)
            v.append(-rows.mean() / 100)
    return np.array(t), np.array(v)


def fit(t, v, freqs):
    """Linear least squares for an offset and one sinusoid per frequency (MHz)."""
    a = np.column_stack([np.ones_like(t)] + [f(2 * np.pi * fr * t) for fr in freqs
                                             for f in (np.cos, np.sin)])
    return v - a @ np.linalg.lstsq(a, v, rcond=None)[0]


def main():
    r, g, b = np.moveaxis(np.asarray(Image.open(PICTURE).convert("RGB")).astype(int), 2, 0)
    ch1 = np.minimum(r, g) - b > 50
    ch2 = np.minimum(g, b) - r > 50
    ch1[:230] = ch1[495:] = False
    ch2[:470] = False
    for name, mask in (("CH1", ch1), ("CH2", ch2)):
        t, v = trace(mask)
        best = least_squares(lambda f: fit(t, v, f), [28.8, 14.0]).x
        print(f"{name}: free fit {best[0]:.2f} and {best[1]:.2f} MHz; residual (V rms): "
              + ", ".join(f"28.8 + {f} MHz {fit(t, v, [28.8, f]).std():.3f}" for f in (13.6, 14.4)))


if __name__ == "__main__":
    main()
