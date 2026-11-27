import cmath
import math
import unittest

from src.eesm19_frequency import checked_parseval, periodogram, rolling_iq_cleanup
from src.impedance import lock_in_voltage, tone_samples


class DevelopmentFrequencyTest(unittest.TestCase):
    def test_periodogram_keeps_both_sides_and_padding_preserves_mean_square(self):
        frequencies, density = periodogram([2.0, 0.0, -2.0, 0.0], 4)
        self.assertEqual(frequencies, [0.0, 1.0, -2.0, -1.0])
        for observed, expected in zip(density, [0.0, 1.0, 0.0, 1.0], strict=True):
            self.assertAlmostEqual(observed, expected, places=14)
        samples = [4.0, -2.0, 0.0, 3.0, 6.0]
        frequencies, density = periodogram(samples, 500)
        check = checked_parseval(samples, density, frequencies[1], 1e-12)
        self.assertAlmostEqual(check["integrated_psd_uV2"], 13.0, places=12)

    def test_trailing_iq_aligns_to_last_sample_of_each_window(self):
        sample_hz, frequency_hz, window = 500, 90, 100
        phasor = complex(40, -25)
        phase = -1j * math.tau * frequency_hz / sample_hz
        references = [cmath.exp(phase * n) for n in range(window)]
        probe = tone_samples(phasor, sample_hz, frequency_hz, 247)
        estimates, residual = rolling_iq_cleanup(probe, references)
        self.assertEqual(len(estimates), len(probe) - window + 1)
        self.assertLess(max(map(abs, residual)), 1e-10)
        direct = lock_in_voltage(probe[-window:], sample_hz, frequency_hz, len(probe) - window)
        self.assertAlmostEqual(abs(estimates[-1] - direct), 0.0, places=11)


if __name__ == "__main__":
    unittest.main()
