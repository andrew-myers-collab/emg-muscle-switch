"""CAL001 calibration and CAL002 refusal. Core module: imports only math."""
import math

from emgswitch import config as C

WEAK = "CAL002 signal too weak: check electrodes"


class CalibrationError(Exception):
    pass


def mean_sd(values):
    """Return the mean and the population standard deviation."""
    n = len(values)
    mu = sum(values) / n
    return mu, math.sqrt(sum((v - mu) ** 2 for v in values) / n)


def percentile(values, p):
    """Return the nearest-rank percentile p (0-100) of the values."""
    s = sorted(values)
    return s[int(round(p / 100.0 * (len(s) - 1)))]


def thresholds(mu, span):
    """Return (on, off) for a baseline mu and a span MVC - mu."""
    return mu + C.ON_FRAC * span, mu + C.OFF_FRAC * span


def calibrate(rest_env, mvc_env):
    """Return {mu, sigma, mvc, on, off}; raise CalibrationError for a weak signal."""
    mu, sigma = mean_sd(rest_env)
    mvc = percentile(mvc_env, 95)
    span = mvc - mu
    if span < C.CAL_SIGMAS * sigma or span < C.CAL_MIN_SPAN:
        raise CalibrationError(WEAK)
    on, off = thresholds(mu, span)
    return {"mu": mu, "sigma": sigma, "mvc": mvc, "on": on, "off": off}
