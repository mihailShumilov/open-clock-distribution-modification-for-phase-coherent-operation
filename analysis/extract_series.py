#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Reduce every raw pair to a small .npz that is sufficient for all phase statistics.

  python3 analysis/extract_series.py --raw raw_iq --out data/series

Per 1 ms sub-window: complex tone amplitude of each channel (relative to the fixed
frequency f0), complex mean of a*conj(b), mean power, fraction of samples at the ADC
limits; per record: averaged power spectrum (4096 bins) and SHA-256 of the raw files.
Needs only numpy and about 50 MB of memory. Existing outputs are skipped, so an
interrupted run can be repeated.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

import coherence_lib as cl


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for part in iter(lambda: f.read(1 << 22), b""):
            h.update(part)
    return h.hexdigest()


def extract(fa, fb, fs, sub_ms=1.0, chunk=100, nfft=4096):
    nsub = int(round(fs * sub_ms / 1000))
    n = min(cl.iq_num_samples(fa), cl.iq_num_samples(fb)) // nsub
    f0 = cl.find_cw_offset(fa, fs)
    tone = np.empty((2, n), np.complex64)
    cross = np.empty(n, np.complex64)
    power, clip = np.empty((2, n), np.float32), np.empty((2, n), np.float32)
    psd, count = np.zeros((2, nfft)), 0
    win = np.hanning(nfft).astype(np.float32)
    for k in range(0, n, chunk):
        m = min(chunk, n - k)
        z = [cl.load_iq_chunk(f, k * nsub, m * nsub) for f in (fa, fb)]
        lo = np.exp(-2j * np.pi * ((f0 / fs * (k * nsub + np.arange(m * nsub))) % 1.0))
        for i in range(2):
            lim = (np.abs(z[i].real) > 127) | (np.abs(z[i].imag) > 127)
            clip[i, k:k + m] = lim.reshape(m, nsub).mean(1)
            z[i] = z[i] - z[i].mean()
            tone[i, k:k + m] = (z[i] * lo).reshape(m, nsub).mean(1)
            power[i, k:k + m] = (np.abs(z[i]) ** 2).reshape(m, nsub).mean(1)
            seg = z[i][:len(z[i]) // nfft * nfft].reshape(-1, nfft)
            psd[i] += (np.abs(np.fft.fft(seg * win, axis=1)) ** 2).sum(0)
        count += len(seg)
        cross[k:k + m] = (z[0] * np.conj(z[1])).reshape(m, nsub).mean(1)
    return dict(fs=fs, sub_ms=sub_ms, f0=f0, tone=tone, cross=cross, power=power, clip=clip,
                psd=(psd / count / (win ** 2).sum()).astype(np.float32),
                n_samples=[cl.iq_num_samples(f) for f in (fa, fb)])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--raw", required=True)
    p.add_argument("--out", default="data/series")
    p.add_argument("--only", default="*", help="glob on the record name, e.g. 'shared_run0*'")
    a = p.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for fa in sorted(Path(a.raw).glob(f"{a.only}_ch0.iq")):
        name = fa.name[:-7]
        dst = out / f"{name}.npz"
        fb = fa.with_name(f"{name}_ch1.iq")
        if dst.exists() or not fb.exists():
            continue
        jp = fa.with_name(f"{name}.json")
        meta = json.loads(jp.read_text()) if jp.exists() else {}
        d = extract(fa, fb, float(meta.get("sps", 2.4e6)))
        d.update(meta=json.dumps(meta), sha256=[digest(fa), digest(fb)])
        tmp = out / f".{name}.tmp.npz"
        np.savez_compressed(tmp, **d)
        tmp.replace(dst)
        print("->", dst, flush=True)


if __name__ == "__main__":
    main()
