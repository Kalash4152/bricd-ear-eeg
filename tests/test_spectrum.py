import cmath
import math
import unittest

from src.spectrum import fft


class FFTTest(unittest.TestCase):
    def test_matches_direct_complex_dft(self):
        samples = [1 + 2j, -3j, 4.2, -0.7j, 0, 2, 4j, 1]
        n = len(samples)
        expected = [
            sum(value * cmath.exp(-1j * math.tau * j * k / n) for j, value in enumerate(samples))
            for k in range(n)
        ]
        actual = fft(samples)
        for received, reference in zip(actual, expected):
            self.assertAlmostEqual(abs(received - reference), 0, places=12)
        for received, reference in zip(fft(actual, inverse=True), samples):
            self.assertAlmostEqual(abs(received - reference), 0, places=12)

    def test_rejects_invalid_length(self):
        for values in ([], [1, 2, 3]):
            with self.assertRaises(ValueError):
                fft(values)


if __name__ == "__main__":
    unittest.main()
