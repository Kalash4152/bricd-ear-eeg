"""Verify the clean 25 Hz reference and emit the expected/recovered evidence."""

import argparse
import csv
import math
from pathlib import Path

from src.impedance import (
    DEFAULT_CONFIG,
    ROOT,
    circuit_impedances,
    fit_voltage,
    load_config,
    lock_in_voltage,
    phase_degrees,
    tone_samples,
    wrapped_phase_error_degrees,
)


def comparison(path_name, expected, lock_in, sine_fit):
    return {
        "path": path_name,
        "expected_real_ohm": expected.real,
        "expected_imag_ohm": expected.imag,
        "expected_magnitude_ohm": abs(expected),
        "expected_phase_deg": phase_degrees(expected),
        "iq_real_ohm": lock_in.real,
        "iq_imag_ohm": lock_in.imag,
        "iq_magnitude_ohm": abs(lock_in),
        "iq_phase_deg": phase_degrees(lock_in),
        "iq_magnitude_error_pct": 100 * (abs(lock_in) / abs(expected) - 1),
        "iq_wrapped_phase_error_deg": wrapped_phase_error_degrees(lock_in, expected),
        "fit_real_ohm": sine_fit.real,
        "fit_imag_ohm": sine_fit.imag,
        "fit_magnitude_ohm": abs(sine_fit),
        "fit_phase_deg": phase_degrees(sine_fit),
        "fit_magnitude_error_pct": 100 * (abs(sine_fit) / abs(expected) - 1),
        "fit_wrapped_phase_error_deg": wrapped_phase_error_degrees(sine_fit, expected),
    }


def run(config):
    frequency = config["probe_hz"]
    rate = config["sample_hz"]
    current = config["probe_current_peak_a"]
    return_impedance = complex(config["return_ohm"])
    ear, path = circuit_impedances(config, frequency)
    # Compute the analytic reference in rectangular form using a different
    # expression from the admittance sum used by the waveform generator.
    contact = config["contact"]
    resistance = contact["parallel_ohm"]
    reactance_ratio = math.tau * frequency * resistance * contact["capacitance_f"]
    ear_reference = contact["series_ohm"] + resistance * complex(1, -reactance_ratio) / (1 + reactance_ratio**2)
    path_reference = ear_reference + return_impedance
    samples = tone_samples(current * path, rate, frequency, config["average_samples"])
    iq = lock_in_voltage(samples, rate, frequency) / current
    fitted = fit_voltage(samples, rate, frequency) / current
    rows = [
        comparison("ear_contact", ear_reference, iq - return_impedance, fitted - return_impedance),
        comparison("full_measurement_path", path_reference, iq, fitted),
    ]
    if not math.isclose(abs(ear - ear_reference), 0, abs_tol=1e-8):
        raise RuntimeError("The waveform and analytic ear models disagree")
    for row in rows:
        for method in ("iq", "fit"):
            if abs(row[f"{method}_magnitude_error_pct"]) >= 0.1 or abs(row[f"{method}_wrapped_phase_error_deg"]) >= 0.1:
                raise RuntimeError(f"{row['path']} exceeds the clean {method} magnitude or phase tolerance")
        if abs(complex(row["iq_real_ohm"] - row["fit_real_ohm"], row["iq_imag_ohm"] - row["fit_imag_ohm"])) > 1e-7:
            raise RuntimeError(f"I/Q and the independent fit disagree for {row['path']}")
        row["pass"] = True
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    config = load_config(args.config)
    rows = run(config)
    for row in rows:
        row.update(probe_hz=config["probe_hz"], sample_hz=config["sample_hz"],
                   average_samples=config["average_samples"], probe_current_peak_a=config["probe_current_peak_a"],
                   seed=config["seed"], noise_enabled=False, evidence="simulation")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    output = args.output_dir / f"clean_{config['probe_hz']:g}hz.csv"
    with output.open("w", newline="", encoding="utf-8") as record:
        writer = csv.DictWriter(record, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print("Path                     Expected kOhm / deg     I/Q kOhm / deg       Sine fit kOhm / deg")
    for row in rows:
        values = "  ".join(
            f"{row[f'{method}_magnitude_ohm'] / 1000:10.6f} / {row[f'{method}_phase_deg']:10.6f}"
            for method in ("expected", "iq", "fit")
        )
        print(f"{row['path']:24s} {values}")
    print(f"PASS: magnitude, wrapped phase, and independent fit. {output}")


if __name__ == "__main__":
    main()
