"""Filter chain: high-pass, notch, rectify, envelope low-pass. Core module: imports only math."""
from emgswitch import config as C
from emgswitch.biquad import Biquad, design, gain_db


def biquad_specs(fs=C.FS, mains=C.MAINS_HZ):
    """Return the three biquads with the rule 9 checks: (name, kind, f0, q, [(f, limit, 'max'|'min')])."""
    return [
        ("high-pass", "highpass", C.HP_HZ, C.BUTTER_Q, [(5, -20.0, "max"), (100, -0.5, "min")]),
        ("notch", "notch", mains, C.NOTCH_Q,
         [(mains, -30.0, "max"), (mains - 10, -1.0, "min"), (mains + 10, -1.0, "min")]),
        ("low-pass", "lowpass", C.LP_HZ, C.BUTTER_Q, [(50, -35.0, "max"), (1, -0.5, "min")]),
    ]


def filter_checks(fs=C.FS, mains=C.MAINS_HZ):
    """Return [(name, b, a, [(f, gain, limit, rule, ok)])] for each biquad."""
    rows = []
    for name, kind, f0, q, checks in biquad_specs(fs, mains):
        b, a = design(kind, f0, q, fs)
        res = []
        for f, limit, rule in checks:
            g = gain_db(b, a, f, fs)
            ok = g <= limit if rule == "max" else g >= limit
            res.append((f, g, limit, rule, ok))
        rows.append((name, b, a, res))
    return rows


class Chain:
    """Per-sample chain: x = volts - bias; y = notch(hp(x)); env = lp(|y|)."""

    def __init__(self, fs=C.FS, mains=C.MAINS_HZ, notch=True):
        self.hp = Biquad(*design("highpass", C.HP_HZ, C.BUTTER_Q, fs))
        self.notch = Biquad(*design("notch", mains, C.NOTCH_Q, fs)) if notch else None
        self.lp = Biquad(*design("lowpass", C.LP_HZ, C.BUTTER_Q, fs))

    def step(self, volts):
        y = self.hp.step(volts - C.BIAS)
        if self.notch is not None:
            y = self.notch.step(y)
        return self.lp.step(abs(y))
