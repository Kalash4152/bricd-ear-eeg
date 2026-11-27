"""Generate a 30-second synthetic record and verify acquisition and coexistence."""

import argparse
import cmath
import csv
import gzip
import io
import math
import random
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
from src.noise import amplifier_density_v_per_sqrt_hz, input_noise_powers, white_input_sample_sd


def capture_components(config, output_path):
    rate = config["sample_hz"]
    high_rate = config["oversample_hz"]
    cutoff = config["front_end_cutoff_hz"]
    frequency = config["probe_hz"]
    current = config["probe_current_peak_a"]
    settings = config["synthetic"]
    count = round(high_rate * config["duration_seconds"])
    ear, path = circuit_impedances(config, frequency)
    density = amplifier_density_v_per_sqrt_hz(config)
    noise_sd = white_input_sample_sd(density, high_rate)
    sample_power, _ = input_noise_powers(lambda _: density**2, config, frequency, (0, high_rate / 2))
    rng = random.Random(config["seed"])

    oversampled = {
        "probe_v": tone_samples(current * path, high_rate, frequency, count),
        "brain_v": tone_samples(settings["brain_peak_v"], high_rate, settings["brain_hz"], count),
        "movement_v": [
            settings["movement_peak_v"] * math.exp(-0.5 * ((i / high_rate - 10) / 0.08)**2)
            for i in range(count)
        ],
        "hum_v": tone_samples(settings["hum_peak_v"], high_rate, settings["hum_hz"], count),
        "offset_v": [settings["offset_v"]] * count,
        "amplifier_noise_v": [rng.gauss(0.0, noise_sd) for _ in range(count)],
    }
    raw = [adc_samples(signal, high_rate, rate, None) for signal in oversampled.values()]
    filtered = [adc_samples(signal, high_rate, rate, cutoff) for signal in oversampled.values()]
    combined = adc_samples([math.fsum(values) for values in zip(*oversampled.values())], high_rate, rate, cutoff)
    expected_count = round(config["duration_seconds"] * rate)
    if len(combined) != expected_count or not all(math.isfinite(value) for value in combined):
        raise RuntimeError("Unexpected count or nonfinite ADC result")
    if max(abs(math.fsum(values) - total) for total, values in zip(combined, zip(*filtered))) > 1e-11:
        raise RuntimeError("Separately filtered components do not sum to the acquired record")
    adc = IdealADC(**config["adc"])
    converted = [adc.convert(voltage) for voltage in combined]

    fields = ["sample", "time_s", "ear_real_ohm", "ear_imag_ohm", "path_real_ohm", "path_imag_ohm", "current_a"]
    fields.extend(f"{prefix}_{key}" for prefix in ("unfiltered", "filtered") for key in oversampled)
    fields.extend(("adc_input_v", "adc_code", "adc_total_v", "adc_overrange"))
    with output_path.open("wb") as stream:
        with gzip.GzipFile(filename="", fileobj=stream, mode="wb", mtime=0) as compressed:
            with io.TextIOWrapper(compressed, encoding="utf-8", newline="") as record:
                writer = csv.writer(record)
                writer.writerow(fields)
                for index, values in enumerate(zip(*raw, *filtered, combined)):
                    time_s = index / rate
                    current_sample = current * math.cos(math.tau * frequency * time_s)
                    row = (time_s, ear.real, ear.imag, path.real, path.imag, current_sample, *values)
                    code, quantized, overrange = converted[index]
                    writer.writerow([index, *(f"{value:.12g}" for value in row), code, f"{quantized:.12g}", overrange])

    # Avoid including the front-end startup in the noise check.
    noise = filtered[-1][rate:]
    noise_rms = math.sqrt(math.fsum(value**2 for value in noise) / len(noise))
    return {
        "evidence": "simulation",
        "seed": config["seed"],
        "probe_hz": frequency,
        "input_grid_hz": high_rate,
        "adc_sample_hz": rate,
        "front_end_cutoff_hz": cutoff,
        "duration_s": config["duration_seconds"],
        "adc_samples": len(combined),
        "adc_bits": adc.bits,
        "adc_full_scale_peak_v": adc.full_scale_peak_v,
        "adc_lsb_v": adc.step_v,
        "adc_overrange_count": sum(direction != 0 for _, _, direction in converted),
        "synthetic_offset_v": settings["offset_v"],
        "amplifier_input_noise_density_nv_per_sqrt_hz": settings["amplifier_input_noise_density_nv_per_sqrt_hz"],
        "amplifier_grid_noise_sd_v": noise_sd,
        "predicted_filtered_amplifier_noise_rms_v": math.sqrt(sample_power),
        "observed_filtered_amplifier_noise_rms_v": noise_rms,
        "amplifier_rms_settling_excluded_s": 1,
        "output": output_path.name,
    }


