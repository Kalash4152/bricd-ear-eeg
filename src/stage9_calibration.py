"""Evaluate switched, same-front-end complex impedance calibration."""

import argparse
import cmath
import csv
import itertools
import math
import random
import statistics
from pathlib import Path

from src.acquisition import adc_samples, front_end_response
from src.adc import IdealADC
from src.drawback_preflight import pole_response
from src.impedance import (
    ROOT, circuit_impedances, fit_voltage, load_config, lock_in_voltage, tone_samples,
)
from src.noise import input_noise_powers
from src.recording_checks import write_table


SETTINGS = ROOT / "configs" / "stage9_calibration.json"
BOLTZMANN_J_PER_K = 1.380649e-23
SIMULATION_FREQUENCIES = (25, 75, 90)


def adc_probe(path, frequency, cutoff, baseline):
    return baseline["probe_current_peak_a"] * path * front_end_response(frequency, baseline["oversample_hz"], cutoff)


def switched_check(frequency, cutoff, baseline, settings):
    """Generate the two-input waveform, then filter it once with continuous state."""
    grid, rate = baseline["oversample_hz"], baseline["sample_hz"]
    window = baseline["average_samples"]
    current = baseline["probe_current_peak_a"]
    resistance = settings["reference_ohm"]
    _, path = circuit_impedances(baseline, frequency)
    stop = round(grid * settings["cycle_seconds"])
    cycles = window * frequency / rate
    start = round(rate * settings["reference_switch_at_seconds"])
    guard = round(rate * settings["guard_seconds_each_switch"])
    reference_length = window * settings["reference_windows"]
    output_start = start + guard
    returned = output_start + reference_length
    path_start = returned + guard
    if not cycles.is_integer() or grid % rate != 0:
        raise ValueError("Switching check requires a coherent estimator and integer ADC decimation")
    if path_start + window > round(rate * settings["cycle_seconds"]):
        raise ValueError("The switching cycle must fit reference, both guards, and a fresh path window")
    signal = tone_samples(current * path, grid, frequency, stop)
    reference_signal = tone_samples(current * resistance, grid, frequency, stop)
    stride = grid // rate
    mux = [value + settings["reference_offset_v"] if start * stride <= i < returned * stride
           else signal[i] + settings["path_offset_v"] for i, value in enumerate(reference_signal)]
    samples = adc_samples(mux, grid, rate, cutoff)
    converter = IdealADC(**baseline["adc"])
    digitized = [converter.convert(value) for value in samples]
    if any(flag for _, _, flag in digitized):
        raise RuntimeError("Reference switching exceeded the converter rails")
    volts = [voltage for _, voltage, _ in digitized]
    nominal_gain = front_end_response(frequency, grid, baseline["front_end_cutoff_hz"])
    actual_gain = pole_response(frequency, grid, cutoff)
    reference_actual = current * resistance * actual_gain
    path_actual = current * path * actual_gain
    rows = []
    for stream in ("analog_samples", "ideal_adc_reconstruction"):
        waveform = samples if stream == "analog_samples" else volts
        reference_span = waveform[output_start:returned]
        path_span = waveform[path_start:path_start + window]
        observed_ref = lock_in_voltage(reference_span, rate, frequency, output_start)
        observed_path = lock_in_voltage(path_span, rate, frequency, path_start)
        fit_ref = fit_voltage(reference_span, rate, frequency, output_start)
        fit_path = fit_voltage(path_span, rate, frequency, path_start)
        ratio = resistance * observed_path / observed_ref
        nominal = observed_path / (current * nominal_gain)
        independent = resistance * fit_path / fit_ref
        if abs(independent - ratio) / abs(path) > 1e-9:
            raise RuntimeError("Switched ratio I/Q disagrees with sine/cosine/DC fit")
        if stream == "analog_samples" and max(abs(reference_actual - observed_ref), abs(path_actual - observed_path)) > 1e-9:
            raise RuntimeError("Switch guard did not suppress the analytical step/transient residual")
        rows.append({
            "evidence": "switched_same_chain_simulation", "probe_hz": frequency, "common_cutoff_hz": cutoff,
            "samples": stream, "reference_peak_uv": abs(observed_ref) * 1e6,
            "path_peak_uv": abs(observed_path) * 1e6, "nominal_calibration_error_pct": 100 * abs(nominal / path - 1),
            "nominal_phase_error_deg": math.degrees(cmath.phase(nominal / path)),
            "ratio_calibration_error_pct": 100 * abs(ratio / path - 1),
            "ratio_phase_error_deg": math.degrees(cmath.phase(ratio / path)),
            "ratio_magnitude_error_pct": 100 * (abs(ratio / path) - 1),
            "fit_discrepancy_ohm": abs(independent - ratio), "guard_seconds": guard / rate,
            "reference_seconds": reference_length / rate, "lost_eeg_pct": 100 * (2 * guard + reference_length) / (rate * settings["cycle_seconds"]),
            "no_fresh_impedance_pct": 100 * (2 * guard + reference_length + window - 1) / (rate * settings["cycle_seconds"]),
        })
    return rows


