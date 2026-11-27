import cmath
import math
import unittest

from src.impedance import fit_voltage, tone_samples
from src.stage6_tracking import effective_kalman_enbw, smoother_response
from src.trackers import METHODS, matched_cutoff_hz, track


class TrackerTest(unittest.TestCase):
    def setUp(self):
        self.reference = 320e-6 - 110e-6j

    def test_coherent_boxcar_matches_independent_repeated_fits(self):
        for frequency in (25, 90):
            tone = tone_samples(self.reference, 500, frequency, 860)
            samples = [0.106 + value for value in tone]
            tracked = track(samples, 500, frequency, "boxcar")
            self.assertTrue(all(value is None for value in tracked[:99]))
            for end in (99, 372, 589, 858):
                start = end - 99
                direct = fit_voltage(samples[start:end+1], 500, frequency, start)
                self.assertLess(abs(tracked[end]-direct), 1e-12)
                self.assertLess(abs(tracked[end]-self.reference), 1e-12)

    def test_fixed_iir_image_terms_follow_transfer_function(self):
        for probe in (25, 90):
            signal = tone_samples(self.reference, 500, probe, 3000)
            for method in ("one_pole", "butterworth"):
                tracked = track(signal, 500, probe, method)
                image = smoother_response(method, -2*probe, 500, 100) * self.reference.conjugate()
                for n in range(2990, 3000):
                    expected = self.reference + image*cmath.exp(-2j*math.tau*probe*n/500)
                    self.assertLess(abs(tracked[n]-expected), 1e-12)

    def test_kalman_recovers_stationary_tone_and_is_causal_after_startup(self):
        signal = tone_samples(self.reference, 500, 90, 2400)
        samples = [0.106 + value for value in signal]
        original = track(samples, 500, 90, "kalman", kalman_ratio=.0001)
        modified = track(samples[:800] + [0.2]*1600, 500, 90, "kalman", kalman_ratio=.0001)
        self.assertEqual(original[:800], modified[:800])
        self.assertTrue(all(value is None for value in original[:399]))
        self.assertLess(abs(original[-1]-self.reference), 1e-12)

    def test_bandwidth_bounds(self):
        self.assertAlmostEqual(matched_cutoff_hz(500,100), 2.25108, places=4)
        self.assertGreater(effective_kalman_enbw(500,90,100,.0001), 0)
        self.assertLess(effective_kalman_enbw(500,90,100,.0001),
                        effective_kalman_enbw(500,90,100,.0008))

    def test_incoherence_and_missing_kalman_ratio_fail(self):
        for method in METHODS:
            with self.assertRaises(ValueError):
                track([1.0]*200, 500, 25.1, method, kalman_ratio=.0001)
        with self.assertRaises(ValueError):
            track([1.0]*200, 500, 25, "kalman")


if __name__ == "__main__":
    unittest.main()
