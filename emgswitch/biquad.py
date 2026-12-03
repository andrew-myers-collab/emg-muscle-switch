"""RBJ Audio EQ Cookbook biquads, direct form I. Core module: imports only math."""
import math


def design(kind, f0, q, fs):
    """Return (b, a) for one biquad, normalized so that a[0] == 1."""
    w0 = 2 * math.pi * f0 / fs
    c = math.cos(w0)
    alpha = math.sin(w0) / (2 * q)
    if kind == "lowpass":
        b = [(1 - c) / 2, 1 - c, (1 - c) / 2]
    elif kind == "highpass":
        b = [(1 + c) / 2, -(1 + c), (1 + c) / 2]
    elif kind == "notch":
        b = [1.0, -2 * c, 1.0]
    elif kind == "bandpass":  # constant 0 dB peak gain
        b = [alpha, 0.0, -alpha]
    else:
        raise ValueError("unknown biquad kind: " + kind)
    a = [1 + alpha, -2 * c, 1 - alpha]
    a0 = a[0]
    return [v / a0 for v in b], [v / a0 for v in a]


def gain_db(b, a, f, fs):
    """Return |H(e^jw)| in dB at frequency f (no complex type, for CircuitPython)."""
    w = 2 * math.pi * f / fs
    def mag(c):
        re = c[0] + c[1] * math.cos(w) + c[2] * math.cos(2 * w)
        im = c[1] * math.sin(w) + c[2] * math.sin(2 * w)
        return math.sqrt(re * re + im * im)
    m = mag(b) / mag(a)
    return 20 * math.log(max(m, 1e-12)) / math.log(10)


class Biquad:
    """One second-order section, direct form I."""

    def __init__(self, b, a):
        self.b = list(b)
        self.a = list(a)
        self.x1 = self.x2 = self.y1 = self.y2 = 0.0

    def step(self, x):
        b, a = self.b, self.a
        y = b[0] * x + b[1] * self.x1 + b[2] * self.x2 - a[1] * self.y1 - a[2] * self.y2
        self.x2, self.x1 = self.x1, x
        self.y2, self.y1 = self.y1, y
        return y
