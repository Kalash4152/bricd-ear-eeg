"""Check Stage 2–3 source fingerprints and reproduce the synthetic CSV results."""

import argparse
import csv
import gzip
import hashlib
import itertools
import json
import math
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
RUNS = {
    "src.clean_probe": {"clean_25hz.csv"},
    "src.rice_check": {"rice_predictions.csv", "rice_simulation.csv"},
    "src.recording_checks": {
        "front_end_response.csv",
        "phase_sweep.csv",
        "synthetic_30s.csv.gz",
        "synthetic_record_metadata.csv",
        "ten_hz_replay.csv",
    },
    "src.alias_stress": {"alias_stress.csv"},
    "src.noise_check": {"noise_model_check.csv"},
}

# These columns are inputs, row coordinates or metadata, even when numeric.
EXACT_COLUMNS = {
    "adc_full_scale_peak_v", "adc_hz", "adc_lsb_v", "adc_sample_hz",
    "absolute_tolerance_uv", "amplitude_over_s",
    "amplifier_input_noise_density_nv_per_sqrt_hz",
    "amplifier_rms_settling_excluded_s", "coincident_brain_input_phase_deg",
    "cutoff_hz", "distinct_brain_hz", "duration_s", "front_end_cutoff_hz",
    "input_grid_hz", "input_high_hz", "input_low_hz", "input_phase_deg", "input_spacing_hz",
    "input_tone_phase_deg", "oversample_hz", "probe_current_peak_a", "probe_hz",
    "sample_hz", "signed_aliases_at_probe_hz", "synthetic_offset_v",
}
RELATIVE_TOLERANCE = 1e-8
# Absolute floors absorb round-off near zero, with each value in its header unit.
DIMENSIONLESS_TOLERANCES = {"front_end_gain_used_for_relative_error": 1e-10}
ABSOLUTE_TOLERANCES = {
    "_v2_per_hz": 1e-20,
    "_nv_per_sqrt_hz": 1e-5,
    "_uv_per_sqrt_hz": 1e-8,
    "_standard_errors": 1e-7,
    "_v_per_v": 1e-10,
    "_ohm": 1e-3,
    "_v2": 1e-20,
    "_uv": 1e-5,
    "_v": 1e-11,
    "_a": 1e-19,
    "_deg": 1e-8,
    "_pct": 1e-7,
    "_db": 1e-8,
    "_hz": 1e-9,
    "_s": 1e-12,
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key in JSON: {key}")
        result[key] = value
    return result


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def sha256_map(value, label):
    if not isinstance(value, dict) or not value:
        raise ValueError(f"{label} must be a nonempty SHA-256 map")
    for name, sha in value.items():
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
            raise ValueError(f"invalid SHA-256 for {label} entry {name}")
    return value


def source_bytes(root, name):
    relative = PurePosixPath(name)
    if not name or relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"invalid source path: {name}")
    if "\\" in name or ":" in name or relative.as_posix() != name:
        raise ValueError(f"invalid source path: {name}")
    path = root.joinpath(*relative.parts).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"source path leaves the project: {name}")
    return path.read_bytes()


def validate_manifest(root, manifest):
    if not isinstance(manifest, dict):
        raise ValueError("manifest must be a JSON object")
    version = manifest.get("python_version")
    if not isinstance(version, str) or not re.fullmatch(r"3\.\d+\.\d+", version):
        raise ValueError("manifest python_version must be a recorded Python 3 version")

    config_name = manifest.get("config")
    seed = manifest.get("seed")
    if config_name != "configs/baseline.json" or type(seed) is not int:
        raise ValueError("manifest must name configs/baseline.json and its integer seed")
    config = root / config_name
    settings = read_json(config)
    if not isinstance(settings, dict) or settings.get("seed") != seed:
        raise ValueError("manifest seed does not match the baseline settings")

    sources = sha256_map(manifest.get("source_files_sha256"), "manifest source")
    required_sources = {config_name, "src/acquisition.py", "src/adc.py", "src/impedance.py", "src/noise.py"}
    required_sources.update(module.replace(".", "/") + ".py" for module in RUNS)
    if missing := required_sources - sources.keys():
        raise ValueError(f"manifest omits required sources: {', '.join(sorted(missing))}")
    if manifest.get("source_fingerprint_sha256") != digest(
        json.dumps(sources, sort_keys=True).encode("utf-8")
    ):
        raise ValueError("manifest source fingerprint does not match its SHA-256 map")
    for name, sha in sources.items():
        raw = source_bytes(root, name)
        # Git may use either convention for the working-tree line endings.
        lf = raw.replace(b"\r\n", b"\n")
        if sha not in {digest(raw), digest(lf), digest(lf.replace(b"\n", b"\r\n"))}:
            raise ValueError(f"source checksum mismatch: {name}")

    entries = manifest.get("runs")
    if not isinstance(entries, list) or len(entries) != len(RUNS):
        raise ValueError(f"manifest must contain {len(RUNS)} simulation runs")
    runs = {}
    for entry, (module, filenames) in zip(entries, RUNS.items()):
        if not isinstance(entry, dict) or entry.get("command") != f"python -m {module}":
            raise ValueError(f"manifest run order or command mismatch at {module}")
        outputs = sha256_map(entry.get("output_files_sha256"), f"{module} output")
        if outputs.keys() != filenames:
            raise ValueError(f"manifest output file list mismatch for {module}")
        runs[module] = outputs
    return config, runs


