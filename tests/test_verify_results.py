import gzip
from pathlib import Path
import tempfile
import unittest

from src.verify_results import compare_tables


class NumericReproductionTests(unittest.TestCase):
    def test_gzip_csv_accepts_numerical_jitter_and_phase_wrap(self):
        with tempfile.TemporaryDirectory() as directory:
            reference = Path(directory) / "reference.csv.gz"
            regenerated = Path(directory) / "rerun.csv.gz"
            with gzip.open(reference, "wt", encoding="utf-8", newline="") as stream:
                stream.write("sample,voltage_v,phase_deg,complex_error_ohm,pass\r\n"
                             "7,0.0003997,-180,0,True\r\n")
            with gzip.open(regenerated, "wt", encoding="utf-8", newline="") as stream:
                stream.write("sample,voltage_v,phase_deg,complex_error_ohm,pass\n"
                             "7,0.000399700000001,179.999999999,8e-7,True\n")
            self.assertEqual(compare_tables(reference, regenerated), 1)

    def test_csv_rejects_changed_results_labels_and_coordinates(self):
        with tempfile.TemporaryDirectory() as directory:
            reference = Path(directory) / "reference.csv"
            regenerated = Path(directory) / "rerun.csv"
            header = "sample,voltage_v,input_phase_deg,pass\n"
            reference.write_text(header + "7,0.0003997,180,True\n", encoding="utf-8")
            cases = {
                "voltage_v": ["7,0.0004007,180,True", "7,nan,180,True", "7,,180,True"],
                "sample": ["8,0.0003997,180,True"],
                "input_phase_deg": ["7,0.0003997,-180,True"],
                "pass": ["7,0.0003997,180,False"],
                "row count": [""],
            }
            for field, rows in cases.items():
                for row in rows:
                    with self.subTest(field=field, row=row):
                        regenerated.write_text(header + (row + "\n" if row else ""), encoding="utf-8")
                        with self.assertRaisesRegex(ValueError, field):
                            compare_tables(reference, regenerated)
