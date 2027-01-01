# Shared reference clock for RTL-SDR receivers: code and data

Reproduction package for the HardwareX article *"An open clock-distribution modification for
phase-coherent operation of commodity RTL-SDR receivers"*, revision R2.

Archived releases: R2 https://doi.org/10.5281/zenodo.25873410 (this package and the raw records);
v1.0 (first revision) https://doi.org/10.5281/zenodo.20633037.

**Result.** One pair of receivers, 12 records of 30 s before and 12 after the modification, one
frequency (100 MHz). Filtered phase residual (100 ms windows, straight line removed in every
0.5 s):

<!-- summary table: data/summary_table.md -->
| State | Records | Mean, deg | SD, deg |
|---|---|---|---|
| Independent oscillators | 12 | 7.27 | 3.26 |
| Shared clock, as recorded | 9 of 12 | 0.085 | 0.062 |
| Shared clock, start offset of the records removed | 12 of 12 | 0.035 | 0.012 |

This is a short-term residual, not the total phase error. Sharing the clock does not align the
samples of the two receivers and does not set their phase: the start time differed by up to 0.67 s
between the two records of a pair, and a constant frequency difference of 0 to 9 mHz remained.

## Layout

| Path | Content |
|---|---|
| `PROTOCOL.md` | build, programming, capture and analysis protocol |
| `capture/` | Si5351A configuration, capture program, tone check (receiver host) |
| `analysis/` | reduction, statistics, validation, figures (any computer) |
| `data/` | reduced series of all 24 records, run table, sweeps; see `data/README.md` |
| `figures/` | figures, photographs, numbers quoted in the text (`figure_numbers.csv`) |
| `journal/` | per-unit log; oscilloscope check of the clock (`clock_check/`) |
| `LICENSES/` | licence of every file |

## Reproduce the tables and figures

Tested with Python 3.13, numpy 2.5 and matplotlib 3.11 (`pip install -r requirements.txt`). About one minute.

```bash
python3 analysis/analyze_series.py --series data/series --out data
python3 analysis/aggregate_table.py data/run_table.csv --session1 data/r1/r1_values.csv --out data
python3 analysis/make_figures.py --data data --out figures
```

From the raw records (separate files `<condition>_run<NN>_ch0.iq`, `_ch1.iq` and `.json` of the
Zenodo record, 24 pairs, 7 GB, not on GitHub). Put them in one folder, here `raw_iq`; verify them
there with `sha256sum -c SHA256SUMS.txt` (the same values are stored in the `.npz` files):

```bash
python3 analysis/extract_series.py --raw raw_iq --out data/series
python3 analysis/jitter_vs_snr_sweep.py --rec raw_iq/shared_run08 --align-ms=-3.05 \
    --sigmas 0,1,2,4,8,16,32,48 --repeats 10 --out results
```

Without raw records or hardware:

```bash
python3 analysis/validate.py            # estimators against known values
sh run_synthetic_campaign.sh            # whole chain on synthetic records
```

## Changes since v1.0

- The synthetic check that was described as "about 1 %" is replaced by `validate.py`. The statistic
  of v1.0 returns 0.775 of a white phase error because two parameters are fitted to five points.
- The FFT-peak beat estimate is not used for small offsets: it returns 0.003 Hz for a true 0.1 Hz.
- The beat search is limited to +/-10 kHz. The unrestricted search locked to a product of the test
  tone with another carrier in one record.
- Quality criteria are phase steps, start offset, SNR and completeness. The filter of v1.0 (beat
  above 10 kHz or beat scatter above 2 kHz) rejects record 11 only, not records 07 and 09 as v1.0 stated.
- The phase series of the independent-oscillator state in v1.0 were unwrapped wrongly (100 ms steps
  at 70 to 270 Hz beat). They and the structure-function comparison based on them are withdrawn.
- Raw records, reduced series, protocol and licence texts are included.
