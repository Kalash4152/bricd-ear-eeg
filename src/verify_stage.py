"""Re-run a project stage into scratch folders and check saved tables numerically."""

import argparse
import csv
import itertools
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

from src.impedance import ROOT
from src.verify_results import ABSOLUTE_TOLERANCES, EXACT_COLUMNS, RELATIVE_TOLERANCE


RUNS = {
    4: (
        ("error_budget", ("stationary_error_budget.csv", "motion_error_budget.csv", "eeg_preservation_check.csv"), ()),
        ("eesm19_frequency", ("eesm19_psd.csv", "eesm19_psd_validation.csv", "eesm19_frequency_scan.csv", "eesm19_frequency_folds.csv"),
         ("eesm19_frequency_scan.svg",)),
        ("stage4_decision", ("stage4_decision.csv",), ()),
    ),
    5: (
        ("stage5_interference", ("stage5_clock.csv", "stage5_harmonics.csv", "stage5_flicker.csv"),
         ("stage5_clock.svg", "stage5_flicker.svg")),
        ("stage5_converter", ("stage5_current_ceilings.csv", "stage5_current_sweep.csv", "stage5_converter.csv"), ()),
    ),
    6: (
        ("stage6_tracking", ("stage6_fixed_bandwidth.csv", "stage6_kalman_tuning.csv", "stage6_kalman_frozen.csv",
                             "stage6_white_scaling.csv", "stage6_colored_psd.csv", "stage6_motion_records.csv",
                             "stage6_motion_summary.csv", "stage6_decision.csv"), ("stage6_tradeoff.svg",)),
    ),
    7: (
        ("stage7_cleanup", ("stage7_tone_transfer.csv", "stage7_tone_images.csv", "stage7_notch_width.csv",
                            "stage7_motion_cleanup.csv", "stage7_cleanup_methods.csv"), ()),
        ("stage7_hum", ("stage7_hum_fit.csv", "stage7_hum_rank.csv"), ()),
    ),
    8: (
        ("stage8_replay", ("stage8_replay.csv", "stage8_replay_summary.csv"), ()),
        ("rtl.verify", ("stage8_rtl_verification.csv", "stage8_rtl_resources.csv", "stage8_rtl_reference_checks.csv"), ()),
    ),
}

EXACT_STAGE_COLUMNS = EXACT_COLUMNS | {"offset_scenario", "dc_offset_v", "current_factor", "source", "condition", "duration_seconds"}
ABS_TOL = {**ABSOLUTE_TOLERANCES, "_uv2_per_hz": 1e-9, "_uv2": 1e-8, "_mv": 1e-8, "_na": 1e-7}
INTEGER = re.compile(r"[+-]?\d+")
REPORT_ONLY_COLUMNS = {"stage8_rtl_verification.csv": ("simulator",)}


def matches(column, saved, fresh):
    try:
        old, new = float(saved), float(fresh)
    except ValueError:
        return saved == fresh
    if not (math.isfinite(old) and math.isfinite(new)):
        return False
    if column in EXACT_STAGE_COLUMNS or (INTEGER.fullmatch(saved) and INTEGER.fullmatch(fresh)):
        return saved == fresh
    floor = next((value for suffix, value in ABS_TOL.items() if column.lower().endswith(suffix)), 1e-10)
    if column.endswith("_deg") and abs(old) <= 180 and abs(new) <= 180:
        return abs(math.remainder(new - old, 360)) <= floor
    return math.isclose(old, new, rel_tol=RELATIVE_TOLERANCE, abs_tol=floor)


def compare(saved, fresh):
    provenance = {column: (set(), set()) for column in REPORT_ONLY_COLUMNS.get(saved.name, ())}
    with saved.open(encoding="utf-8", newline="") as a, fresh.open(encoding="utf-8", newline="") as b:
        old, new = csv.reader(a), csv.reader(b)
        names = next(old)
        if next(new) != names:
            raise ValueError(f"Column headers changed in {saved.name}")
        count = 0
        for count, (expected, actual) in enumerate(itertools.zip_longest(old, new), 1):
            if expected is None or actual is None or len(expected) != len(names) or len(actual) != len(names):
                raise ValueError(f"Row count or width changed in {saved.name}, data row {count}")
            for column, value, observed in zip(names, expected, actual):
                if column in provenance:
                    archived, regenerated = provenance[column]
                    archived.add(value)
                    regenerated.add(observed)
                elif not matches(column, value, observed):
                    raise ValueError(f"{saved.name}, row {count} {column}: {value!r} versus {observed!r}")
        if not count:
            raise ValueError(f"No data in {saved.name}")
    for column, (archived, regenerated) in provenance.items():
        print(f"{saved.name} {column} provenance (report only): "
              f"archived {', '.join(sorted(archived))}; regenerated {', '.join(sorted(regenerated))}", flush=True)
    return count


def verify(stage):
    with tempfile.TemporaryDirectory(prefix=f"bric-stage-{stage}-") as scratch:
        work = Path(scratch)
        for module, tables, figures in RUNS[stage]:
            module_path = module if "." in module else f"src.{module}"
            command = [sys.executable, "-X", "utf8", "-m", module_path, "--output-dir", str(work)]
            if figures:
                command.extend(("--figure-dir", str(work)))
            if module == "stage4_decision":
                command.extend(("--scan", str(work / "eesm19_frequency_scan.csv")))
            subprocess.run(command, cwd=ROOT, check=True)
            for name in tables:
                count = compare(ROOT / "results" / name, work / name)
                print(f"PASS {name} ({count:,} rows)", flush=True)
            for name in figures:
                saved_figure = ET.parse(ROOT / "figures" / name).getroot()
                regenerated = ET.parse(work / name).getroot()
                def structure(svg):
                    return [(node.tag, (node.text or "").strip(), sorted(node.attrib)) for node in svg.iter()]

                if saved_figure.get("viewBox") != regenerated.get("viewBox") or structure(saved_figure) != structure(regenerated):
                    raise ValueError(f"Figure structure changed in {name}")
                print(f"PASS {name} (SVG structure)", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=int, choices=RUNS)
    args = parser.parse_args()
    verify(args.stage)


if __name__ == "__main__":
    main()
