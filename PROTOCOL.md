# Build and measurement protocol

Licence: CC-BY-4.0. Scope of this protocol: the clock modification of the donor board
described below and the two-receiver, single-tone measurement of the article.

## 1. Donor board

| Property | Value |
|---|---|
| Marking on the case | "DVB-T+FM+DAB, 820T2 & SDR" |
| ICs | RTL2832U demodulator, R820T2 tuner |
| Date on the PCB silkscreen | 2024 2 29 |
| Reference oscillator | position Y2, four-terminal can marked 28.800 MHz (active oscillator, TCXO) |

Compare your board with `figures/photos/` before starting. A board that differs in any of
these points needs its own identification (section 2).

**Active oscillator or crystal.** This modification replaces an *active* oscillator, whose
output pad drives the clock input of the RTL2832U. A two-terminal part (or a four-terminal can
with two pads grounded) is a passive crystal connected between the crystal input and output of the
RTL2832U. On such a board the clock has to be applied to the crystal *input* only, normally
through a coupling capacitor. That variant was not built or tested here.

## 2. Pad map of Y2

Component side up, orientation as in the photographs:

```
  GND | OUT     OUT is connected to RTL2832U pin 32
  ----+----
  NC  | Vcc     Vcc is diagonal to GND
```

Check it with the board unpowered:
1. GND: continuity to the USB connector shell.
2. Vcc: the pad diagonal to GND, continuity to the ungrounded side of the nearby decoupling capacitor.
3. OUT: continuity to the RTL2832U pin on the side facing the oscillator.
4. OUT must have no continuity to GND or Vcc.

## 3. Modification

1. Shield the inductor and the electrolytic capacitor next to Y2 with polyimide tape.
2. Remove the oscillator with hot air (300-330 deg C) and clean the pads.
3. Solder one PTFE-insulated lead (0.07 mm2, 100 mm, equal length for all receivers) to OUT and one to GND. Leave Vcc and NC open.
4. Fix both leads mechanically where they leave the board.
5. Repeat check 2.4.
6. Connect OUT to CLK0 and GND to the ground of the Si5351A board. The connection is direct (DC-coupled).
   The receiver does not enumerate without this clock.
   The waveform at the receiver input was not measured; `journal/clock_check/` describes a later check at the board end of the leads.

## 4. Programming two Si5351A boards with the same address

Both boards answer at I2C address 0x60, so only one may be on the bus at a time.
The registers are volatile but are kept as long as the board stays powered.

1. Connect SDA/SCL of the clock board only. Run `capture/si5351_clk_28M8.py`.
2. Disconnect SDA/SCL of the clock board. **Leave its supply and ground connected.**
3. Connect SDA/SCL of the test-tone board. Run `capture/si5351_cw_100M.py`.
4. After any interruption of the supply of the clock board, repeat from step 1.

## 5. Test tone

In the measurements of the article the test-tone board radiated over a short air path to both
receivers. `si5351_cw_100M.py` enables CLK0 and CLK1; a cabled arrangement with one output per
receiver is therefore possible with the same script, but it is **not** the arrangement that was
used. The tone (100 MHz) lies in the FM broadcast band and must dominate at both receivers.

## 6. Checks before a session

1. `rtl_test -s 2400000` for one minute per receiver: no "lost at least" messages. Do not use
   `rtl_test -t`; that option runs a benchmark for the E4000 tuner.
2. `python3 capture/check_tone.py --dev 0` and `--dev 1`: tone near +200 kHz, clipping below 0.5 %.
3. Sample clock, if reported: `rtl_test -p60 -s 2400000` for at least 10 minutes per receiver,
   repeated three times. The value is relative to the host clock. Report mean and scatter.

## 7. Capture

    cd capture
    python3 record_campaign.py --session <new label> --condition baseline --runs 12 \
        --sn-a 1002 --sn-b 1003 --freq 99.8e6 --gain 32.8 --len 30 --tx "Si5351A 100 MHz, radiated"

`rtl_sdr -g 0` switches this program to automatic gain; use a value from the list printed by
`rtl_test`. The two receivers are started as separate processes. Their records therefore begin at
different times, and the offset changes from run to run (3 ms typical, 0.67 s in one of our 12
records). Section 9 estimates it.

## 8. Quality criteria

`CRITERIA` in `analysis/coherence_lib.py`. They do not use the phase residual: complete and equally long
files, no loss reported by the receiver program, no abrupt phase step above 15 degrees, start offset
below 100 ms (shared clock only; for independent clocks it cannot be determined), SNR at least 20 dB in
8 kHz. They were written after the June 2026 records had been inspected; for new measurements fix them
before the capture. A loss of k samples shifts the phase by about k times 31 degrees at the tone offset
used here, so some losses are not visible as a step; a change of the start offset within a record
reveals losses above about 0.1 ms. Rejected records stay in the tables together with the reason.

## 9. Analysis

    python3 analysis/extract_series.py --raw raw_iq --out data/series
    python3 analysis/analyze_series.py --series data/series --out data
    python3 analysis/aggregate_table.py data/run_table.csv --out data
    python3 analysis/make_figures.py --data data --out figures

The start offset is found from the slow frequency change of the test tone, which both receivers
see: a time offset tau turns it into an apparent phase change 360 tau (f(t) - f(0)). It needs a
tone whose frequency changes by about 1 Hz or more during the record. A noise source common to both
channels is the more general method and is what KrakenSDR uses.

Without hardware: `sh run_synthetic_campaign.sh` and `python3 analysis/validate.py`.
