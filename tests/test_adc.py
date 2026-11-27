import math
import unittest

from src.adc import IdealADC


class IdealADCTest(unittest.TestCase):
    def test_binary_exact_rails_and_transitions(self):
        adc = IdealADC(1.0, 3)
        self.assertEqual(adc.step_v, 0.25)
        for voltage, expected in (
            (math.nextafter(-1.0, -math.inf), (-4, -0.875, -1)),
            (-1.0, (-4, -0.875, 0)),
            (math.nextafter(-0.75, -math.inf), (-4, -0.875, 0)),
            (-0.75, (-3, -0.625, 0)),
            (-0.125, (-1, -0.125, 0)),
            (0.0, (0, 0.125, 0)),
            (0.75, (3, 0.875, 0)),
            (1.0, (3, 0.875, 0)),
            (math.nextafter(1.0, math.inf), (3, 0.875, 1)),
        ):
            with self.subTest(voltage=voltage):
                self.assertEqual(adc.convert(voltage), expected)

    def test_all_bin_centers_return_their_own_code(self):
        adc = IdealADC(0.2, 8)
        for code in range(-128, 128):
            voltage = 0.2 * (2 * code + 1) / 256
            code_out, voltage_out, overrange = adc.convert(voltage)
            self.assertEqual((code_out, overrange), (code, 0))
            self.assertAlmostEqual(voltage_out, voltage)

    def test_reject_invalid_input(self):
        with self.assertRaises(ValueError):
            IdealADC(0, 8)
        with self.assertRaises(ValueError):
            IdealADC(0.2, 0)
        with self.assertRaises(ValueError):
            IdealADC(0.2, 8).convert(math.nan)


if __name__ == "__main__":
    unittest.main()
