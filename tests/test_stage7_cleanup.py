import unittest

from src.impedance import tone_samples
from src.stage7_cleanup import arm_coefficients, cleanup_transfer, completed_cycle_estimates, phasor_samples


class CleanupTest(unittest.TestCase):
    def test_branch_images_fold_and_cancel_before_combined_output_scoring(self):
        direct, i_arm, q_arm = arm_coefficients(complex(20, -5), 126, 90, 500, 100)
        folded_image_hz = -194.0
        self.assertNotIn(folded_image_hz, direct)
        self.assertGreater(abs(i_arm[folded_image_hz]), 0.01)
        self.assertAlmostEqual(abs(i_arm[folded_image_hz] + q_arm[folded_image_hz]), 0.0)
        self.assertLess(abs(cleanup_transfer(25, 25, 500, 100)), 1e-12)
        self.assertAlmostEqual(abs(cleanup_transfer(26, 25, 500, 100)), 0.593797303842, places=11)

    def test_centered_uses_two_half_sample_centers(self):
        result = phasor_samples([complex(value) for value in range(6)], 9, 4, centered=True)
        self.assertEqual(result, [None, None, 0.5, 1.5, 2.5, 3.5, 4.5, None, None])

    def test_fractional_period_template_is_frozen_before_current_cycle(self):
        rate, frequency, count = 500, 90, 120
        original = tone_samples(4 - 2j, rate, frequency, count)
        reference = completed_cycle_estimates(original, rate, frequency, 5)
        changed = original[:]
        changed[28] += 500
        perturbed = completed_cycle_estimates(changed, rate, frequency, 5)
        self.assertEqual(reference[27], None)
        self.assertAlmostEqual(abs(reference[28] - complex(4, -2)), 0.0, places=12)
        self.assertEqual(reference[28:34], perturbed[28:34])
        self.assertNotEqual(reference[34], perturbed[34])


if __name__ == "__main__":
    unittest.main()
