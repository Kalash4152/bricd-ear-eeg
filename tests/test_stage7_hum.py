import math
import unittest

from src.stage7_hum import design, least_squares


class HumFitTest(unittest.TestCase):
    def test_coherent_design_recovers_probe_and_known_distinct_hum(self):
        sample_hz = 500
        times = [index / sample_hz for index in range(100)]
        phases = [math.tau * 50 * time for time in times]
        columns = design(times, 25, phases)
        known = [1e5, 300, -200, 1000, 40, 30, -6, 12, 1]
        samples = [math.fsum(coef * sample for coef, sample in zip(known, row, strict=True))
                   for row in zip(*columns, strict=True)]
        result, condition, smallest = least_squares(columns, samples)
        for a, b in zip(result, known, strict=True):
            self.assertAlmostEqual(a, b, places=8)
        self.assertAlmostEqual(condition, 1.0, places=10)
        self.assertAlmostEqual(smallest, 1.0, places=10)
        with self.assertRaisesRegex(ValueError, "Rank loss"):
            least_squares(design(times, 100, phases), samples)


if __name__ == "__main__":
    unittest.main()
