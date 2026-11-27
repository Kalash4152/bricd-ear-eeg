"""Run the isolated and combined Stage 4 simulation at the 25 Hz benchmark."""

import argparse
import cmath
import math
import random
import statistics
from collections import defaultdict
from pathlib import Path

from src.acquisition import adc_samples, front_end_response
from src.adc import IdealADC
from src.budget_transients import motion_rows, preservation_rows
from src.drawback_preflight import pole_response
from src.impedance import DEFAULT_CONFIG, ROOT, circuit_impedances, fit_voltage, load_config, lock_in_voltage, tone_samples
from src.noise import (
    amplifier_density_v_per_sqrt_hz,
    boxcar_amplitude,
    input_noise_powers,
    line_noise_rms_and_worst,
    white_input_sample_sd,
)
from src.recording_checks import write_table
from src.spectrum import fft


DEFAULT_BUDGET = ROOT / "configs" / "stage4_budget.json"


def eeg_cells(config, record_samples):
    """Allocate exact 1/f power to positive-frequency cells of a real DFT."""
    rate = config["sample_hz"]
    low, high = config["synthetic"]["eeg_1_over_f_band_hz"]
    if not 0 < low < high < rate / 2:
        raise ValueError("The synthesized EEG band must lie between DC and ADC Nyquist")
    power = config["synthetic"]["eeg_1_over_f_input_rms_v"]**2
    size = 1 << (record_samples - 1).bit_length()
    spacing = rate / size
    cells = []
    for index in range(1, size // 2):
        center = index * spacing
        left = max(low, center - spacing / 2)
        right = min(high, center + spacing / 2)
        if left < right:
            cells.append((index, center, power * math.log(right / left) / math.log(high / low)))
    if not math.isclose(math.fsum(cell[2] for cell in cells), power, rel_tol=1e-12):
        raise ValueError("FFT grid does not cover the full 1/f band")
    return size, cells


def complex_windows(samples, rate, frequency, size, start, origin=0):
    return [
        lock_in_voltage(samples[index:index + size], rate, frequency, index + origin)
        for index in range(start, len(samples) - size + 1, size)
    ]


def convert_samples(converter, samples):
    converted = [converter.convert(value) for value in samples]
    return [item[1] for item in converted], sum(item[2] != 0 for item in converted)


def add_record(records, case, errors, source_samples, clipping=0):
    powers = [abs(error)**2 for error in errors]
    records[case].append({
        "bias": sum(errors) / len(errors),
        "power": statistics.fmean(powers),
        "max_error": math.sqrt(max(powers)),
        "error_windows": len(errors),
        "source_power": statistics.fmean(sample**2 for sample in source_samples),
        "sample_count": len(source_samples),
        "clipped_samples": clipping,
    })


def summary_rows(records, prediction, source_model, common, gain, tolerance):
    for case, realizations in records.items():
        mean_power = statistics.fmean(item["power"] for item in realizations)
        error_rms = math.sqrt(mean_power)
        power_se = statistics.stdev(item["power"] for item in realizations) / math.sqrt(len(realizations))
        error_se = power_se / (2 * error_rms) if error_rms else 0.0
        bias = sum(item["bias"] for item in realizations) / len(realizations)
        worst = max(item["max_error"] for item in realizations)
        sample_power = statistics.fmean(item["source_power"] for item in realizations)
        sample_power_se = statistics.stdev(item["source_power"] for item in realizations) / math.sqrt(len(realizations))
        sample_count = sum(item["sample_count"] for item in realizations)
        clipped = sum(item["clipped_samples"] for item in realizations)
        power_pred, sample_pred, worst_pred, evidence_pred = prediction.get(case, (None, None, None, None))
        power_z = None
        if power_pred is not None:
            if power_se > 0 and evidence_pred in ("PSD", "independent_zero_mean_power_sum"):
                power_z = (mean_power - power_pred) / power_se
                if abs(power_z) > tolerance:
                    raise RuntimeError(f"{case} disagrees with predicted complex power by {power_z:.3g} SE")
            elif abs(error_rms - math.sqrt(power_pred)) > 1e-10:
                raise RuntimeError(f"{case} disagrees with deterministic complex response")
        sample_z = None
        if sample_pred is not None and sample_power_se > 0:
            sample_z = (sample_power - sample_pred) / sample_power_se
            # Roundoff can produce a nonzero SE for exact deterministic powers.
            if abs(sample_z) > tolerance and not math.isclose(sample_power, sample_pred, rel_tol=1e-10):
                raise RuntimeError(f"{case} disagrees with predicted ADC sample power by {sample_z:.3g} SE")
        if worst_pred is not None and worst > worst_pred + 1e-10:
            raise RuntimeError(f"{case} exceeded the deterministic error bound")
        bench = common["benchmark_input_probe_peak_v"]
        yield {
            **common,
            "source": case,
            "evidence": "simulation",
            "run_definition": source_model[case],
            "records": len(realizations),
            "windows": sum(item["error_windows"] for item in realizations),
            "adc_samples": sample_count,
            "clipped_samples": clipped,
            "clipped_fraction": clipped / sample_count,
            "observed_adc_disturbance_rms_uv": math.sqrt(sample_power) * 1e6,
            "predicted_adc_disturbance_rms_uv": math.sqrt(sample_pred) * 1e6 if sample_pred is not None else None,
            "adc_sample_power_difference_se": sample_z,
            "observed_calibrated_complex_rms_uv": error_rms * 1e6,
            "observed_relative_rms_pct": 100 * error_rms / bench,
            "observed_rms_standard_error_uv": error_se * 1e6,
            "observed_complex_power_standard_error_uv2": power_se * 1e12,
            "observed_calibrated_bias_real_uv": bias.real * 1e6,
            "observed_calibrated_bias_imag_uv": bias.imag * 1e6,
            "observed_maximum_window_error_uv": worst * 1e6,
            "observed_maximum_window_error_pct": 100 * worst / bench,
            "predicted_calibrated_complex_rms_uv": math.sqrt(power_pred) * 1e6 if power_pred is not None else None,
            "predicted_relative_rms_pct": 100 * math.sqrt(power_pred) / bench if power_pred is not None else None,
            "prediction_kind": evidence_pred,
            "complex_power_difference_se": power_z,
            "predicted_worst_phase_or_deterministic_uv": worst_pred * 1e6 if worst_pred is not None else None,
            "calibration_gain_magnitude": abs(gain),
            "calibration_gain_phase_deg": math.degrees(cmath.phase(gain)),
        }


def stationary_rows(config, budget):
    rate, grid = config["sample_hz"], config["oversample_hz"]
    frequency, size = config["probe_hz"], config["average_samples"]
    cutoff, current = config["front_end_cutoff_hz"], config["probe_current_peak_a"]
    settings = config["synthetic"]
    count = round(budget["record_seconds"] * rate)
    start = round(budget["settling_seconds"] * rate)
    if (count - start) % size or count - start < size or budget["independent_records"] < 2 or start < rate:
        raise ValueError("Need independent records with settled, complete demodulation windows")
    if start % size:
        raise ValueError("Stationary windows must start on the coherent window grid")
    stride, remainder = divmod(grid, rate)
    if remainder:
        raise ValueError("Input rate must be an integer multiple of the ADC rate")

    truth = current * circuit_impedances(config, frequency)[1]
    response = front_end_response(frequency, grid, cutoff)
    probe = tone_samples(truth * response, rate, frequency, count)
    adc = IdealADC(**config["adc"])
    dc = settings["offset_v"]
    eeg_size, cells = eeg_cells(config, count)
    eeg_transfers = [(index, f, power, front_end_response(f, grid, cutoff)) for index, f, power in cells]
    input_density = amplifier_density_v_per_sqrt_hz(config)
    input_sd = white_input_sample_sd(input_density, grid)
    amp_sample, amp_complex = input_noise_powers(lambda _: input_density**2, config, frequency, (0, grid / 2))
    low, high = settings["eeg_1_over_f_band_hz"]
    eeg_rms = settings["eeg_1_over_f_input_rms_v"]
    eeg_sample, eeg_complex = input_noise_powers(
        lambda f: eeg_rms**2 / (f * math.log(high / low)), config, frequency, (low, high), 0.025
    )
    grid_sample = math.fsum(power * abs(gain)**2 for _, _, power, gain in eeg_transfers)
    grid_complex = 2 * math.fsum(
        power * abs(gain)**2 * (boxcar_amplitude(f - frequency, rate, size)**2
                               + boxcar_amplitude(-f - frequency, rate, size)**2)
        for _, f, power, gain in eeg_transfers
    )
    if not all(math.isclose(a, b, rel_tol=budget["eeg_grid_power_relative_tolerance"])
               for a, b in ((grid_sample, eeg_sample), (grid_complex, eeg_complex))):
        raise RuntimeError("Synthesized EEG spectral grid does not reproduce continuous PSD predictions")

    hum_hz, hum_peak = settings["hum_hz"], settings["hum_peak_v"]
    hum_transfer = front_end_response(hum_hz, grid, cutoff)
    hum_sample_power = abs(hum_transfer)**2 * hum_peak**2 / 2
    hum_rms, hum_worst = line_noise_rms_and_worst(hum_peak, hum_hz, config, frequency)
    gain_power = abs(response)**2
    prediction = {
        "clean_control": (0.0, 0.0, 0.0, "coherent_identity"),
        "amplifier": (amp_complex / gain_power, amp_sample, None, "PSD"),
        "synthetic_1_over_f_eeg": (eeg_complex / gain_power, eeg_sample, None, "PSD"),
        "hum_nominal_stress": (hum_rms**2 / gain_power, hum_sample_power, hum_worst / abs(response), "PSD"),
        "constant_offset": (0.0, dc**2, 0.0, "coherent_identity"),
        "combined_nominal_before_adc": (
            (amp_complex + eeg_complex + hum_rms**2) / gain_power, None, None,
            "independent_zero_mean_power_sum",
        ),
    }
    model = {
        "clean_control": "Settled probe only, before ADC",
        "amplifier": "Probe plus filtered input amplifier noise, before ADC",
        "synthetic_1_over_f_eeg": "Probe plus filtered 1/f EEG surrogate, before ADC",
        "hum_nominal_stress": "Probe plus random-phase 49.8 Hz tone at the baseline stress level, before ADC",
        "constant_offset": "Probe plus constant nominal offset, before ADC",
        "adc_probe_and_offset": "Probe plus nominal offset through ADC once, no other source",
        "combined_nominal_before_adc": "Probe plus amplifier, synthetic EEG, hum and nominal offset, before ADC",
        "combined_nominal_with_adc": "Nominal combined signal through the ADC once",
        "adc_increment_in_combined": "Paired difference after versus before ADC on identical nominal combined signal",
        "combined_rail_stress": "Nominal combined signal through the ADC once with a near-rail offset",
    }
    stress_levels = [(f"hum_sensitivity_{peak * 1e3:g}_mv_peak", peak) for peak in budget["hum_peak_sensitivity_v"]]
    for label, peak in stress_levels:
        scale = peak / hum_peak
        prediction[label] = (
            (scale * hum_rms)**2 / gain_power, scale**2 * hum_sample_power, scale * hum_worst / abs(response), "PSD"
        )
        model[label] = f"Hum-only assumed input stress, {peak * 1e3:g} mV peak, before ADC"

    cutoff_cases = {}
    cutoff_tolerance = budget["cutoff_tolerance_fraction"]
    for fraction in (-cutoff_tolerance, cutoff_tolerance):
        actual = cutoff * (1 + fraction)
        label = f"systematic_cutoff_{actual:g}_hz"
        actual_gain = front_end_response(frequency, grid, actual)
        expected_error = truth * (pole_response(frequency, grid, actual) / pole_response(frequency, grid, cutoff) - 1)
        cutoff_cases[label] = tone_samples(truth * actual_gain, rate, frequency, count)
        prediction[label] = (abs(expected_error)**2, None, abs(expected_error), "systematic_transfer_ratio")
        model[label] = f"Probe only with {actual:g} Hz actual cutoff and {cutoff:g} Hz nominal calibration"

    records = defaultdict(list)
    seeds = random.Random(config["seed"])
    offset_only = [value + dc for value in probe]
    converted_offset, offset_clipping = convert_samples(adc, offset_only[start:])

    for record_index in range(budget["independent_records"]):
        amp_rng = random.Random(seeds.getrandbits(64))
        eeg_rng = random.Random(seeds.getrandbits(64))
        hum_rng = random.Random(seeds.getrandbits(64))
        amplifier = adc_samples([amp_rng.gauss(0.0, input_sd) for _ in range(count * stride)], grid, rate, cutoff)
        coefficients = [0j] * eeg_size
        for index, _, power, gain in eeg_transfers:
            scale = eeg_size * math.sqrt(power) / 2
            coefficient = complex(eeg_rng.gauss(0.0, scale), eeg_rng.gauss(0.0, scale)) * gain
            coefficients[index] = coefficient
            coefficients[-index] = coefficient.conjugate()
        eeg_complex_samples = fft(coefficients, inverse=True)
        if max(abs(value.imag) for value in eeg_complex_samples) > 1e-15:
            raise RuntimeError("Synthesized EEG has an imaginary component")
        eeg = [value.real for value in eeg_complex_samples[:count]]
        hum = tone_samples(hum_transfer * cmath.rect(hum_peak, hum_rng.uniform(0, math.tau)), rate, hum_hz, count)
        combined = [math.fsum(items) + dc for items in zip(probe, amplifier, eeg, hum)]
        converted, clip_count = convert_samples(adc, combined[start:])
        rail_delta = budget["rail_stress_offset_v"] - dc
        rail_converted, rail_count = convert_samples(adc, [value + rail_delta for value in combined[start:]])

        def errors(signal, trim_at=0):
            phasors = complex_windows(signal, rate, frequency, size, start - trim_at, trim_at)
            return [phasor / response - truth for phasor in phasors]

        def store(label, signal, disturbance, clipped=0, trim_at=0):
            error = errors(signal, trim_at)
            add_record(records, label, error, disturbance, clipped)
            return error

        zeros = [0.0] * (count - start)
        clean_e = store("clean_control", probe, zeros)
        isolated = []
        for label, noise in (("amplifier", amplifier), ("synthetic_1_over_f_eeg", eeg), ("hum_nominal_stress", hum)):
            isolated.append(store(label, [p + n for p, n in zip(probe, noise)], noise[start:]))
        offset_e = store("constant_offset", offset_only, [dc] * len(zeros))
        store("adc_probe_and_offset", converted_offset, [u - v for u, v in zip(converted_offset, offset_only[start:])],
              offset_clipping, start)
        raw_e = store("combined_nominal_before_adc", combined, [x - y for x, y in zip(combined[start:], probe[start:])])
        converted_e = store("combined_nominal_with_adc", converted, [x - y for x, y in zip(converted, probe[start:])],
                            clip_count, start)
        add_record(records, "adc_increment_in_combined", [x - y for x, y in zip(converted_e, raw_e)],
                   [x - y for x, y in zip(converted, combined[start:])], clip_count)
        store("combined_rail_stress", rail_converted, [x - y for x, y in zip(rail_converted, probe[start:])],
              rail_count, start)
        for label, peak in stress_levels:
            noise = [value * peak / hum_peak for value in hum]
            store(label, [p + n for p, n in zip(probe, noise)], noise[start:])
        for label, signal in cutoff_cases.items():
            store(label, signal, [x - y for x, y in zip(signal[start:], probe[start:])])

        # Add complex errors, rather than adding magnitudes or assuming ADC independence.
        combined_check = (
            abs(total - (a + e + h + dc_error - 3 * clean))
            for total, a, e, h, dc_error, clean in zip(raw_e, *isolated, offset_e, clean_e)
        )
        if max(combined_check) > 1e-12:
            raise RuntimeError("Pre-ADC combined complex response is not the sum of isolated sources")
        if record_index == 0:
            fit = fit_voltage(converted[:size], rate, frequency, start) / response - truth
            if abs(fit - converted_e[0]) > 1e-12:
                raise RuntimeError("Independent sine fit disagrees with combined I/Q result")

    common = {
        "seed": config["seed"],
        "probe_hz": frequency,
        "benchmark_input_probe_peak_v": abs(truth),
        "probe_current_peak_a": current,
        "adc_sample_hz": rate,
        "input_grid_hz": grid,
        "nominal_front_end_cutoff_hz": cutoff,
        "window_samples": size,
        "first_window_start_sample": start,
        "duration_seconds_per_record": budget["record_seconds"],
        "nominal_dc_offset_v": dc,
        "adc_input_peak_range_v": adc.full_scale_peak_v,
        "adc_bits": adc.bits,
    }
    return list(summary_rows(records, prediction, model, common, response, budget["statistical_power_tolerance_sigma"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--budget", type=Path, default=DEFAULT_BUDGET)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    config, budget = load_config(args.baseline), load_config(args.budget)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    outputs = (
        ("stationary_error_budget.csv", stationary_rows),
        ("motion_error_budget.csv", motion_rows),
        ("eeg_preservation_check.csv", preservation_rows),
    )
    for name, experiment in outputs:
        rows = experiment(config, budget)
        if experiment is motion_rows and budget["motion_cross_check_probe_hz"] != config["probe_hz"]:
            rows += motion_rows(config, budget, budget["motion_cross_check_probe_hz"])
        for row in rows:
            row.update(baseline_settings_id=args.baseline.stem, budget_settings_id=args.budget.stem)
        write_table(args.output_dir / name, rows)
        print(f"{name}: {len(rows)} cases")


if __name__ == "__main__":
    main()
