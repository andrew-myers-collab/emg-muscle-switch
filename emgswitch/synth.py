"""Synthetic surface EMG generator (section 7). Not a core module: it uses random and os."""
import math
import os
import random

from emgswitch import config as C
from emgswitch.biquad import Biquad, design

REST_RMS = 0.005
MVC_RMS = 0.20
HUM_V = 0.02
DRIFT_V = 0.05
DRIFT_HZ = 0.3
RAMP_S = 0.05


def trap(t0, dur, level, ramp=RAMP_S):
    """Return one trapezoid contraction (t0, dur, level, ramp)."""
    return (t0, dur, level, min(ramp, dur / 4.0))


def chatter():
    """One 800 ms contraction at 60 % with a 100 ms dip to 10 % (two 50 ms ramps)."""
    return [trap(11.0, 0.40, 0.6), (11.35, 0.10, 0.1, 0.0), trap(11.40, 0.40, 0.6)]


def _clicks(level=0.6, n=10, gap=1.5, dur=0.3):
    return [trap(11.0 + k * gap, dur, level) for k in range(n)]


# name -> settings; every file starts with the 10 s calibration block.
FILES = {
    "clicks.csv": {"bursts": _clicks()},
    "weak_clicks.csv": {"bursts": _clicks(0.45)},
    "too_weak.csv": {"bursts": _clicks(0.20)},
    "twitches.csv": {"bursts": _clicks(0.5, dur=0.02)},
    "hum_heavy.csv": {"bursts": _clicks(), "hum": 0.10},
    "hum_50.csv": {"bursts": _clicks(), "hum_hz": 50},
    "artifacts.csv": {"bursts": [], "swings": [11.0, 12.5, 14.0, 15.5, 17.0], "rails": [19.0, 21.0]},
    "holds.csv": {"bursts": [trap(11.0 + 3.0 * k, 1.5, 0.6) for k in range(3)]},
    "rapid.csv": {"bursts": _clicks(n=5, gap=0.8)},
    "chatter.csv": {"bursts": chatter()},
    "fatigue.csv": {"bursts": [trap(11.0 + 1.5 * k, 0.3, 0.70 - 0.21 * k / 11) for k in range(12)]},
    "lead_off.csv": {"bursts": _clicks(n=2), "lead_off": 15.0, "end": 20.0},
    "weak_cal.csv": {"bursts": _clicks(n=3), "cal_level": 3 * REST_RMS / MVC_RMS},
}


def levels(n, fs, bursts):
    """Return the contraction level (fraction of MVC) per sample; the larger value wins."""
    lv = [0.0] * n
    for t0, dur, level, ramp in bursts:
        for i in range(max(0, int(t0 * fs)), min(n, int(math.ceil((t0 + dur) * fs)))):
            u = i / fs - t0
            g = 1.0 if ramp <= 0 else min(1.0, u / ramp, (dur - u) / ramp)
            lv[i] = max(lv[i], level * max(g, 0.0))
    return lv


def synth(spec, seed, fs=C.FS):
    """Return a list of ADC volts for one file spec."""
    bursts = [trap(5.0, 3.0, spec.get("cal_level", 1.0))] + spec["bursts"]
    end = spec.get("end") or max(t0 + d for t0, d, _, _ in bursts) + 2.0
    end = max(end, 1.0 + max(spec.get("swings", [0]) + spec.get("rails", [0])) + 2.0)
    n = int(round(end * fs))
    rng = random.Random(seed)
    bp = Biquad(*design("bandpass", 95, 0.5, fs))
    noise = [bp.step(rng.gauss(0.0, 1.0)) for _ in range(n)]
    rms = math.sqrt(sum(v * v for v in noise) / n)
    lv = levels(n, fs, bursts)
    hum, hum_hz = spec.get("hum", HUM_V), spec.get("hum_hz", C.MAINS_HZ)
    out = []
    for i in range(n):
        t = i / fs
        amp = max(REST_RMS, lv[i] * MVC_RMS)
        v = C.BIAS + amp * noise[i] / rms
        v += hum * math.sin(2 * math.pi * hum_hz * t) + DRIFT_V * math.sin(2 * math.pi * DRIFT_HZ * t)
        for s in spec.get("swings", []):  # one smooth 2 Hz swing, 0.5 V peak
            if s <= t < s + 0.5:
                v += 0.25 * (1 - math.cos(2 * math.pi * 2.0 * (t - s)))
        for r in spec.get("rails", []):  # 40 ms at the top rail
            if r <= t < r + 0.040:
                v = C.VMAX
        if spec.get("lead_off") is not None and t >= spec["lead_off"]:
            v = 3.29
        out.append(min(C.VMAX, max(0.0, v)))
    return out


def write_csv(path, volts, fs=C.FS):
    with open(path, "w", newline="\n") as f:
        f.write("t_s,volts\n")
        for i, v in enumerate(volts):
            f.write("%.3f,%.4f\n" % (i / fs, v))


def generate(out_dir, seed=3):
    """Write the 13 files of section 7 into out_dir and return their paths."""
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    for k, (name, spec) in enumerate(FILES.items()):
        path = os.path.join(out_dir, name)
        write_csv(path, synth(spec, seed * 1000 + k))
        paths.append(path)
    return paths
