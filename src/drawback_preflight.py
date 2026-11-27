"""Check calibration tolerance and ideal ADC headroom around the 25 Hz baseline."""

import argparse
import cmath
import csv
import hashlib
import io
import math
from pathlib import Path

from src.acquisition import adc_samples, front_end_response
from src.adc import IdealADC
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


DEFAULT_PREFLIGHT = ROOT / "configs" / "drawback_preflight.json"


def pole_response(frequency_hz, grid_hz, cutoff_hz):
    """Predict the complex Butterworth transfer from the prototype poles."""
    prewarped = math.tan(math.pi * frequency_hz / grid_hz) / math.tan(math.pi * cutoff_hz / grid_hz)
    poles = (cmath.rect(1, math.pi * (2 * index + 5) / 8) for index in range(4))
    return 1 / math.prod(1j * prewarped - pole for pole in poles)


def impedance_metrics(estimate, reference):
    return {
        "magnitude_ohm": abs(estimate),
        "phase_deg": phase_degrees(estimate) if estimate else None,
        "magnitude_error_pct": 100 * (abs(estimate) / abs(reference) - 1),
        "phase_error_deg": wrapped_phase_error_degrees(estimate, reference) if estimate else None,
        "complex_error_pct": 100 * abs(estimate - reference) / abs(reference),
    }