def reference_phasor_noise(frequency, cutoff, resistance, baseline, settings):
    noise_config = {**baseline, "front_end_cutoff_hz": cutoff,
                    "average_samples": baseline["average_samples"] * settings["reference_windows"]}
    electronics = settings["reference_electronics_noise_nv_sqrt_hz"] * 1e-9
    resistor_psd = 4 * BOLTZMANN_J_PER_K * settings["reference_temperature_k"] * resistance
    _, variance = input_noise_powers(lambda _: electronics**2 + resistor_psd, noise_config, frequency,
                                    (0, baseline["oversample_hz"] / 2), 0.2)
    step = IdealADC(**baseline["adc"]).step_v
    # Delta model: treat quantization as independent only in the noise-budget
    # scenario. The switched check measures deterministic conversion separately.
    return variance, 4 * step**2 / (12 * noise_config["average_samples"])


def sensitivity_rows(baseline, settings, scan):
    resistance = settings["reference_ohm"]
    rate = baseline["oversample_hz"]
    nominal = baseline["front_end_cutoff_hz"]
    for row in scan:
        frequency = int(row["probe_hz"])
        _, path = circuit_impedances(baseline, frequency)
        nominal_adc = adc_probe(path, frequency, nominal, baseline)
        numerator_noise = abs(nominal_adc) * float(row["predicted_relative_rms_pct"]) / 100
        nominal_random = numerator_noise / abs(nominal_adc)
        for cutoff in settings["common_cutoff_hz"]:
            nominal_bias = abs(front_end_response(frequency, rate, cutoff) / front_end_response(frequency, rate, nominal) - 1)
            path_adc = adc_probe(path, frequency, cutoff, baseline)
            reference_adc = adc_probe(resistance, frequency, cutoff, baseline)
            sigma_ref = math.sqrt(sum(reference_phasor_noise(frequency, cutoff, resistance, baseline, settings)))
            if abs(reference_adc) < settings["minimum_reference_snr_rms"] * sigma_ref:
                raise ValueError("Reference phasor is too small for a stable quotient")
            shared_random = math.hypot(numerator_noise / abs(path_adc), sigma_ref / abs(reference_adc))

            slot_cutoffs = {sign: cutoff * (1 + sign * settings["maximum_between_slot_cutoff_fraction"])
                            for sign in (-1, 1)}
            slot_resistances = {sign: resistance * (1 + sign * settings["reference_tolerance_fraction"])
                                for sign in (-1, 1)}
            slot_noise = {
                (cutoff_sign, resistance_sign): reference_phasor_noise(frequency, slot_cutoffs[cutoff_sign],
                                                                      slot_resistances[resistance_sign], baseline, settings)
                for cutoff_sign, resistance_sign in itertools.product((-1, 1), repeat=2)
            }

            def corner(signs):
                cutoff_sign, gain_sign, phase_sign, tolerance_sign = signs
                ref_cutoff = slot_cutoffs[cutoff_sign]
                gain = (1 + gain_sign * settings["maximum_between_slot_gain_fraction"])
                phase = cmath.exp(1j * math.radians(phase_sign * settings["maximum_between_slot_phase_deg"]))
                real_resistance = slot_resistances[tolerance_sign]
                actual_ref = adc_probe(real_resistance, frequency, ref_cutoff, baseline) * gain * phase
                gamma = (resistance / path) * path_adc / actual_ref
                systematic = abs(gamma - 1)
                analog_power, converter_power = slot_noise[cutoff_sign, tolerance_sign]
                corner_sigma_ref = math.sqrt(gain**2 * analog_power + converter_power)
                random_error = math.hypot(abs(resistance / path / actual_ref) * numerator_noise,
                                          abs(gamma) * corner_sigma_ref / abs(actual_ref))
                return math.hypot(systematic, random_error), systematic, random_error

            worst, worst_bias, worst_random = max(corner(signs) for signs in itertools.product((-1, 1), repeat=4))
            yield {"evidence": "development_psd_with_calibration_sensitivity_model", "probe_hz": frequency,
                   "protected_screen_eligible": row["eligible"], "common_cutoff_hz": cutoff,
                   "adc_probe_peak_uv": abs(path_adc) * 1e6, "development_adc_error_uv_rms": numerator_noise * 1e6,
                   "reference_adc_error_uv_rms": sigma_ref * 1e6,
                   "nominal_gain_bias_pct": 100 * nominal_bias,
                   "nominal_rms_with_bias_pct": 100 * math.hypot(nominal_random, nominal_bias),
                   "shared_ratio_first_order_rms_pct": 100 * shared_random,
                   "bounded_ratio_bias_pct_at_worst_rms_corner": worst_bias * 100,
                   "bounded_ratio_random_rms_pct_at_worst_rms_corner": worst_random * 100,
                   "bounded_ratio_rms_pct": worst * 100}


