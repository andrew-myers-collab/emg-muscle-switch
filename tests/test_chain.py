import math
import random
import unittest

from emgswitch.chain import Chain

FS = 1000


def run(chain, xs):
    return [chain.step(1.65 + x) for x in xs]


class TestChain(unittest.TestCase):
    def test_rectify_is_sign_symmetric(self):
        rng = random.Random(1)
        xs = [rng.gauss(0, 0.05) for _ in range(3000)]
        up = run(Chain(), xs)
        down = run(Chain(), [-x for x in xs])
        for u, d in zip(up, down):
            self.assertAlmostEqual(u, d, places=12)
        self.assertGreater(min(up[1000:]), 0.0)

    def test_envelope_of_constant_rms_noise(self):
        rng = random.Random(2)
        sigma = 0.1
        env = run(Chain(), [rng.gauss(0, sigma) for _ in range(8000)])
        mean = sum(env[2000:]) / 6000
        want = math.sqrt(2 / math.pi) * sigma
        self.assertLess(abs(mean - want) / want, 0.10)

    def test_settling_under_one_second(self):
        env = run(Chain(), [0.5] * 2000)  # 0.5 V step at t = 0
        self.assertGreater(max(env[:200]), 0.01)
        self.assertLess(max(env[1000:]), 0.001)

    def test_50_hz_hum_needs_mains_50(self):
        hum = [0.1 * math.sin(2 * math.pi * 50 * k / FS) for k in range(4000)]
        self.assertLess(max(run(Chain(mains=50), hum)[2000:]), 0.002)
        self.assertGreater(min(run(Chain(mains=60), hum)[2000:]), 0.03)

    def test_60_hz_hum_removed_and_notch_off_passes_it(self):
        hum = [0.1 * math.sin(2 * math.pi * 60 * k / FS) for k in range(4000)]
        self.assertLess(max(run(Chain(mains=60), hum)[2000:]), 0.002)
        self.assertGreater(min(run(Chain(notch=False), hum)[2000:]), 0.05)


if __name__ == "__main__":
    unittest.main()
