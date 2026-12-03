import unittest

from emgswitch.calib import WEAK, CalibrationError, calibrate, mean_sd, percentile, thresholds


class TestCalibration(unittest.TestCase):
    def test_mean_and_sd(self):
        mu, sd = mean_sd([2, 4, 4, 4, 5, 5, 7, 9])
        self.assertAlmostEqual(mu, 5.0)
        self.assertAlmostEqual(sd, 2.0)

    def test_mvc_is_95th_percentile(self):
        self.assertEqual(percentile(list(range(100, 0, -1)), 95), 95)
        cal = calibrate([0.01] * 10, [i / 100 for i in range(1, 101)])
        self.assertAlmostEqual(cal["mvc"], 0.95)

    def test_cal002_sigma_rule(self):
        rest = [0.0, 0.02] * 50          # mu 0.01, sigma 0.01: 6 sigma = 0.06
        with self.assertRaises(CalibrationError) as cm:
            calibrate(rest, [0.06] * 100)  # span 0.05 >= 0.02 but < 6 sigma
        self.assertEqual(str(cm.exception), WEAK)
        calibrate(rest, [0.08] * 100)      # span 0.07 passes

    def test_cal002_minimum_span(self):
        rest = [0.010, 0.0101] * 50        # tiny sigma
        with self.assertRaises(CalibrationError):
            calibrate(rest, [0.029] * 100)  # span 0.019 < 0.02
        calibrate(rest, [0.031] * 100)

    def test_thresholds(self):
        cal = calibrate([0.01] * 100, [0.11] * 100)
        self.assertAlmostEqual(cal["on"], 0.01 + 0.30 * 0.10)
        self.assertAlmostEqual(cal["off"], 0.01 + 0.15 * 0.10)
        self.assertEqual(thresholds(0.0, 1.0), (0.30, 0.15))


if __name__ == "__main__":
    unittest.main()