def monte_carlo(baseline, settings, sweep):
    rng = random.Random(baseline["seed"] + settings["monte_carlo_seed_offset"])
    count = settings["monte_carlo_trials"]
    resistance = settings["reference_ohm"]
    for row in sweep:
        frequency, cutoff = row["probe_hz"], row["common_cutoff_hz"]
        if frequency not in SIMULATION_FREQUENCIES:
            continue
        _, path = circuit_impedances(baseline, frequency)
        path_adc = adc_probe(path, frequency, cutoff, baseline)
        ref_adc = adc_probe(resistance, frequency, cutoff, baseline)
        path_sd = row["development_adc_error_uv_rms"] * 1e-6 / math.sqrt(2)
        ref_sd = row["reference_adc_error_uv_rms"] * 1e-6 / math.sqrt(2)
        nominal = adc_probe(path, frequency, baseline["front_end_cutoff_hz"], baseline)
        errors = {"nominal": [], "ratio": []}
        for _ in range(count):
            measured = path_adc + complex(rng.gauss(0, path_sd), rng.gauss(0, path_sd))
            reference = ref_adc + complex(rng.gauss(0, ref_sd), rng.gauss(0, ref_sd))
            errors["nominal"].append(abs(measured / nominal - 1)**2)
            errors["ratio"].append(abs(resistance * measured / reference / path - 1)**2)
        for method, powers in errors.items():
            expected = row["nominal_rms_with_bias_pct"] if method == "nominal" else row["shared_ratio_first_order_rms_pct"]
            mean = statistics.fmean(powers)
            se = statistics.stdev(powers) / math.sqrt(count)
            deviation = (mean - (expected / 100)**2) / se
            if abs(deviation) > 5:
                raise RuntimeError("Ratio noise propagation disagrees with Monte Carlo")
            yield {"evidence": "paired_complex_phasor_monte_carlo", "probe_hz": frequency, "common_cutoff_hz": cutoff,
                   "method": method, "predicted_complex_rms_pct": expected, "simulated_complex_rms_pct": 100 * math.sqrt(mean),
                   "power_difference_se": deviation, "trials": count, "seed": baseline["seed"] + settings["monte_carlo_seed_offset"]}


def read_screen(path, baseline, screen_settings):
    probes = range(screen_settings["minimum_probe_hz"], screen_settings["maximum_probe_hz"] + 1,
                   screen_settings["step_hz"])
    expected = {f for f in probes if f * baseline["average_samples"] % baseline["sample_hz"] == 0}
    with path.open(encoding="utf-8", newline="") as stream:
        scan = list(csv.DictReader(stream))
    found = {int(row["probe_hz"]) for row in scan}
    if found != expected or len(scan) != len(expected):
        raise ValueError("The Stage 4 summary must have one row for each coherent candidate")
    for row in scan:
        value = float(row["predicted_relative_rms_pct"])
        if not math.isfinite(value) or value < 0 or row["eligible"] not in {"True", "False"}:
            raise ValueError(f"Invalid Stage 4 summary at {row['probe_hz']} Hz")
    return scan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    baseline, settings = load_config(), load_config(SETTINGS)
    screen_settings = load_config(ROOT / "configs" / "eesm19_frequency.json")
    scan = read_screen(ROOT / "results" / "stage4_decision.csv", baseline, screen_settings)
    sweep = list(sensitivity_rows(baseline, settings, scan))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    switched = [row for f in SIMULATION_FREQUENCIES for cutoff in settings["common_cutoff_hz"]
                for row in switched_check(f, cutoff, baseline, settings)]
    write_table(args.output_dir / "stage9_calibration_sweep.csv", sweep)
    write_table(args.output_dir / "stage9_calibration_switch.csv", switched)
    write_table(args.output_dir / "stage9_calibration_monte_carlo.csv", list(monte_carlo(baseline, settings, sweep)))
    maxima = []
    eligible = sorted({row["probe_hz"] for row in sweep if row["protected_screen_eligible"] == "True"})
    for frequency in eligible:
        rows = [row for row in sweep if row["probe_hz"] == frequency]
        maxima.append({"probe_hz": frequency, **{f"maximum_{key}": max(row[key] for row in rows) for key in
                      ("nominal_rms_with_bias_pct", "shared_ratio_first_order_rms_pct", "bounded_ratio_rms_pct")}})
    write_table(args.output_dir / "stage9_calibration_rank.csv", maxima)
    for key in list(maxima[0])[1:]:
        winner = min(maxima, key=lambda row: row[key])
        print(f"{key}: minimum at {winner['probe_hz']} Hz ({winner[key]:.3f}%)")


if __name__ == "__main__":
    main()
