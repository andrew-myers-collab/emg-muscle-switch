"""Constants for the EMG switch. Core module: imports only math (none here)."""

FS = 1000            # sample rate, Hz
HP_HZ = 20           # high-pass corner, Hz
NOTCH_Q = 30         # notch quality factor
LP_HZ = 6            # envelope low-pass corner, Hz
ON_FRAC = 0.30       # on threshold, fraction of the calibrated span
OFF_FRAC = 0.15      # off threshold, fraction of the calibrated span
ON_HOLD_MS = 50      # envelope must stay >= on this long to press
OFF_HOLD_MS = 80     # envelope must stay < off this long to release
REFRACT_MS = 250     # no new press this long after a release
HOLD_MS = 1000       # PRESSED this long gives a hold event
MAINS_HZ = 60        # hum frequency for the notch
KEY = 0x2C           # USB HID keyboard usage: spacebar

BIAS = 1.65          # front-end bias, V
VMAX = 3.3           # ADC full scale, V
BUTTER_Q = 0.7071    # Q for the high-pass and low-pass biquads
CAL_REST = (1.0, 5.0)    # rest window for mu and sigma, s
CAL_MVC = (5.0, 8.0)     # squeeze window for MVC, s
CAL_END = 10.0           # detection starts here, s
CAL_SIGMAS = 6           # CAL002: span must be >= this many sigma
CAL_MIN_SPAN = 0.02      # CAL002: span must be >= this, V
BASE_RATE = 0.0005       # baseline tracking rate per sample
ART_V = 1.55             # ART001: |x| above this is near a rail, V
ART_MS = 20              # ART001: minimum time near a rail
ART_SUPPRESS_MS = 300    # ART001: no press this long after the last rail sample
RAIL_V = 0.05            # FLT001: raw volts within this of a rail, V
FLAT_SD = 0.0005         # FLT001: raw SD below this is flat, V
FLAT_BLOCK = 50          # FLT001: samples per SD block (firmware buffer size)
FAULT_MS = 2000          # FLT001: condition must last this long
