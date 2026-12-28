# Data

Licence: CC-BY-4.0.

| File | Content |
|---|---|
| `series/<condition>_run<NN>.npz` | reduction of one raw pair to 1 ms means (`extract_series.py`): `tone` (2 x n complex tone amplitude relative to `f0`), `cross` (mean of a times conj(b)), `power`, `clip`, `psd`, `n_samples`, `sha256` of both raw files, `meta` (the capture .json) |
| `run_table.csv` | one line per record, excluded records included, with the reason (`analyze_series.py`) |
| `summary_table.csv`, `.md` | means, SD, Student-t intervals, bootstrap ratios (`aggregate_table.py`) |
| `phase/*.csv` | 100 ms phase of every record, nothing subtracted; `*_aligned.csv` after removing the start offset, longest part without a phase step |
| `snr_sweep_shared_run08.csv` | noise added to raw record shared_run08, 10 independent realisations per level (`jitter_vs_snr_sweep.py --align-ms=-3.05`, seeds 11 to 15 with two repeats each) |
| `units12_shared.npz` | one 25.6 s pair of receivers #1 and #2 on the shared clock, FM broadcast signals, 2026-06-08 (`analysis/units12.py`) |
| `r1/` | tables behind the previous version of the article, kept for comparison |

## Sessions

| Condition | Date | Records | Raw data |
|---|---|---|---|
| independent oscillators | 2026-06-08, 22:28 to 22:34 | 12 | yes |
| shared clock | 2026-06-10, 14:20 to 14:28 | 12 | yes |
| shared clock, earlier session "S1" | 2026-06 | 8 values in `r1/r1_values.csv` | **no**, records were not kept |

Same two receivers (SN 1002 and 1003), 2.4 Msps, gain 32.8 dB, receiver frequency 99.8 MHz, tone at 100 MHz
radiated by a second Si5351A board. The antenna-side arrangement was not logged in more detail;
the `tx_source` text differs between the two sessions.

## Records with a defect

| Record | Observation |
|---|---|
| baseline 02, 07 | one phase step in each channel, about 55 ms apart: lost samples in both receivers |
| shared 07 | the same at 1.64 s and 1.69 s; the time offset between the channels changes from -3 to -55 ms |
| shared 09 | one step of 171 deg in channel 1 at 19.36 s, offset between the channels unchanged within 0.1 ms: a loss of few samples |
| shared 11 | channel 1 starts 0.67 s away from channel 0; no loss of samples. With the offset removed the record is like the others |

## Columns of `run_table.csv`

- `residual_deg`: statistic of the article (100 ms windows, line removed per 0.5 s, SD over all residuals), wideband product, whole record.
- `residual_dof_deg`: the same with the degrees of freedom corrected.
- `slope_hz`, `detrended_30s_deg`, `fixed_cal_rms_deg`: whole record: slope of the phase, rms about one straight line, rms relative to the mean phase of the first second.
- `step_times_s`, `segment_*`: phase steps above 15 deg, longest part between them and its statistics.
- `start_offset_ms`: time by which record 0 has to be read later to match record 1; `_first_half`, `_second_half`: independent estimates.
- `aligned_*`: statistics of that part after removing the offset; `aligned_slope_mhz` is the remaining constant frequency difference.
- `white_noise_residual_deg`: value of `residual_deg` for white noise at the measured SNR.
- `deg_per_lost_sample`: phase step produced by one lost sample.
