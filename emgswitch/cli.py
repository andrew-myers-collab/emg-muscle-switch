"""Command line: run, generate, filters, demo."""
import argparse
import json
import os
import sys

from emgswitch import config as C
from emgswitch.calib import CalibrationError, calibrate
from emgswitch.chain import Chain, filter_checks
from emgswitch.detect import Detector
from emgswitch.expected import EXPECTED
from emgswitch.synth import generate


class CsvError(Exception):
    pass


def read_csv(path, fs=C.FS):
    """Return (times, volts); raise CsvError for a bad header, value, or time step."""
    try:
        with open(path) as f:
            lines = f.read().split()
    except OSError as e:
        raise CsvError("%s: cannot read: %s" % (path, e))
    if not lines or lines[0].strip() != "t_s,volts":
        raise CsvError("%s: header must be t_s,volts" % path)
    ts, vs = [], []
    for k, line in enumerate(lines[1:], 2):
        try:
            t, v = line.split(",")
            ts.append(float(t))
            vs.append(float(v))
        except ValueError:
            raise CsvError("%s: line %d: expected t_s,volts" % (path, k))
        if len(ts) > 1 and abs(ts[-1] - ts[-2] - 1.0 / fs) > 1e-6:
            raise CsvError("%s: line %d: time step must be %.3f s" % (path, k, 1.0 / fs))
    if len(ts) < C.CAL_END * fs:
        raise CsvError("%s: needs at least %.0f s of data" % (path, C.CAL_END))
    return ts, vs


def analyze(path, mains=C.MAINS_HZ, notch=True, fs=C.FS):
    """Calibrate on 0-10 s, then detect. Return a result dict with an 'exit' code."""
    ts, vs = read_csv(path, fs)
    chain = Chain(fs, mains, notch)
    rest, mvc, events, det = [], [], [], None
    res = {"file": os.path.basename(path), "calibration": None, "events": events,
           "clicks": 0, "holds": 0, "exit": 0}
    start = int(C.CAL_END * fs)
    for i, (t, v) in enumerate(zip(ts, vs)):
        env = chain.step(v)
        if i < start:
            if C.CAL_REST[0] * fs <= i < C.CAL_REST[1] * fs:
                rest.append(env)
            elif C.CAL_MVC[0] * fs <= i < C.CAL_MVC[1] * fs:
                mvc.append(env)
            continue
        if det is None:
            try:
                res["calibration"] = calibrate(rest, mvc)
            except CalibrationError as e:
                res.update(exit=1, code="CAL002", error=str(e))
                return res
            det = Detector(res["calibration"], fs)
        for et, kind in det.step(t, v, env):
            events.append({"t_s": round(et, 3), "kind": kind})
            if kind == "fault":
                res.update(exit=1, code="FLT001", error="FLT001 lead-off: check electrodes and leads")
    res["clicks"] = sum(1 for e in events if e["kind"] == "press")
    res["holds"] = sum(1 for e in events if e["kind"] == "hold")
    return res


def format_text(res):
    if res["calibration"] is None:
        return "%s: %s\n" % (res["file"], res["error"])
    c = res["calibration"]
    out = "%s: %d click(s), %d hold(s); on=%.3f V off=%.3f V\n" % (
        res["file"], res["clicks"], res["holds"], c["on"], c["off"])
    for e in res["events"]:
        out += "  %.3f s  %s\n" % (e["t_s"], e["kind"])
    if res.get("error"):
        out += "  %s\n" % res["error"]
    return out


def cmd_run(a):
    results, code = [], 0
    for path in a.csv:
        try:
            res = analyze(path, a.mains)
        except CsvError as e:
            print("error: %s" % e, file=sys.stderr)
            code = 2
            continue
        results.append(res)
        code = max(code, res["exit"])
    if a.format == "json":
        keep = ("file", "calibration", "events", "clicks", "holds", "code", "error")
        text = json.dumps({"files": [{k: r[k] for k in keep if k in r} for r in results]}, indent=1) + "\n"
    else:
        text = "".join(format_text(r) for r in results)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text)
    else:
        sys.stdout.write(text)
    return code


def cmd_filters(a):
    ok_all = True
    for name, b, a_, checks in filter_checks(a.fs, a.mains):
        print("%s: b = [%.10f, %.10f, %.10f]  a = [1, %.10f, %.10f]" % (name, b[0], b[1], b[2], a_[1], a_[2]))
        for f, g, limit, rule, ok in checks:
            ok_all = ok_all and ok
            print("  %6.1f Hz  %8.2f dB  %s %.1f dB  %s" % (
                f, g, "<=" if rule == "max" else ">=", limit, "PASS" if ok else "FAIL"))
    return 0 if ok_all else 1


def check(res, exp):
    """Return True when one result matches its expected entry."""
    if res["exit"] != exp["exit"] or res.get("code") != exp.get("code"):
        return False
    if exp["exit"] == 0 and res["clicks"] != exp["clicks"]:
        return False
    if "holds" in exp and res["holds"] != exp["holds"]:
        return False
    arts = sum(1 for e in res["events"] if e["kind"] == "artifact")
    return arts >= exp.get("min_artifacts", 0)


def cmd_demo(a):
    out = "demo-out"
    generate(out)
    bad = 0
    for name, exp in EXPECTED.items():
        res = analyze(os.path.join(out, name), exp.get("mains", C.MAINS_HZ))
        ok = check(res, exp)
        bad += not ok
        got = res.get("code") or "%d click(s)" % res["clicks"]
        want = exp.get("code") or str(exp["clicks"])
        print("%-16s %-12s expected %-6s %s" % (name, got, want, "OK" if ok else "MISMATCH"))
    n = len(EXPECTED)
    print("%d file(s): %d OK, %d mismatch" % (n, n - bad, bad))
    return 1 if bad else 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m emgswitch", description="EMG signal to key press switch")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="calibrate on 0-10 s, then detect")
    r.add_argument("csv", nargs="+")
    r.add_argument("--mains", type=int, choices=[50, 60], default=C.MAINS_HZ)
    r.add_argument("--mode", choices=["tap", "hold"], default="tap")
    r.add_argument("--format", choices=["text", "json"], default="text")
    r.add_argument("-o", dest="out")
    g = sub.add_parser("generate", help="write the synthetic set")
    g.add_argument("dir")
    g.add_argument("--seed", type=int, default=3)
    fl = sub.add_parser("filters", help="print biquad coefficients and gain checks")
    fl.add_argument("--fs", type=int, default=C.FS)
    fl.add_argument("--mains", type=int, choices=[50, 60], default=C.MAINS_HZ)
    sub.add_parser("demo", help="generate, run, and compare with expected results")
    a = p.parse_args(argv)
    if a.cmd == "generate":
        for path in generate(a.dir, a.seed):
            print(path)
        return 0
    return {"run": cmd_run, "filters": cmd_filters, "demo": cmd_demo}[a.cmd](a)
