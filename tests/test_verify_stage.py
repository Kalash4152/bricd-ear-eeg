import io
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest

from src.verify_stage import compare


class StageReproductionTests(unittest.TestCase):
    def test_icarus_version_is_report_only_for_the_rtl_verification_table(self):
        header = "simulator,valid_output_pairs,rtl_mismatches,status\n"
        devel = "Icarus Verilog version 12.0 (devel),2672,0,PASS\n"
        stable = "Icarus Verilog version 12.0 (stable),2672,0,PASS\n"
        with tempfile.TemporaryDirectory() as directory:
            reference = Path(directory) / "stage8_rtl_verification.csv"
            regenerated = Path(directory) / "rerun.csv"
            reference.write_text(header + devel, encoding="utf-8")
            regenerated.write_text(header + stable, encoding="utf-8")
            report = io.StringIO()
            with redirect_stdout(report):
                self.assertEqual(compare(reference, regenerated), 1)
            self.assertIn("12.0 (devel)", report.getvalue())
            self.assertIn("12.0 (stable)", report.getvalue())

            regenerated.write_text(header + stable.replace(",0,", ",1,"), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "rtl_mismatches"):
                compare(reference, regenerated)

            regenerated.write_text(header + stable, encoding="utf-8")
            unrelated = reference.with_name("stage8_rtl_reference_checks.csv")
            unrelated.write_text(header + devel, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "simulator"):
                compare(unrelated, regenerated)
