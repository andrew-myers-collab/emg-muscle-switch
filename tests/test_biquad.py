import unittest

from emgswitch.biquad import Biquad, design, gain_db
from emgswitch.chain import filter_checks

# Hand values at f0 = fs/4: w0 = pi/2, cos = 0, sin = 1, alpha = 1 / (2 Q).
R2 = 2 ** 0.5


class TestBiquad(unittest.TestCase):
    def close(self, got, want):
        for g, w in zip(got, want):
            self.assertAlmostEqual(g, w, places=9)

    def test_lowpass_coefficients(self):
        b, a = design("lowpass", 250, 1 / R2, 1000)  # alpha = 0.7071, a0 = 1.7071
        a0 = 1 + 1 / R2
        self.close(b, [0.5 / a0, 1 / a0, 0.5 / a0])
        self.close(a, [1, 0, (1 - 1 / R2) / a0])

    def test_highpass_coefficients(self):
        b, a = design("highpass", 250, 1 / R2, 1000)
        a0 = 1 + 1 / R2
        self.close(b, [0.5 / a0, -1 / a0, 0.5 / a0])
        self.close(a, [1, 0, (1 - 1 / R2) / a0])

    def test_notch_coefficients(self):
        b, a = design("notch", 250, 1.0, 1000)  # alpha = 0.5, a0 = 1.5
        self.close(b, [1 / 1.5, 0, 1 / 1.5])
        self.close(a, [1, 0, 0.5 / 1.5])

    def test_lowpass_dc_gain_is_one(self):
        b, a = design("lowpass", 6, 0.7071, 1000)
        self.assertAlmostEqual(sum(b) / sum(a), 1.0, places=9)
        f = Biquad(b, a)
        y = [f.step(1.0) for _ in range(3000)][-1]
        self.assertAlmostEqual(y, 1.0, places=6)

    def test_highpass_dc_gain_is_zero(self):
        b, a = design("highpass", 20, 0.7071, 1000)
        self.assertAlmostEqual(sum(b), 0.0, places=12)
        f = Biquad(b, a)
        y = [f.step(1.0) for _ in range(3000)][-1]
        self.assertAlmostEqual(y, 0.0, places=6)

    def check_rows(self, name, mains=60):
        rows = {r[0]: r for r in filter_checks(1000, mains)}
        for f, g, limit, rule, ok in rows[name][3]:
            self.assertTrue(ok, "%s at %s Hz: %.2f dB %s %.1f" % (name, f, g, rule, limit))
        return rows[name]

    def test_rule9_highpass(self):
        self.check_rows("high-pass")

    def test_rule9_notch_60_and_50(self):
        self.assertEqual(len(self.check_rows("notch", 60)[3]), 3)
        self.check_rows("notch", 50)

    def test_rule9_lowpass(self):
        self.check_rows("low-pass")

    def test_gain_db_matches_simulated_sine(self):
        b, a = design("lowpass", 6, 0.7071, 1000)
        import math
        f = Biquad(b, a)
        y = [f.step(math.sin(2 * math.pi * 10 * k / 1000)) for k in range(4000)]
        peak = max(abs(v) for v in y[2000:])
        self.assertAlmostEqual(20 * math.log10(peak), gain_db(b, a, 10, 1000), delta=0.05)


if __name__ == "__main__":
    unittest.main()
