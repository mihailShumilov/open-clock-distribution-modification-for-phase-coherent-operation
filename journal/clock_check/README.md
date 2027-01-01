# Oscilloscope check of the shared clock, 28 December 2026

This check was made after the measurements of the article. It is **not** a measurement at the
receiver inputs: the receivers are closed in their cases and the pads could not be reached.

| Item | Value |
|---|---|
| Circuit | CLK0 of the Si5351A connected to the clock leads of the receivers SN 1002 and SN 1003; no buffer, resistor or capacitor in the path |
| Path | 100 mm lead from the board to the case of each receiver, plus a soldered jumper (about 30 mm, estimated from a photograph) and the wire from the Si5351A module to the board (length not recorded) |
| Difference from June 2026 | the circuit was re-created on a later board, so the total path is longer |
| Supply of the Si5351A | 3.14 V |
| Probe points | board end of the clock lead of SN 1002 (CH1) and of SN 1003 (CH2) |
| Instrument | FNIRSI-1014D, 10:1 probes, DC coupling, 1 V/div |
| Function | both receivers streamed at 2.4 Msps for 30 s; one loss message each (164 and 128 bytes) |

| Picture | Displayed frequency, CH1 / CH2 | Mean | Peak-to-peak |
|---|---|---|---|
| `screen_10ns_per_div.jpg` | 28.8 / 28.8 MHz | 1.49 / 1.65 V | 2.32 / 2.45 V |
| `screen_50ns_per_div.jpg` | 28.7 / 28.8 MHz | 1.44 / 1.51 V | 2.24 / 2.11 V |

The pictures are the graticule area of photographs of the screen, corrected for perspective.
CH1 and CH2 are nearly the same electrical node, so the differences between them (up to 0.16 V
in the mean) indicate the error of the readings.

**What the check shows.** A 28.8 MHz clock is present on both leads, with a mean level near half
of the supply voltage.

**What it does not show.** Edges, overshoot and true amplitude: the harmonics of a 28.8 MHz square
wave start at 86.4 MHz and the bandwidth of the instrument was not verified. The displayed
peak-to-peak values are readings of this instrument, not the amplitude at the receiver.

**Alternating peak height at 50 ns/div.** This is attributed to the instrument. Two sinusoids
fitted to the traces (`analysis/clock_trace_fit.py`) have frequencies of 28.8 and 13.6 MHz in both
channels. The third harmonic, 86.4 MHz, appears at 100 - 86.4 = 13.6 MHz if it is sampled at
100 MSa/s. A true half-frequency component would be at 14.4 MHz and fits about three times worse.
The alternation is absent at 10 ns/div. The sampling rate was inferred, not measured.