def cutoff_rows(baseline, settings):
    frequency = baseline["probe_hz"]
    rate = baseline["sample_hz"]
    grid = baseline["oversample_hz"]
    nominal = baseline["front_end_cutoff_hz"]
    count = baseline["average_samples"]
    current = baseline["probe_current_peak_a"]
    fixed_return = baseline["return_ohm"]
    tolerance = settings["cutoff_tolerance_fraction"]
    if not 0 <= tolerance < 1:
        raise ValueError("Butterworth cutoff tolerance must be in [0, 1)")
    mag_limit = settings["calibration_magnitude_tolerance_pct"]
    phase_limit = settings["calibration_phase_tolerance_deg"]
    reference_ear, reference_path = circuit_impedances(baseline, frequency)
    nominal_response = front_end_response(frequency, grid, nominal)
    reference_response = pole_response(frequency, grid, nominal)
    start = rate + 7
    high_count = (start + count) * (grid // rate)
    oversampled_tone = tone_samples(current * reference_path, grid, frequency, high_count)

    for sign in (-1, 0, 1):
        cutoff = nominal * (1 + sign * tolerance)
        actual_response = front_end_response(frequency, grid, cutoff)
        analytic_ratio = pole_response(frequency, grid, cutoff) / reference_response
        sampled = adc_samples(oversampled_tone, grid, rate, cutoff)[start:start + count]
        locked = lock_in_voltage(sampled, rate, frequency, start) / current
        fitted = fit_voltage(sampled, rate, frequency, start) / current
        nominal_path = locked / nominal_response
        expected_path = reference_path * analytic_ratio
        correct_path = locked / actual_response

        for name, reference, expected, measured, fitted_estimate, corrected in (
            ("full_measurement_path", reference_path, expected_path, nominal_path,
             fitted / nominal_response, correct_path),
            ("ear_contact", reference_ear, expected_path - fixed_return, nominal_path - fixed_return,
             fitted / nominal_response - fixed_return, correct_path - fixed_return),
        ):
            predicted = impedance_metrics(expected, reference)
            observed = impedance_metrics(measured, reference)
            corrected_metrics = impedance_metrics(corrected, reference)
            if max(abs(expected - measured), abs(fitted_estimate - measured), abs(corrected - reference)) > 1e-5:
                raise RuntimeError(f"Cutoff transfer check disagrees at {cutoff:g} Hz for {name}")
            yield {
                "evidence": "simulation_with_analytical_prediction",
                "path": name,
                "probe_hz": frequency,
                "probe_current_peak_a": current,
                "grid_hz": grid,
                "adc_sample_hz": rate,
                "window_samples": count,
                "window_start_sample": start,
                "nominal_cutoff_hz": nominal,
                "actual_cutoff_hz": cutoff,
                "cutoff_deviation_pct": 100 * sign * tolerance,
                "actual_gain_v_per_v": abs(actual_response),
                "actual_gain_phase_deg": phase_degrees(actual_response),
                "expected_true_magnitude_ohm": abs(reference),
                "expected_true_phase_deg": phase_degrees(reference),
                "raw_path_magnitude_ohm": abs(locked),
                "raw_path_phase_deg": phase_degrees(locked),
                **{f"analytic_nominal_cal_{key}": value for key, value in predicted.items()},
                **{f"observed_nominal_cal_{key}": value for key, value in observed.items()},
                "true_cutoff_cal_magnitude_error_pct": corrected_metrics["magnitude_error_pct"],
                "true_cutoff_cal_phase_error_deg": corrected_metrics["phase_error_deg"],
                "prediction_discrepancy_ohm": abs(expected - measured),
                "fit_discrepancy_ohm": abs(fitted_estimate - measured),
                "nominal_cal_meets_target": (
                    abs(observed["magnitude_error_pct"]) < mag_limit and abs(observed["phase_error_deg"]) < phase_limit
                ),
                "magnitude_target_pct": mag_limit,
                "phase_target_deg": phase_limit,
            }


def converter_rows(baseline, settings):
    rate = baseline["sample_hz"]
    frequency = baseline["probe_hz"]
    current = baseline["probe_current_peak_a"]
    _, path = circuit_impedances(baseline, frequency)
    response = front_end_response(frequency, baseline["oversample_hz"], baseline["front_end_cutoff_hz"])
    count = baseline["average_samples"]
    probe = current * path * response
    probe_samples = tone_samples(probe, rate, frequency, count)
    full_scale = settings["adc_full_scale_peak_v"]

    for bits in settings["adc_bits"]:
        adc = IdealADC(full_scale, bits)
        for offset in settings["adc_offset_v"]:
            input_v = [offset + value for value in probe_samples]
            converted = [adc.convert(value) for value in input_v]
            codes, reconstructed, flags = zip(*converted)
            below, above = flags.count(-1), flags.count(1)
            clip_only = [max(-full_scale, min(full_scale, value)) for value in input_v]

            # Independently count physical rail violations using offset-centered thresholds.
            if below != sum(value < -full_scale - offset for value in probe_samples):
                raise RuntimeError("ADC lower rail count differs from the input threshold")
            if above != sum(value > full_scale - offset for value in probe_samples):
                raise RuntimeError("ADC upper rail count differs from the input threshold")
            q_errors = [x - y for x, y in zip(reconstructed, clip_only)]
            if max(map(abs, q_errors)) > adc.step_v / 2 + math.ulp(full_scale):
                raise RuntimeError("Mid-rise quantization exceeds its half-step error bound")

            # Removing a constant before coherent demodulation makes a stuck output exactly zero.
            no_dc = [value - reconstructed[0] for value in reconstructed]
            locked = lock_in_voltage(no_dc, rate, frequency) / (current * response)
            fitted = fit_voltage(no_dc, rate, frequency) / (current * response)
            if abs(locked - fitted) > 1e-5:
                raise RuntimeError("ADC lock-in and independent sine fit disagree")
            clip_path = lock_in_voltage([value - clip_only[0] for value in clip_only], rate, frequency)
            clip_path /= current * response
            yield {
                "evidence": "simulation_with_ideal_converter",
                "adc_bits": bits,
                "adc_full_scale_peak_v": full_scale,
                "lsb_uv": adc.step_v * 1e6,
                "input_dc_offset_v": offset,
                "probe_hz": frequency,
                "adc_sample_hz": rate,
                "window_samples": count,
                "probe_at_adc_peak_uv": abs(probe) * 1e6,
                "input_min_v": min(input_v),
                "input_max_v": max(input_v),
                "samples_below_lower_rail": below,
                "samples_above_upper_rail": above,
                "clipped_fraction": (below + above) / count,
                "distinct_output_codes": len(set(codes)),
                "quantization_only_rms_uv": math.sqrt(math.fsum(value**2 for value in q_errors) / count) * 1e6,
                "adc_total_error_rms_uv": math.sqrt(
                    math.fsum((x - y)**2 for x, y in zip(reconstructed, input_v)) / count
                ) * 1e6,
                "nominal_sine_sqnr_prediction_db": 20 * math.log10(abs(probe) / (adc.step_v / math.sqrt(6))),
                "clipping_only_path_complex_error_pct": 100 * abs(clip_path - path) / abs(path),
                **{f"path_{key}": value for key, value in impedance_metrics(locked, path).items()},
                "fit_discrepancy_ohm": abs(locked - fitted),
            }


def read_release_window(input_dir, row):
    path = input_dir / f"{row['segment_id']}.csv"
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != row["local_csv_sha256"]:
        raise ValueError(f"Recorded segment does not match its intake checksum: {path.name}")
    first = int(row["first_native_sample"])
    end = int(row["end_native_sample_exclusive"])
    samples = []
    for expected_index, sample in enumerate(csv.DictReader(io.StringIO(payload.decode("utf-8"))), first):
        value = float(sample["eeg_uV"])
        if int(sample["native_sample_index"]) != expected_index or not math.isfinite(value):
            raise ValueError(f"Invalid sample index or value in {path.name}")
        samples.append(value * 1e-6)
    if not samples or len(samples) != end - first:
        raise ValueError(f"Incorrect sample count in {path.name}")
    return samples


def headroom_rows(baseline, settings, release_config, intake_manifest, input_dir):
    release = load_config(release_config)
    development = release["development"]
    with intake_manifest.open(encoding="utf-8", newline="") as stream:
        rows = {row["participant"]: row for row in csv.DictReader(stream) if row["split"] == "development"}
    if set(development) != set(rows):
        raise ValueError("The intake manifest's development records do not match the configured split")
    full_scale = settings["adc_full_scale_peak_v"]
    frequency = baseline["probe_hz"]
    _, path = circuit_impedances(baseline, frequency)
    response = front_end_response(frequency, baseline["oversample_hz"], baseline["front_end_cutoff_hz"])
    input_volts_per_amp = abs(path * response)
    probe_peak = baseline["probe_current_peak_a"] * input_volts_per_amp
    for participant in development:
        row = rows[participant]
        if row["units"] != "uV":
            raise ValueError(f"Unexpected released units for {participant}")
        values = read_release_window(input_dir, row)
        low, high = min(values), max(values)
        mean = math.fsum(values) / len(values)
        below, above = full_scale + low, full_scale - high
        headroom = min(below, above)
        yield {
            "evidence": "recorded_summary_with_analytical_adc_scenario",
            "dataset": release["dataset"],
            "release": release["release"],
            "segment_id": row["segment_id"],
            "participant": participant,
            "channel_reference": row["channel_reference"],
            "native_sample_hz": float(row["sample_hz"]),
            "sample_count": len(values),
            "recorded_mean_mv": mean * 1e3,
            "recorded_min_mv": low * 1e3,
            "recorded_max_mv": high * 1e3,
            "adc_full_scale_peak_v": full_scale,
            "headroom_from_mean_only_mv": (full_scale - abs(mean)) * 1e3,
            "sample_lower_clearance_mv": below * 1e3,
            "sample_upper_clearance_mv": above * 1e3,
            "nominal_probe_peak_mv": probe_peak * 1e3,
            "worst_phase_clearance_with_probe_mv": (headroom - probe_peak) * 1e3,
            "range_only_peak_current_ceiling_na": max(0, headroom) / input_volts_per_amp * 1e9,
            "assumption": "released channel as unity-gain ADC input; no additional voltage reserve",
        }


def write_rows(path, rows, settings_id, baseline_settings_id):
    rows = [dict(row, settings_id=settings_id, baseline_settings_id=baseline_settings_id) for row in rows]
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--settings", type=Path, default=DEFAULT_PREFLIGHT)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--input-dir", type=Path, default=ROOT / "data" / "eesm19")
    parser.add_argument("--release-config", type=Path, default=ROOT / "configs" / "eesm19.json")
    parser.add_argument("--intake-manifest", type=Path, default=ROOT / "results" / "eesm19_segments.csv")
    parser.add_argument("--skip-recorded", action="store_true", help="Generate only synthetic checks")
    args = parser.parse_args()
    baseline, settings = load_config(args.baseline), load_config(args.settings)
    output_dir = args.output_dir
    ids = args.settings.stem, args.baseline.stem
    output_dir.mkdir(parents=True, exist_ok=True)

    cutoff = write_rows(output_dir / "front_end_tolerance.csv", cutoff_rows(baseline, settings), *ids)
    converter = write_rows(output_dir / "adc_preflight.csv", converter_rows(baseline, settings), *ids)
    print(f"Verified {len(cutoff)} front-end calibration cases and {len(converter)} ideal ADC cases.")
    if not args.skip_recorded:
        try:
            recorded = headroom_rows(baseline, settings, args.release_config, args.intake_manifest, args.input_dir)
            headroom = write_rows(output_dir / "adc_headroom.csv", recorded, *ids)
        except FileNotFoundError as error:
            raise SystemExit(f"Synthetic checks written. Recorded headroom needs {error.filename}.") from error
        for row in headroom:
            print(f"{row['participant']}: {row['worst_phase_clearance_with_probe_mv']:.6f} mV remaining.")


if __name__ == "__main__":
    main()