def phase_sweep(config):
    high_rate = config["oversample_hz"]
    rate = config["sample_hz"]
    cutoff = config["front_end_cutoff_hz"]
    count = config["average_samples"]
    start = rate + 7
    high_count = (start + count) * (high_rate // rate)
    rows = []
    for frequency in (config["probe_hz"], config["synthetic"]["precedent_probe_hz"]):
        path = circuit_impedances(config, frequency)[1]
        magnitude = abs(path) * config["probe_current_peak_a"]
        response = front_end_response(frequency, high_rate, cutoff)
        for phase in (0, -45, 45, -90, 90, -179.9, 179.9):
            expected = cmath.rect(magnitude, math.radians(phase))
            signal = tone_samples(expected, high_rate, frequency, high_count)
            for mode, low_pass_hz, gain in (
                ("bypass", None, 1 + 0j), ("front_end", cutoff, response)
            ):
                samples = adc_samples(signal, high_rate, rate, low_pass_hz)[start:start + count]
                iq = lock_in_voltage(samples, rate, frequency, start)
                fit = fit_voltage(samples, rate, frequency, start)
                for estimate in (("raw", 1 + 0j), ("calibrated", gain)) if mode == "front_end" else (("raw", 1 + 0j),):
                    calibration, divisor = estimate
                    reference = expected * gain / divisor
                    for method, observed in (("I/Q", iq / divisor), ("sine_fit", fit / divisor)):
                        mag_error = 100 * (abs(observed) / abs(reference) - 1)
                        phase_error = wrapped_phase_error_degrees(observed, reference)
                        rows.append({
                            "evidence": "simulation",
                            "probe_hz": frequency,
                            "input_phase_deg": phase,
                            "front_end": mode,
                            "estimate": calibration,
                            "method": method,
                            "expected_amplitude_peak_v": abs(reference),
                            "recovered_amplitude_peak_v": abs(observed),
                            "expected_phase_deg": phase_degrees(reference),
                            "recovered_phase_deg": phase_degrees(observed),
                            "magnitude_error_pct": mag_error,
                            "wrapped_phase_error_deg": phase_error,
                            "pass": abs(mag_error) < 0.1 and abs(phase_error) < 0.1,
                            "window_start_sample": start,
                            "window_samples": count,
                        })
    return rows


def ten_hz_checks(config):
    high_rate = config["oversample_hz"]
    rate = config["sample_hz"]
    cutoff = config["front_end_cutoff_hz"]
    count = config["average_samples"]
    settings = config["synthetic"]
    frequency = settings["precedent_probe_hz"]
    brain_frequency = settings["brain_hz"]
    current = config["probe_current_peak_a"]
    expected_path = circuit_impedances(config, frequency)[1]
    response = front_end_response(frequency, high_rate, cutoff)
    high_count = round(config["duration_seconds"] * high_rate)
    start = round(config["duration_seconds"] * rate) - count

    def capture(phasor, tone_frequency):
        signal = tone_samples(phasor, high_rate, tone_frequency, high_count)
        return adc_samples(signal, high_rate, rate, cutoff)[start:start + count]

    brain = capture(settings["brain_peak_v"], brain_frequency)
    probe = capture(current * expected_path, frequency)
    rows = []
    for phase in (None, 0, 45, 90, 135, 180, 270):
        coincident = (
            [0.0] * count if phase is None
            else capture(cmath.rect(settings["coincident_brain_peak_v"], math.radians(phase)), frequency)
        )
        probe_off = [a + b for a, b in zip(brain, coincident)]
        probe_on = [a + b for a, b in zip(probe_off, probe)]
        voltage = lock_in_voltage(probe_on, rate, frequency, start)
        path = voltage / (current * response)
        fitted_path = fit_voltage(probe_on, rate, frequency, start) / (current * response)
        removed = tone_samples(voltage, rate, frequency, count, start)
        cleaned = [measured - predicted for measured, predicted in zip(probe_on, removed)]
        raw_brain = abs(fit_voltage(probe_off, rate, brain_frequency, start))
        on_brain = abs(fit_voltage(probe_on, rate, brain_frequency, start))
        cleaned_brain = abs(fit_voltage(cleaned, rate, brain_frequency, start))
        raw_coincident = abs(fit_voltage(probe_off, rate, frequency, start))
        on_coincident = abs(fit_voltage(probe_on, rate, frequency, start))
        cleaned_coincident = abs(fit_voltage(cleaned, rate, frequency, start))
        expected_error = settings["coincident_brain_peak_v"] / current if phase is not None else 0.0
        rows.append({
            "evidence": "simulation",
            "probe_hz": frequency,
            "distinct_brain_hz": brain_frequency,
            "coincident_brain_input_phase_deg": phase,
            "expected_path_magnitude_ohm": abs(expected_path),
            "recovered_path_magnitude_ohm": abs(path),
            "expected_path_phase_deg": phase_degrees(expected_path),
            "recovered_path_phase_deg": phase_degrees(path),
            "path_magnitude_error_pct": 100 * (abs(path) / abs(expected_path) - 1),
            "path_wrapped_phase_error_deg": wrapped_phase_error_degrees(path, expected_path),
            "expected_complex_error_ohm": expected_error,
            "observed_complex_error_ohm": abs(path - expected_path),
            "complex_error_pct": 100 * abs(path - expected_path) / abs(expected_path),
            "iq_fit_difference_ohm": abs(path - fitted_path),
            "distinct_brain_probe_off_peak_v": raw_brain,
            "distinct_brain_probe_on_peak_v": on_brain,
            "distinct_brain_after_subtraction_peak_v": cleaned_brain,
            "distinct_brain_retained_pct": 100 * cleaned_brain / raw_brain,
            "probe_bin_probe_off_peak_v": raw_coincident,
            "probe_bin_probe_on_peak_v": on_coincident,
            "probe_bin_after_subtraction_peak_v": cleaned_coincident,
            "coincident_brain_retained_pct": 100 * cleaned_coincident / raw_coincident if phase is not None else None,
            "pass": (
                abs(path - fitted_path) < 1e-5
                and abs(abs(path - expected_path) - expected_error) < 1e-5
                and abs(cleaned_brain / raw_brain - 1) < 1e-6
                and cleaned_coincident < 1e-10
            ),
            "window_start_sample": start,
            "window_samples": count,
        })
    return rows


def write_table(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    config = load_config(args.config)
    output = args.output_dir
    output.mkdir(parents=True, exist_ok=True)
    metadata = capture_components(config, output / "synthetic_30s.csv.gz")
    write_table(output / "synthetic_record_metadata.csv", [metadata])
    response_rows = []
    for frequency in sorted({config["probe_hz"], config["synthetic"]["precedent_probe_hz"]}):
        gain = front_end_response(frequency, config["oversample_hz"], config["front_end_cutoff_hz"])
        response_rows.append({
            "evidence": "analytical_prediction",
            "probe_hz": frequency,
            "gain_v_per_v": abs(gain),
            "gain_db": 20 * math.log10(abs(gain)),
            "phase_deg": phase_degrees(gain),
            "input_grid_hz": config["oversample_hz"],
            "front_end_cutoff_hz": config["front_end_cutoff_hz"],
        })
    write_table(output / "front_end_response.csv", response_rows)
    phase_rows = phase_sweep(config)
    replay_rows = ten_hz_checks(config)
    write_table(output / "phase_sweep.csv", phase_rows)
    write_table(output / "ten_hz_replay.csv", replay_rows)
    if not all(row["pass"] for row in phase_rows + replay_rows):
        raise SystemExit("FAIL: see phase_sweep.csv and ten_hz_replay.csv")
    max_mag = max(abs(row["magnitude_error_pct"]) for row in phase_rows)
    max_phase = max(abs(row["wrapped_phase_error_deg"]) for row in phase_rows)
    print(f"PASS: {metadata['adc_samples']} ADC samples with independently saved components")
    print(f"PASS: {len(phase_rows)} phase-sweep checks, max magnitude {max_mag:.3g}%, phase {max_phase:.3g} deg")
    print(f"PASS: {len(replay_rows)} synthetic 10 Hz coexistence cases")


if __name__ == "__main__":
    main()
