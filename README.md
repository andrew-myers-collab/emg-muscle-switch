> **WARNING:** This is a hobby prototype, not a medical device. Electrodes touch the skin. Power the EMG
module from batteries only. Connect the board to a computer only through a USB isolator, or to a laptop
that runs on battery with its charger unplugged. Stop and remove the electrodes if the skin becomes red
or sore. Do not use it to control anything where a missed or false click can cause harm.

# emg-muscle-switch

[![ci](https://github.com/andrew-myers-collab/emg-muscle-switch/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/emg-muscle-switch/actions/workflows/ci.yml)

## Problem
Some people cannot press a button but can tense one muscle a little. Commercial EMG switches cost a lot.
`emgswitch` turns a surface EMG signal into one keyboard key press (the spacebar). It filters the signal,
makes an envelope, calibrates a threshold with hysteresis, and sends a key. The detector is tested on
synthetic signals only.

## How it works
```
ADC volts -> x = volts - 1.65 -> high-pass 20 Hz -> notch 60 (or 50) Hz -> |y| -> low-pass 6 Hz = env
env -> calibration (0-10 s) -> hysteresis detector -> press / release / hold -> USB key
```
All three filters are RBJ Audio EQ Cookbook biquads (direct form I, normalized by a0) at 1000 Hz.
Gains come from |H(e^jw)| of the coefficients (`python -m emgswitch filters`):

| Biquad | f0, Q | Check | Gain | Limit |
|---|---|---|---|---|
| High-pass | 20 Hz, 0.7071 | 5 Hz / 100 Hz | -24.12 dB / -0.01 dB | <= -20 / >= -0.5 dB |
| Notch | 60 Hz, 30 | 60 Hz / 50 Hz / 70 Hz | -240 dB (floor) / -0.03 dB / -0.05 dB | <= -30 / >= -1 dB |
| Low-pass | 6 Hz, 0.7071 | 50 Hz / 1 Hz | -36.98 dB / -0.00 dB | <= -35 / >= -0.5 dB |

The core modules (`biquad.py`, `chain.py`, `calib.py`, `detect.py`, `config.py`) import only `math`, so the
same code runs on the PC and in CircuitPython. A test checks this.

## Quick start
Python 3.12 or later, standard library only.
```
python -m emgswitch demo                       # generate 13 synthetic files, run all, compare
python -m emgswitch run samples/clicks.csv     # one file, text output
python -m emgswitch run samples/clicks.csv --format json -o out.json
python -m emgswitch filters --mains 50         # coefficients and gain checks
python -m emgswitch generate my-set --seed 3   # write the synthetic set
python -m unittest discover -s tests -t .      # 42 tests
```
Exit codes for `run`: 0 = ran, 1 = calibration refused (CAL002) or lead-off fault (FLT001), 2 = usage or CSV
error. `demo` exits 1 on any mismatch. `--mode tap|hold` is accepted for the same meaning as the firmware;
the PC output lists events, not key reports.

## Sample output
```
$ python -m emgswitch run samples/clicks.csv
clicks.csv: 10 click(s), 0 hold(s); on=0.060 V off=0.032 V
  11.079 s  press
  11.407 s  release
  12.581 s  press
  12.911 s  release
  ...
$ python -m emgswitch demo
clicks.csv       10 click(s)  expected 10     OK
...
chatter.csv      1 click(s)   expected 1      OK
fatigue.csv      12 click(s)  expected 12     OK
lead_off.csv     FLT001       expected FLT001 OK
weak_cal.csv     CAL002       expected CAL002 OK
13 file(s): 13 OK, 0 mismatch
```

## Calibration steps for the user
The CSV and the firmware use the same 10 s block.
1. Sit still and relax the muscle. Push the button. The LED blinks slowly for 5 s.
2. When the LED is on and steady, squeeze the muscle hard for 3 s.
3. When the LED goes off, relax for 2 s.
4. Read the serial console. `CAL001 on=... off=...` means the switch is ready.
5. If you see `CAL002 signal too weak: check electrodes`, move the electrodes and do the steps again.

Calibration uses env on 1-5 s for the rest mean (mu) and SD (sigma), skips 1 s of filter settling,
and takes MVC as the 95th percentile (nearest rank) of env on 5-8 s. CAL002 refuses when
MVC - mu < 6 sigma or MVC - mu < 0.02 V.

## Detection rules
| Rule | Value | Effect |
|---|---|---|
| On threshold | mu + 0.30 (MVC - mu) | env must stay at or above it for 50 ms to press |
| Off threshold | mu + 0.15 (MVC - mu) | env must stay below it for 80 ms to release |
| Press time | first sample of the 50 ms run | one press = one click |
| Refractory | 250 ms after a release | a run cannot start inside it |
| Hold | PRESSED for 1000 ms | one `hold` event |
| Baseline | mu += 0.0005 (env - mu) | only in IDLE with env below off; span stays fixed |
| ART001 | \|x\| > 1.55 V for >= 20 ms | `artifact` event; no run can start until 300 ms after the last such sample |
| FLT001 | raw within 0.05 V of a rail, or SD < 0.0005 V in each 50-sample block, for 2 s | `fault`, exit 1; firmware blinks at 2 Hz and sends no keys |
| Tap mode | key down and up at press | |
| Hold mode | key down at press, up at release | |

## Synthetic results
Model: white Gaussian noise through a band-pass biquad (95 Hz, Q 0.5), scaled to unit RMS, times an
envelope (rest 0.005 V RMS, MVC 0.20 V RMS, trapezoids with 50 ms ramps), plus 60 Hz hum 0.02 V and a
0.3 Hz drift of 0.05 V, on a 1.65 V bias, clipped to 0-3.3 V, written with 4 decimals. Seed 3 by default.

| File | Content after 10 s | Expected | Result |
|---|---|---|---|
| clicks.csv | 10 x 300 ms at 60 % MVC, 1.5 s apart | 10 clicks | 10 |
| weak_clicks.csv | 10 x 300 ms at 45 % MVC | 10 clicks | 10 |
| too_weak.csv | 10 x 300 ms at 20 % MVC | 0 clicks | 0 |
| twitches.csv | 10 x 20 ms bursts at 50 % MVC | 0 clicks | 0 |
| hum_heavy.csv | clicks.csv with hum 0.10 V | 10 clicks | 10 |
| hum_50.csv | hum at 50 Hz, run with `--mains 50` | 10 clicks | 10 |
| artifacts.csv | 5 smooth 2 Hz swings of 0.5 V, 2 rail hits of 40 ms | 0 clicks, >= 2 artifact | 0, 2 |
| holds.csv | 3 x 1.5 s at 60 % MVC | 3 clicks, 3 holds | 3, 3 |
| rapid.csv | 5 x 300 ms, 500 ms gaps | 5 clicks | 5 |
| chatter.csv | one 800 ms contraction with a 100 ms dip to 10 % MVC | 1 click | 1 |
| fatigue.csv | 12 clicks whose level falls from 70 % to 49 % MVC | 12 clicks | 12 |
| lead_off.csv | input fixed at 3.29 V from 15 s | FLT001, exit 1 | FLT001 |
| weak_cal.csv | calibration squeeze at 3x rest level | CAL002, exit 1 | CAL002 |

Seeds 3 to 7 all give 13 OK. Design notes on the set:
- The chatter dip is a V: 50 ms down to 10 % MVC and 50 ms back up, the same ramp as every contraction.
- The 2 Hz swings use a raised cosine (0 to 0.5 V and back), so the high-pass sees no slope step.
- Notch off on hum_heavy.csv: the 0.10 V hum lifts the rest envelope to about 0.063 V. Calibration still
  passes (sigma stays small), but the on threshold moves up and the detector misses clicks (9 of 10 at
  seed 3). So the notch is needed, but the failure is a miss, not an extra click. The test checks for
  "not 10 clicks, or CAL002".

## Firmware and wiring
`firmware/code.py` is for CircuitPython 9 or later (written for a Raspberry Pi Pico class board).
It uses `analogbufio` at 1000 Hz in buffers of 50 samples and the core `usb_hid` keyboard with an
8-byte boot report (no external library).
- EMG input: a ready-made, battery-powered EMG module with an analog output biased at mid-supply.
  Its output goes to A0 and its ground to GND. This project does not design the amplifier or the
  electrode circuit.
- Button: GP15 to GND (internal pull-up). It starts calibration.
- LED: the on-board LED. Slow blink = rest, solid = squeeze, on = PRESSED, fast 2 Hz blink = FLT001.
- USB: through a USB isolator, or to a laptop on battery with the charger unplugged.
- Setup: copy `emgswitch/__init__.py`, `config.py`, `biquad.py`, `chain.py`, `calib.py`, `detect.py`
  to `CIRCUITPY/lib/emgswitch/`, and `firmware/code.py` to `CIRCUITPY/code.py`.
- `ADC_MAX` is 65535. Set it to 4095 if your port returns 12-bit counts.
- `OVERRUN` prints when a 50-sample buffer comes more than 10 % late. Samples between buffers are lost.

## Related standards
IEC 60601-1 (medical electrical equipment, basic safety; edition 3.2, 2005+AMD1:2012+AMD2:2020; edition confirmed 2026-12-03)
covers patient isolation and leakage current. This design claims none of it. Other references:
W3C Audio EQ Cookbook (2021 Note, after R. Bristow-Johnson) for the biquads; Merletti, ISEK 1999,
"Standards for Reporting EMG Data"; SENIAM (Hermens et al., 2000) for a 10-20 Hz high-pass;
USB HID Usage Tables for the spacebar code 0x2C (confirmed 2026-12-03 against public copies of the
usage table and the Adafruit keycode list; not read in the USB-IF document itself).

## Human verification status
Nothing here has run on hardware or on a person. Open items:
- [ ] Confirm the EMG module runs from batteries and the USB isolator (or battery-only laptop) is in place.
- [ ] Record 60 s of real rest and contraction from a volunteer; confirm calibration passes and the
      envelope matches the synthetic shape; adjust nothing without updating the rules.
- [ ] Click test: 100 intended clicks; count misses and false clicks over 10 min of rest and talking.
- [ ] Firmware: no `OVERRUN` in 10 min; key arrives in a text editor within 100 ms of the LED.
- [ ] Placement notes reviewed by an assistive-technology practitioner; skin check after 1 h; no sharp edges.

## Limits
- One channel, one key. No gestures, no machine learning, no wireless.
- The synthetic EMG is a simple model. Real EMG, motion, and electrode drift will differ.
- Pure-Python filtering on a small board may be too slow for 1000 Hz; watch for `OVERRUN`.
- The firmware is compiled (syntax) in CI only. It is not tested on a board.
- PC `run` reads a whole CSV; it is not a live tool.

All data is synthetic. No real EMG recordings or personal data are in this repository.

## License
MIT. See `LICENSE`.
