import math
import unittest

from src.acquisition import front_end_response
from src.impedance import circuit_impedances, fit_voltage, load_config, tone_samples
from src.stage8_replay import SETTINGS, contact_trace, evaluate


class RecordedReplayControls(unittest.TestCase):
    def test_steady_probe_recovers_the_independent_circuit_phasor(self):
        baseline, settings = load_config(), load_config(SETTINGS)
        for frequency in (25, 90):
            probe, truth = contact_trace(baseline, settings, frequency, 2500, "stationary")
            expected = circuit_impedances(baseline, frequency)[1] * baseline["probe_current_peak_a"]
            analog_gain = front_end_response(frequency, baseline["oversample_hz"], baseline["front_end_cutoff_hz"])
            fitted = fit_voltage(probe[-100:], 500, frequency, 2400) / analog_gain
            self.assertLess(abs(fitted - expected), 1e-14)
            self.assertLess(abs(truth[-1] - expected), 1e-15)

    def test_raw_and_boxcar_separate_residual_probe_from_eeg_loss(self):
        baseline, settings = load_config(), load_config(SETTINGS)
        count, rate = 2500, baseline["sample_hz"]
        probe, truth = contact_trace(baseline, settings, 25, count, "stationary")
        background = [sum(values) for values in zip(*(tone_samples(2e-5, rate, f, count) for f in (10, 25, 40)))]
        both = (background, probe, truth, baseline, settings, 25)
        raw = evaluate(*both, "raw", 100, None, False)
        boxcar = evaluate(*both, "boxcar", 100, None, False)
        self.assertGreater(raw["probe_only_rms_uv"], 250)
        self.assertLess(boxcar["probe_only_rms_uv"], 1e-6)
        self.assertAlmostEqual(boxcar["background_only_subtraction_rms_uv"], 20 / math.sqrt(2), places=6)


if __name__ == "__main__":
    unittest.main()
