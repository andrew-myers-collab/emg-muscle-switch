"""CircuitPython 9+ firmware for the EMG switch. Not verified on hardware.

Copy emgswitch/__init__.py, config.py, biquad.py, chain.py, calib.py and detect.py to
CIRCUITPY/lib/emgswitch/, then copy this file to CIRCUITPY/code.py.
Wiring (battery EMG module only): module output -> A0, module ground -> GND,
button between GP15 and GND, on-board LED. Use a USB isolator or a laptop on battery.
"""
import array
import time

import analogbufio
import board
import digitalio
import usb_hid

from emgswitch import config as C
from emgswitch.calib import CalibrationError, calibrate
from emgswitch.chain import Chain
from emgswitch.detect import FAULT, PRESSED, Detector, key_actions

MODE = "tap"          # "tap" or "hold"
ADC_PIN = board.A0
BUTTON_PIN = board.GP15
N = 50                # samples per ADC buffer
ADC_MAX = 65535       # full-scale ADC count; set 4095 if your port returns 12-bit values
DECIM = 10            # keep every 10th envelope sample for calibration (saves RAM)
LATE_NS = N * 1100000  # a buffer is late after 110 % of its 50 ms

led = digitalio.DigitalInOut(board.LED)
led.switch_to_output(False)
button = digitalio.DigitalInOut(BUTTON_PIN)
button.switch_to_input(pull=digitalio.Pull.UP)
adc = analogbufio.BufferedIn(ADC_PIN, sample_rate=C.FS)
buf = array.array("H", [0] * N)

keyboard = None
for dev in usb_hid.devices:
    if dev.usage_page == 0x01 and dev.usage == 0x06:
        keyboard = dev
report = bytearray(8)  # boot keyboard report: modifiers, reserved, 6 key codes


def send(action):
    report[2] = C.KEY if action == "down" else 0
    if keyboard is not None:
        keyboard.send_report(report)


def samples():
    """Yield ADC volts one sample at a time; print OVERRUN when a buffer is late."""
    last = time.monotonic_ns()
    while True:
        adc.readinto(buf)
        now = time.monotonic_ns()
        if now - last > LATE_NS:
            print("OVERRUN")
        last = now
        for count in buf:
            yield count * C.VMAX / ADC_MAX


chain = Chain(C.FS, C.MAINS_HZ)
det = None
cal_i = -1   # sample index inside the 10 s calibration, -1 = not calibrating
rest, mvc = [], []
i = 0
for volts in samples():
    env = chain.step(volts)
    t = i / C.FS
    i += 1
    if cal_i < 0 and i % N == 0 and not button.value:
        cal_i, rest, mvc, det = 0, [], [], None
        send("up")
        print("CAL001 rest 5 s (slow blink), squeeze 3 s (solid), rest 2 s")
    if cal_i >= 0:
        k = cal_i
        cal_i += 1
        led.value = (k // 500) % 2 == 0 if k < 5000 else k < 8000
        if k % DECIM == 0:
            if C.CAL_REST[0] * C.FS <= k < C.CAL_REST[1] * C.FS:
                rest.append(env)
            elif C.CAL_MVC[0] * C.FS <= k < C.CAL_MVC[1] * C.FS:
                mvc.append(env)
        if cal_i == int(C.CAL_END * C.FS):
            cal_i = -1
            try:
                det = Detector(calibrate(rest, mvc), C.FS)
                print("CAL001 on=%.3f V off=%.3f V" % (det.on, det.off))
            except CalibrationError as e:
                print(e)
        continue
    if det is None:
        continue
    for _, kind in det.step(t, volts, env):
        print(kind)
        for action in key_actions(kind, MODE):
            send(action)
    if det.state == FAULT:
        led.value = (i // 250) % 2 == 0  # fast blink, 2 Hz; no keys after a fault
    else:
        led.value = det.state == PRESSED
