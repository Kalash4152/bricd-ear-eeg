import cmath
import math
import unittest

from src.impedance import fit_voltage, lock_in_voltage, tone_samples, wrapped_phase_error_degrees


class ImpedanceTest(unittest.TestCase):
    def test_coherent_lock_in_recovers_negative_imaginary_coordinate(self):
        at_adc = complex(3.5e-4, -1.8e-4)
        start = 13
        signal = tone_samples(at_adc, 500, 25, 100, start)
        observed = lock_in_voltage(signal, 500, 25, start)
        self.assertAlmostEqual(observed.real, at_adc.real, places=14)
        self.assertAlmostEqual(observed.imag, at_adc.imag, places=14)

    def test_fit_handles_noncoherent_window_and_offset(self):
        at_adc = cmath.rect(4e-4, math.radians(103))
        start = 19
        signal = [value + 0.15 for value in tone_samples(at_adc, 500, 23, 117, start)]
        observed = fit_voltage(signal, 500, 23, start)
        self.assertAlmostEqual(observed.real, at_adc.real, places=14)
        self.assertAlmostEqual(observed.imag, at_adc.imag, places=14)
        with self.assertRaises(ValueError):
            lock_in_voltage(signal, 500, 23, start)

    def test_wrapped_error_crosses_phase_boundary(self):
        observed = cmath.rect(1, math.radians(-179.9))
        expected = cmath.rect(2, math.radians(179.9))
        self.assertAlmostEqual(wrapped_phase_error_degrees(observed, expected), 0.2, places=10)

    def test_lock_in_rejects_a_window_with_no_whole_cycles(self):
        with self.assertRaises(ValueError):
            lock_in_voltage([1.0] * 100, 500, 1e-12)


if __name__ == "__main__":
    unittest.main()
