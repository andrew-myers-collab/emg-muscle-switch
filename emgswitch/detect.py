"""Hysteresis detector with ART001 and FLT001 checks. Core module: imports only math."""
import math

from emgswitch import config as C
from emgswitch.calib import thresholds

IDLE, PRESSED, FAULT = 0, 1, 2


def key_actions(kind, mode):
    """Return the key reports ('down'/'up') for one event in mode 'tap' or 'hold'."""
    if kind == "press":
        return ["down", "up"] if mode == "tap" else ["down"]
    if kind == "release":
        return ["up"] if mode == "hold" else []
    if kind == "fault":
        return ["up"]  # release the key so that nothing stays held
    return []


class Detector:
    """Feed one sample at a time with step(); it returns a list of (t_s, kind) events."""

    def __init__(self, cal, fs=C.FS):
        n = lambda ms: int(round(ms * fs / 1000.0))
        self.on_n, self.off_n, self.ref_n = n(C.ON_HOLD_MS), n(C.OFF_HOLD_MS), n(C.REFRACT_MS)
        self.hold_n, self.art_n, self.sup_n = n(C.HOLD_MS), n(C.ART_MS), n(C.ART_SUPPRESS_MS)
        self.fault_n = n(C.FAULT_MS)
        self.mu = cal["mu"]
        self.span = cal["mvc"] - cal["mu"]  # fixed from calibration (rule 6)
        self.on, self.off = thresholds(self.mu, self.span)
        self.state = IDLE
        self.i = 0                 # sample counter
        self.run = 0               # samples in a row with env >= on
        self.run_t = 0.0
        self.run_i = 0
        self.below = 0             # samples in a row with env < off while PRESSED
        self.press_i = 0
        self.held = False
        self.ready_i = 0           # first sample after the refractory time
        self.sup_i = 0             # first sample after the artifact window
        self.rail_hits = 0         # ART001 samples in a row near a rail
        self.lead = 0              # FLT001 samples in a row near a rail
        self.blk = [0, 0.0, 0.0]   # FLT001 block count, sum, sum of squares
        self.flat = 0              # FLT001 flat samples in a row (whole blocks)

    def _lead_off(self, volts):
        if volts < C.RAIL_V or volts > C.VMAX - C.RAIL_V:
            self.lead += 1
        else:
            self.lead = 0
        b = self.blk
        b[0] += 1
        b[1] += volts
        b[2] += volts * volts
        if b[0] == C.FLAT_BLOCK:
            m = b[1] / b[0]
            sd = math.sqrt(max(b[2] / b[0] - m * m, 0.0))
            self.flat = self.flat + b[0] if sd < C.FLAT_SD else 0
            self.blk = [0, 0.0, 0.0]
        return self.lead >= self.fault_n or self.flat >= self.fault_n

    def step(self, t, volts, env):
        ev = []
        if self.state == FAULT:
            return ev
        i = self.i
        self.i += 1
        if self._lead_off(volts):
            self.state = FAULT
            return [(t, "fault")]
        if abs(volts - C.BIAS) > C.ART_V:
            self.rail_hits += 1
            if self.rail_hits == self.art_n:
                ev.append((t, "artifact"))
            if self.rail_hits >= self.art_n:
                self.sup_i = i + self.sup_n
        else:
            self.rail_hits = 0
        if self.state == IDLE:
            if env >= self.on and i >= self.ready_i and i >= self.sup_i:
                # a run counts only after the refractory and artifact windows
                if self.run == 0:
                    self.run_t, self.run_i = t, i
                self.run += 1
                if self.run >= self.on_n:
                    self.state, self.press_i = PRESSED, self.run_i
                    self.held, self.below = False, 0
                    ev.append((self.run_t, "press"))
            else:
                self.run = 0
                if env < self.off:  # rule 6: track the baseline only at rest
                    self.mu += C.BASE_RATE * (env - self.mu)
                    self.on, self.off = thresholds(self.mu, self.span)
        else:
            if not self.held and i - self.press_i >= self.hold_n:
                self.held = True
                ev.append((t, "hold"))
            if env < self.off:
                self.below += 1
                if self.below >= self.off_n:
                    self.state, self.run, self.ready_i = IDLE, 0, i + self.ref_n
                    ev.append((t, "release"))
            else:
                self.below = 0
        return ev
