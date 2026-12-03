import unittest

from emgswitch.detect import FAULT, IDLE, PRESSED, Detector, key_actions

CAL = {"mu": 0.01, "sigma": 0.001, "mvc": 0.11}  # span 0.10: on 0.04, off 0.025
HI, LO, MID = 0.08, 0.0, 0.03


def feed(det, envs, volts=None, start=0):
    """Feed env values; raw volts wiggle around the bias so that FLT001 stays quiet."""
    ev = []
    for k, e in enumerate(envs):
        n = start + k
        v = volts[k] if volts else 1.65 + (0.01 if n % 2 else -0.01)
        ev += det.step(n / 1000.0, v, e)
    return ev


def kinds(ev):
    return [k for _, k in ev]


class TestDetector(unittest.TestCase):
    def test_on_hold_49_ms_does_not_press(self):
        self.assertEqual(kinds(feed(Detector(CAL), [LO] * 10 + [HI] * 49 + [LO] * 200)), [])

    def test_on_hold_50_ms_presses_at_run_start(self):
        ev = feed(Detector(CAL), [LO] * 10 + [HI] * 50 + [LO] * 200)
        self.assertEqual(ev[0], (0.010, "press"))

    def test_off_hold(self):
        det = Detector(CAL)
        feed(det, [HI] * 60 + [LO] * 79)
        self.assertEqual(det.state, PRESSED)
        self.assertEqual(kinds(feed(det, [LO], start=139)), ["release"])
        self.assertEqual(det.state, IDLE)

    def test_refractory_blocks_a_press(self):
        det = Detector(CAL)
        ev = feed(det, [HI] * 60 + [LO] * 80)          # release at sample 139
        ev += feed(det, [LO] * 50 + [HI] * 150, start=140)  # all before 389
        self.assertEqual(kinds(ev), ["press", "release"])
        ev = feed(det, [LO] * 10 + [HI] * 100, start=340)
        self.assertEqual(kinds(ev), ["press"])
        self.assertEqual(ev[0][0], 0.389)  # run counts only after the refractory

    def test_hysteresis_holds_through_dip_above_off(self):
        ev = feed(Detector(CAL), [HI] * 100 + [MID] * 300 + [HI] * 100 + [LO] * 100)
        self.assertEqual(kinds(ev), ["press", "release"])

    def test_hold_event_at_1000_ms(self):
        ev = feed(Detector(CAL), [LO] * 5 + [HI] * 1100)
        self.assertEqual(ev, [(0.005, "press"), (1.005, "hold")])

    def test_tap_and_hold_key_sequences(self):
        seq = ["press", "release"]
        self.assertEqual([a for k in seq for a in key_actions(k, "tap")], ["down", "up"])
        self.assertEqual([key_actions(k, "hold") for k in seq], [["down"], ["up"]])
        self.assertEqual(key_actions("fault", "hold"), ["up"])

    def test_baseline_tracking_only_in_idle(self):
        det = Detector(CAL)
        feed(det, [0.02] * 1000)                      # IDLE, below off
        self.assertGreater(det.mu, 0.013)  # 0.02 - 0.01 * exp(-0.5)
        self.assertAlmostEqual(det.on - det.mu, 0.03)  # span stays fixed
        feed(det, [HI] * 60, start=1000)
        mu = det.mu
        feed(det, [0.02] * 79, start=1060)            # PRESSED, below off
        self.assertEqual(det.state, PRESSED)
        self.assertEqual(det.mu, mu)

    def test_art001_suppression_window(self):
        det = Detector(CAL)
        rail = [3.22] * 25 + [1.65] * 600               # |x| = 1.57 V for 25 ms
        ev = feed(det, [HI] * 625, volts=rail)
        self.assertEqual(ev[0], (0.019, "artifact"))
        press = [t for t, k in ev if k == "press"]
        self.assertEqual(press, [0.324])                # last rail sample 24 + 300
        det = Detector(CAL)
        self.assertNotIn("artifact", kinds(feed(det, [LO] * 50, volts=[3.22] * 19 + [1.65] * 31)))

    def test_flt001_rail(self):
        det = Detector(CAL)
        self.assertNotIn("fault", kinds(feed(det, [LO] * 1999, volts=[3.29] * 1999)))
        self.assertEqual(kinds(feed(det, [LO], volts=[3.29], start=1999)), ["fault"])
        self.assertEqual(det.state, FAULT)

    def test_flt001_flat(self):
        det = Detector(CAL)
        ev = feed(det, [LO] * 2100 + [HI] * 100, volts=[1.70] * 2200)
        self.assertEqual(ev, [(1.999, "fault")])


if __name__ == "__main__":
    unittest.main()
