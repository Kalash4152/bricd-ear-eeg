"""Independently verify the Stage 4 screen and quantify calibration sensitivity."""

import argparse
import csv
import math
from pathlib import Path

from src.drawback_preflight import pole_response
from src.impedance import DEFAULT_CONFIG, ROOT, circuit_impedances, load_config, wrapped_phase_error_degrees
from src.noise import amplifier_density_v_per_sqrt_hz, input_noise_powers, line_noise_rms_and_worst
from src.recording_checks import write_table


def compare_candidates(scan, baseline, frequency_settings, participants, tolerance):
    stage_rows = {}
    for row in scan:
        frequency = int(row["probe_hz"])
        subject = row["participant"]
        if subject not in (*participants, "development_equal_power"):
            raise ValueError(f"Unexpected participant row: {subject}")
        group = stage_rows.setdefault(frequency, {})
        if subject in group:
            raise ValueError(f"Duplicate frequency evidence at {frequency} Hz for {subject}")
        group[subject] = row
    expected_grid = set(range(frequency_settings["minimum_probe_hz"], frequency_settings["maximum_probe_hz"] + 1,
                              frequency_settings["step_hz"]))
    if stage_rows.keys() != expected_grid:
        raise ValueError(f"Scan frequency grid mismatch: missing {sorted(expected_grid - stage_rows.keys())}; "
                         f"unexpected {sorted(stage_rows.keys() - expected_grid)}")

    grid = baseline["oversample_hz"]
    nominal = baseline["front_end_cutoff_hz"]
    window = baseline["average_samples"]
    sample_hz = baseline["sample_hz"]
    return_z = baseline["return_ohm"]
    density = amplifier_density_v_per_sqrt_hz(baseline)
    threshold = frequency_settings["maximum_absolute_protected_band_change_db"]
    candidates = []
    for frequency, group in sorted(stage_rows.items()):
        if set(group) != set(participants) | {"development_equal_power"}:
            raise ValueError(f"Incomplete candidate evidence at {frequency} Hz")
        expected_coherent = frequency * window % sample_hz == 0
        if any((row["coherent"] == "True") != expected_coherent for row in group.values()):
            raise ValueError(f"Coherence label disagrees with the actual reference at {frequency} Hz")
        if not expected_coherent:
            continue
        data = [group[subject] for subject in participants]
        pooled = group["development_equal_power"]
        predicted = math.sqrt(math.fsum(float(row["predicted_relative_rms_pct"])**2 for row in data) / len(data))
        empirical = math.sqrt(math.fsum(float(row["empirical_relative_rms_pct"])**2 for row in data) / len(data))
        worst = max(abs(float(row[f"{band}_change_db"])) for row in data for band in ("alpha", "beta"))
        mains = frequency in frequency_settings["excluded_mains_hz"]
        eligible = not mains and worst <= threshold
        for column, expected in (
            ("predicted_relative_rms_pct", predicted), ("empirical_relative_rms_pct", empirical),
            ("worst_absolute_protected_band_change_db", worst),
        ):
            if not math.isclose(float(pooled[column]), expected, rel_tol=1e-11, abs_tol=1e-11):
                raise ValueError(f"Pooled {column} fails independent reconstruction at {frequency} Hz")
        if eligible != (pooled["eligible_under_screen"] == "True"):
            raise ValueError(f"Screen disagrees with per-subject evidence at {frequency} Hz")

        ear, path = circuit_impedances(baseline, frequency)
        response = pole_response(frequency, grid, nominal)
        adc_probe = abs(path * response) * baseline["probe_current_peak_a"]
        _, amplifier_power = input_noise_powers(lambda _: density**2, baseline, frequency, (0, grid / 2))
        amplifier_percent = 100 * math.sqrt(amplifier_power) / adc_probe
        hum_rms, _ = line_noise_rms_and_worst(1e-4, baseline["synthetic"]["hum_hz"], baseline, frequency)
        row = {"evidence": "development_screen_with_analytical_calibration_sensitivity", "probe_hz": frequency,
               "eligible": eligible, "mains_exclusion": mains, "predicted_relative_rms_pct": predicted,
               "empirical_relative_rms_pct": empirical, "max_protected_band_change_db": worst,
               "cleanup_waveform_rms_uv": float(pooled["cleanup_waveform_error_rms_uV"]),
               "adc_probe_peak_uv": adc_probe * 1e6,
               "assumed_extra_independent_amplifier_rms_pct": amplifier_percent,
               "recorded_plus_extra_amplifier_hypothetical_rms_pct": math.hypot(predicted, amplifier_percent),
               "hum_0p1mv_hypothetical_rms_pct": 100 * hum_rms / adc_probe,
               "hum_1mv_hypothetical_rms_pct": 1000 * hum_rms / adc_probe,
               "hum_10mv_hypothetical_rms_pct": 10000 * hum_rms / adc_probe,
               "relative_cutoff_tolerance_pct": 100 * tolerance}
        for direction, label in ((-1, "low_cutoff"), (1, "high_cutoff")):
            gain = pole_response(frequency, grid, nominal * (1 + direction * tolerance)) / response
            path_estimate = path * gain
            ear_estimate = path_estimate - return_z
            row[f"{label}_path_phase_error_deg"] = wrapped_phase_error_degrees(path_estimate, path)
            row[f"{label}_path_magnitude_error_pct"] = 100 * (abs(path_estimate) / abs(path) - 1)
            row[f"{label}_path_complex_error_pct"] = 100 * abs(path_estimate - path) / abs(path)
            row[f"{label}_ear_phase_error_deg"] = wrapped_phase_error_degrees(ear_estimate, ear)
        candidates.append(row)
    eligible = [row for row in candidates if row["eligible"]]
    for field, rank_field in (("predicted_relative_rms_pct", "rank_among_eligible"),
                              ("recorded_plus_extra_amplifier_hypothetical_rms_pct", "hypothetical_extra_amplifier_rank")):
        ordered = sorted(eligible, key=lambda row: row[field])
        ranks = {row["probe_hz"]: rank for rank, row in enumerate(ordered, 1)}
        for row in candidates:
            row[rank_field] = ranks.get(row["probe_hz"])
    return candidates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scan", type=Path, default=ROOT / "results" / "eesm19_frequency_scan.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    baseline = load_config(DEFAULT_CONFIG)
    settings = load_config(ROOT / "configs" / "eesm19_frequency.json")
    development = load_config(ROOT / "configs" / "eesm19.json")["development"]
    tolerance = load_config(ROOT / "configs" / "drawback_preflight.json")["cutoff_tolerance_fraction"]
    with args.scan.open(encoding="utf-8", newline="") as stream:
        candidates = compare_candidates(csv.DictReader(stream), baseline, settings, development, tolerance)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_table(args.output_dir / "stage4_decision.csv", candidates)
    selected = next((row for row in candidates if row["rank_among_eligible"] == 1), None)
    if selected is None:
        print("No candidate meets the predeclared comparison screen.")
    else:
        print(f"Eligible calibrated comparison minimum: {selected['probe_hz']} Hz, "
              f"{selected['predicted_relative_rms_pct']:.4f}% predicted RMS.")


if __name__ == "__main__":
    main()
