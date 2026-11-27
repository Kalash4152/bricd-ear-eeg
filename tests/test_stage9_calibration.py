import csv
import tempfile
import unittest
from pathlib import Path

from src.impedance import ROOT, load_config
from src.stage9_calibration import SETTINGS, read_screen, switched_check


class CalibrationTests(unittest.TestCase):
    def test_screen_rejects_missing_and_duplicate_candidates(self):
        baseline = load_config()
        settings = load_config(ROOT / "configs" / "eesm19_frequency.json")
        with (ROOT / "results" / "stage4_decision.csv").open(newline="", encoding="utf-8") as stream:
            reader = csv.DictReader(stream)
            rows = list(reader)
            fields = reader.fieldnames
        without_75 = [row for row in rows if row["probe_hz"] != "75"]
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "screen.csv"
            for broken_rows in (without_75, without_75 + [without_75[0]]):
                with path.open("w", newline="", encoding="utf-8") as stream:
                    writer = csv.DictWriter(stream, fieldnames=fields)
                    writer.writeheader()
                    writer.writerows(broken_rows)
                with self.assertRaisesRegex(ValueError, "one row for each coherent candidate"):
                    read_screen(path, baseline, settings)

    def test_shared_chain_cancels_complex_error_at_shifted_cutoff(self):
        analog, adc = switched_check(75, 95, load_config(), load_config(SETTINGS))
        self.assertGreater(analog["nominal_calibration_error_pct"], 14)
        self.assertLess(analog["ratio_calibration_error_pct"], 0.001)
        self.assertLess(adc["ratio_calibration_error_pct"], 0.2)
        self.assertLess(abs(adc["ratio_phase_error_deg"]), 0.1)
        self.assertAlmostEqual(adc["lost_eeg_pct"], 18)
        self.assertAlmostEqual(adc["no_fresh_impedance_pct"], 27.9)