def open_table(path):
    opener = gzip.open if path.suffix == ".gz" else open
    return opener(path, "rt", encoding="utf-8", newline="")


def numeric_tolerance(column):
    if column in EXACT_COLUMNS:
        return None
    if column in DIMENSIONLESS_TOLERANCES:
        return DIMENSIONLESS_TOLERANCES[column]
    return next(
        (tolerance for suffix, tolerance in ABSOLUTE_TOLERANCES.items()
         if column.lower().endswith(suffix)),
        None,
    )


def compare_cell(reference, regenerated, column, absolute_tolerance):
    if absolute_tolerance is None or not reference or not regenerated:
        return reference == regenerated
    try:
        expected, actual = float(reference), float(regenerated)
    except ValueError:
        return False
    if not (math.isfinite(expected) and math.isfinite(actual)):
        return False
    if column.endswith("_deg"):
        if max(abs(expected), abs(actual)) > 180 + absolute_tolerance:
            return False
        return abs(math.remainder(actual - expected, 360)) <= absolute_tolerance
    return math.isclose(
        expected, actual, abs_tol=absolute_tolerance, rel_tol=RELATIVE_TOLERANCE
    )


def compare_tables(reference_path, regenerated_path):
    name = reference_path.name
    with open_table(reference_path) as reference, open_table(regenerated_path) as regenerated:
        reference_rows = csv.reader(reference, strict=True)
        regenerated_rows = csv.reader(regenerated, strict=True)
        header = next(reference_rows, None)
        if not header or len(set(header)) != len(header) or "" in header:
            raise ValueError(f"{name}: invalid reference CSV header")
        if header != next(regenerated_rows, None):
            raise ValueError(f"{name}: CSV header mismatch")
        tolerances = [numeric_tolerance(column) for column in header]
        row_count = 0
        for row_count, (expected, actual) in enumerate(
            itertools.zip_longest(reference_rows, regenerated_rows), start=1
        ):
            line = row_count + 1
            if expected is None or actual is None:
                raise ValueError(f"{name}:{line}: row count mismatch")
            if len(expected) != len(header) or len(actual) != len(header):
                raise ValueError(f"{name}:{line}: CSV row has the wrong number of fields")
            for column, tolerance, before, after in zip(header, tolerances, expected, actual):
                if not compare_cell(before, after, column, tolerance):
                    raise ValueError(f"{name}:{line} {column}: saved {before!r}, rerun {after!r}")
        if not row_count:
            raise ValueError(f"{name}: no evidence rows")
        return row_count


def verify(root, check_archive):
    reference_dir = root / "results"
    manifest = read_json(reference_dir / "manifest.json")
    config, runs = validate_manifest(root, manifest)
    print(f"Source fingerprints verified. Archive Python: {manifest['python_version']}.")

    if check_archive:
        for outputs in runs.values():
            for name, sha in outputs.items():
                if digest((reference_dir / name).read_bytes()) != sha:
                    raise ValueError(f"saved archive checksum mismatch: {name}")
        print("Exact checksums verified for the saved archive.")

    with tempfile.TemporaryDirectory(prefix="bricd-verify-") as temporary:
        scratch = Path(temporary)
        for module, outputs in runs.items():
            output_dir = scratch / module.removeprefix("src.")
            command = [
                sys.executable, "-X", "utf8", "-m", module,
                "--config", str(config), "--output-dir", str(output_dir),
            ]
            if module == "src.noise_check":
                command.extend([
                    "--recording", str(scratch / "recording_checks" / "synthetic_30s.csv.gz")
                ])
            result = subprocess.run(command, cwd=root, capture_output=True, encoding="utf-8")
            if result.returncode:
                raise ValueError(f"{module} failed ({result.returncode}):\n{result.stdout}{result.stderr}")
            if {path.name for path in output_dir.iterdir()} != outputs.keys():
                raise ValueError(f"{module} produced a different output file list")
            for name in sorted(outputs):
                rows = compare_tables(reference_dir / name, output_dir / name)
                print(f"PASS {name} ({rows:,} rows)")
    print(f"Numerical reproduction passed on Python {sys.version.split()[0]}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check-archive", action="store_true", help="also check exact hashes of the saved artifacts"
    )
    args = parser.parse_args()
    try:
        verify(ROOT, args.check_archive)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"Verification failed: {error}\n")


if __name__ == "__main__":
    main()
