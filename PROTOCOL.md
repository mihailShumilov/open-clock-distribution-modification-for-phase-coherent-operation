# Build and measurement protocol

Licence: CC-BY-4.0. Scope of this protocol: the clock modification of the donor board
described below and the two-receiver, single-tone measurement of the article.

## 1. Donor board

| Property | Value |
|---|---|
| Marking on the case | "DVB-T+FM+DAB, 820T2 & SDR" |
| ICs | RTL2832U demodulator, R820T2 tuner |
| Date on the PCB silkscreen | 2024 2 29 |
| Reference part | position Y2, four pads, marked 28.800 MHz, about 3.3 x 2.5 mm (estimated from the photograph); passive crystal (two diagonal pads connected, checked on one removed part) |
| Clock source | Si5351A-type breakout, chip marked MS5351M |

Compare your board with `figures/photos/` before starting. A board that differs in any of
these points needs its own identification (section 2).

**Active oscillator or crystal.** The board used here has a passive crystal, connected between two
terminals of an amplifier in the receiver chip. The external clock is applied directly (DC-coupled)
to one terminal and the other is left open. AC coupling and a reduced level were not compared.
An active oscillator has a supply pad and drives a clock input; a board with that type was not
tested. To tell them apart, measure the removed part: on a four-pad crystal two diagonal pads are
normally connected to each other (and to the metal lid), on an active oscillator normally no two
pads are.

## 2. Pad map of Y2

Component side up, orientation as in the photographs:

```
  ground          | crystal terminal: clock is applied here
  ----------------+----------------------
  crystal         | connected to ground pad inside the
  terminal        | crystal; board trace to an unused position
```

In the photographs (`figures/photos/p3.png`, `p4.png`) a trace leads from the upper right pad to pin 8
of the R820T2 tuner (second pin from the top on the side facing Y2). This was read from the
photographs and not confirmed by a continuity measurement.

Check it with the board unpowered:
1. Upper left pad: continuity to the USB connector shell.
2. Upper right pad: no continuity to ground.

## 3. Modification

1. Shield the inductor and the electrolytic capacitor next to Y2 with polyimide tape.
2. Remove the crystal at Y2 with hot air (300-330 deg C) and clean the pads.
3. Solder one PTFE-insulated lead (0.07 mm2, 100 mm, equal length for all receivers) to the upper right pad and one to the upper left (ground) pad. Leave the two lower pads open.
4. Fix both leads mechanically where they leave the board.
5. Repeat check 2 of section 2.
6. Connect the clock lead to CLK0 and the ground lead to the ground of the Si5351A board. The connection is direct (DC-coupled).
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
