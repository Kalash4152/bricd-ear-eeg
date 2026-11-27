"""Quantify clock mismatch, harmonics, and amplifier flicker in the lock-in."""

import argparse
import cmath
import math
from pathlib import Path
import random
import statistics

from .acquisition import adc_samples, front_end_response
from .impedance import (
    DEFAULT_CONFIG, ROOT, circuit_impedances, fit_voltage, load_config,
    lock_in_voltage, phase_degrees, tone_samples, wrapped_phase_error_degrees,
)
from .noise import amplifier_density_v_per_sqrt_hz, input_noise_powers, white_input_sample_sd
from .recording_checks import write_table
from .spectrum import fft
from .stage5_figures import generate


SETTINGS = ROOT / "configs" / "stage5_interference.json"
PHASOR_TOLERANCE_V = 1e-10


def frontend(frequency, config):
    return front_end_response(frequency, config["oversample_hz"], config["front_end_cutoff_hz"])


def window_response(offset_hz, sample_hz, count):
    """Complex mean of exp(j 2π offset n / fs), indexed from n=0."""
    radians = math.pi * math.remainder(offset_hz, sample_hz) / sample_hz
    if radians == 0:
        return 1 + 0j
    return (math.sin(count * radians) / (count * math.sin(radians))
            * cmath.exp(1j * (count - 1) * radians))


def image_weights(tone_hz, reference_hz, sample_hz, count):
    return (window_response(tone_hz - reference_hz, sample_hz, count),
            window_response(-tone_hz - reference_hz, sample_hz, count))


def tone_projection(phasor, physical_tone_hz, physical_adc_hz, config):
    sample_hz, reference_hz = config["sample_hz"], config["probe_hz"]
    count = config["average_samples"]
    interpreted_hz = physical_tone_hz * sample_hz / physical_adc_hz
    direct, mirror = image_weights(interpreted_hz, reference_hz, sample_hz, count)
    predicted = direct * phasor + mirror * phasor.conjugate()
    # Physical time stamps govern acquisition. The NCO keeps its nominal step.
    samples = tone_samples(phasor, physical_adc_hz, physical_tone_hz, count)
    observed = lock_in_voltage(samples, sample_hz, reference_hz)
    regression = fit_voltage(samples, sample_hz, reference_hz)
    if max(abs(observed - predicted), abs(observed - regression)) > PHASOR_TOLERANCE_V:
        raise ValueError(f"Finite-window leakage check failed at {interpreted_hz:g} Hz")
    return predicted, observed


def mean_power(phasors):
    return statistics.mean(abs(value)**2 for value in phasors)


def power_standard_error(phasors):
    return statistics.stdev(abs(value)**2 for value in phasors) / math.sqrt(len(phasors))


def clock_checks(config, settings):
    """Apply physical clock offsets to one clock at a time, keeping NCO steps fixed."""
    sample_hz, reference_hz = config["sample_hz"], config["probe_hz"]
    count, current = config["average_samples"], config["probe_current_peak_a"]
    gain = frontend(reference_hz, config)
    benchmark = current * abs(circuit_impedances(config, reference_hz)[1])
    phases = [math.tau * i / settings["phase_quadrature_count"]
              for i in range(settings["phase_quadrature_count"])]
    sweeps = [("ppm", value) for value in settings["ppm_offsets"]]
    sweeps.extend(("Hz", value) for value in settings["clock_hz_offsets"])
    rows = []
    for moving_clock, nominal in (("probe", reference_hz), ("ADC", sample_hz)):
        for unit, offset in sweeps:
            clock_delta_hz = nominal * offset / 1e6 if unit == "ppm" else offset
            physical_probe = reference_hz + clock_delta_hz if moving_clock == "probe" else reference_hz
            physical_adc = sample_hz + clock_delta_hz if moving_clock == "ADC" else sample_hz
            interpreted_probe = physical_probe * sample_hz / physical_adc
            digital_offset = interpreted_probe - reference_hz
            # Phase of the excitation and NCO is aligned at the local window start.
            truth = current * circuit_impedances(config, physical_probe)[1]
            analog_probe = truth * frontend(physical_probe, config)
            expected, observed = tone_projection(analog_probe, physical_probe, physical_adc, config)
            expected_error, error = expected / gain - truth, observed / gain - truth
            ratio = observed / (gain * truth)
            common = {
                "stage_task": "5.1", "evidence": "isolated_simulation_and_analytical_prediction",
                "perturbed_clock": moving_clock, "offset_unit": unit, "offset_native": offset,
                "perturbed_clock_delta_hz": clock_delta_hz, "reference_hz": reference_hz,
                "physical_probe_hz": physical_probe, "physical_adc_hz": physical_adc,
                "interpreted_probe_hz": interpreted_probe, "probe_reference_offset_hz": digital_offset,
                "window_samples": count, "relative_phase_epoch": "first_sample",
                "phase_advance_over_N_samples_deg": 360 * digital_offset * count / sample_hz,
                "phase_advance_first_to_last_deg": 360 * digital_offset * (count - 1) / sample_hz,
            }
            for hum_hz in settings["mains_hz"]:
                interpreted_hum = hum_hz * sample_hz / physical_adc
                direct, mirror = image_weights(interpreted_hum, reference_hz, sample_hz, count)
                hum_source = config["synthetic"]["hum_peak_v"] * frontend(hum_hz, config)
                predictions, simulated = zip(*(
                    tone_projection(hum_source * cmath.exp(1j * phase), hum_hz, physical_adc, config)
                    for phase in phases
                ))
                hum_rms = abs(hum_source) * math.hypot(abs(direct), abs(mirror)) / abs(gain)
                simulated_hum_rms = math.sqrt(mean_power(simulated)) / abs(gain)
                if abs(hum_rms - simulated_hum_rms) > PHASOR_TOLERANCE_V:
                    raise ValueError("Clock interference phase average did not reproduce the analytical RMS")
                rows.append({
                    **common, "physical_hum_hz": hum_hz, "interpreted_hum_hz": interpreted_hum,
                    "input_hum_peak_uv": config["synthetic"]["hum_peak_v"] * 1e6,
                    "hum_input_phase_count": len(phases),
                    "predicted_interference_only_rms_uv": hum_rms * 1e6,
                    "simulated_interference_only_rms_uv": simulated_hum_rms * 1e6,
                    "predicted_interference_only_worst_uv": abs(hum_source) * (abs(direct) + abs(mirror)) / abs(gain) * 1e6,
                    "predicted_probe_only_error_real_uv": expected_error.real * 1e6,
                    "predicted_probe_only_error_imag_uv": expected_error.imag * 1e6,
                    "simulated_probe_only_error_real_uv": error.real * 1e6,
                    "simulated_probe_only_error_imag_uv": error.imag * 1e6,
                    "probe_only_complex_error_uv": abs(error) * 1e6,
                    "probe_only_complex_error_pct_of_nominal": 100 * abs(error) / benchmark,
                    "probe_only_magnitude_error_pct": 100 * (abs(ratio) - 1),
                    "probe_only_wrapped_phase_error_deg": wrapped_phase_error_degrees(observed / gain, truth),
                    "max_projection_disagreement_uv": 1e6 * max(
                        abs(expected - observed), *(abs(a - b) for a, b in zip(predictions, simulated)),
                    ),
                    "status": "PASS",
                })
    return rows


def harmonic_component(name, order, frequency, input_phase_zero_phasor, config, rng, trials):
    transfer = frontend(frequency, config)
    adc_phasor = input_phase_zero_phasor * transfer
    count, sample_hz = config["average_samples"], config["sample_hz"]
    direct, mirror = image_weights(frequency, config["probe_hz"], sample_hz, count)
    theoretical_rms = abs(adc_phasor) * math.hypot(abs(direct), abs(mirror))
    theoretical_worst = abs(adc_phasor) * (abs(direct) + abs(mirror))
    simulated = []
    raw_phasors = []
    differences = []
    raw_fit = raw_difference = None
    for trial in range(trials):
        input_phasor = input_phase_zero_phasor * cmath.exp(1j * rng.uniform(0, math.tau))
        phasor = input_phasor * transfer
        raw_phasors.append(phasor)
        expected, observed = tone_projection(phasor, frequency, sample_hz, config)
        simulated.append(observed)
        differences.append(abs(expected - observed))
        if trial == 0:
            oversample_hz = config["oversample_hz"]
            settle = round(sample_hz)
            acquisition_count = (settle + count) * (oversample_hz // sample_hz)
            high_rate = tone_samples(input_phasor, oversample_hz, frequency, acquisition_count)
            adc = adc_samples(high_rate, oversample_hz, sample_hz, config["front_end_cutoff_hz"])[settle:]
            folded_frequency = abs(math.remainder(frequency, sample_hz))
            if math.remainder(frequency, sample_hz) < 0:
                phasor = phasor.conjugate()
            raw_fit = fit_voltage(adc, sample_hz, folded_frequency, settle)
            raw_difference = abs(raw_fit - phasor)
    if raw_difference > PHASOR_TOLERANCE_V:
        raise ValueError(f"Raw harmonic amplitude fit failed at {frequency:g} Hz")
    return ({
        "component": name, "harmonic_order": order, "tone_hz": frequency,
        "input_peak_uv": abs(input_phase_zero_phasor) * 1e6,
        "predicted_raw_adc_line_peak_uv": abs(adc_phasor) * 1e6,
        "simulated_raw_adc_line_peak_uv": abs(raw_fit) * 1e6,
        "settled_raw_adc_phasor_disagreement_uv": raw_difference * 1e6,
        "front_end_gain_db": 20 * math.log10(abs(transfer)),
        "max_window_model_disagreement_uv": max(differences) * 1e6,
    }, simulated, theoretical_rms**2, theoretical_worst, raw_phasors)


def harmonic_results(metadata, simulated, predicted_power, worst_bound, gain):
    observed_power = mean_power(simulated)
    standard_error = power_standard_error(simulated)
    if abs(observed_power - predicted_power) > max(5 * standard_error, PHASOR_TOLERANCE_V**2):
        raise ValueError(f"Random-phase harmonic prediction disagrees for {metadata['component']}")
    return {
        **metadata,
        "coincident_raw_adc_line_hz": None,
        "predicted_coincident_raw_adc_line_min_peak_uv": None,
        "predicted_coincident_raw_adc_line_max_peak_uv": None,
        "simulated_coincident_raw_adc_line_min_peak_uv": None,
        "simulated_coincident_raw_adc_line_max_peak_uv": None,
        "predicted_calibrated_leakage_rms_uv": math.sqrt(predicted_power) / gain * 1e6,
        "simulated_calibrated_leakage_rms_uv": math.sqrt(observed_power) / gain * 1e6,
        "simulated_calibrated_power_se_uv2": standard_error / gain**2 * 1e12,
        "predicted_calibrated_worst_bound_uv": worst_bound / gain * 1e6,
        "simulated_calibrated_max_leakage_uv": max(map(abs, simulated)) / gain * 1e6,
        "status": "PASS",
    }


def harmonic_checks(config, settings):
    reference_hz = config["probe_hz"]
    current = config["probe_current_peak_a"]
    gain = abs(frontend(reference_hz, config))
    hum_v = config["synthetic"]["hum_peak_v"]
    trials = settings["random_phase_trials"]
    seed = config["seed"] + settings["seed_offset"]
    rng = random.Random(seed)
    rows = []
    for fundamental in settings["mains_fundamentals_hz"]:
        for drift in settings["mains_drift_hz"]:
            metadata = {
                "stage_task": "5.2", "evidence": "synthetic_random_phase_and_analytical_prediction",
                "probe_hz": reference_hz, "window_samples": config["average_samples"],
                "mains_family_hz": fundamental, "fundamental_drift_hz": drift,
                "mains_fundamental_hz": fundamental + drift, "random_phase_trials": trials,
                "seed": seed, "phase_model": "independent_uniform_per_line_and_trial",
            }
            cases = [("mains", order, (fundamental + drift) * order, hum_v * ratio)
                     for order, ratio in enumerate(settings["mains_peak_ratios"], start=1)]
            for order, ratio in enumerate(settings["probe_current_peak_ratios"], start=2):
                frequency = reference_hz * order
                path = circuit_impedances(config, frequency)[1]
                cases.append(("probe_current", order, frequency, current * ratio * path))

            total = [0j] * trials
            total_power = total_bound = max_disagreement = 0.0
            raw_by_frequency = {}
            for name, order, frequency, phasor in cases:
                component, observed, power, bound, raw_phasors = harmonic_component(
                    name, order, frequency, phasor, config, rng, trials,
                )
                rows.append(harmonic_results({**metadata, **component}, observed, power, bound, gain))
                total = [a + b for a, b in zip(total, observed)]
                total_power += power
                total_bound += bound
                max_disagreement += component["max_window_model_disagreement_uv"]
                raw_by_frequency.setdefault(frequency, []).append(raw_phasors)
            summary = {
                "component": "all_lines", "harmonic_order": None, "tone_hz": None,
                "input_peak_uv": None, "predicted_raw_adc_line_peak_uv": None,
                "simulated_raw_adc_line_peak_uv": None, "front_end_gain_db": None,
                "settled_raw_adc_phasor_disagreement_uv": None,
                "max_window_model_disagreement_uv": max_disagreement,
            }
            combined = harmonic_results({**metadata, **summary}, total, total_power, total_bound, gain)
            for frequency, line_contributions in raw_by_frequency.items():
                if len(line_contributions) < 2:
                    continue
                peaks = [abs(value[0]) for value in line_contributions]
                observed = [abs(sum(lines)) for lines in zip(*line_contributions)]
                combined.update({
                    "coincident_raw_adc_line_hz": frequency,
                    "predicted_coincident_raw_adc_line_min_peak_uv": max(0, 2 * max(peaks) - sum(peaks)) * 1e6,
                    "predicted_coincident_raw_adc_line_max_peak_uv": sum(peaks) * 1e6,
                    "simulated_coincident_raw_adc_line_min_peak_uv": min(observed) * 1e6,
                    "simulated_coincident_raw_adc_line_max_peak_uv": max(observed) * 1e6,
                })
            rows.append(combined)
    return rows


def flicker_waveform(spectral_sd, rng):
    """Generate a real zero-ensemble-mean Gaussian record with the target one-sided PSD."""
    count = 2 * (len(spectral_sd) - 1)
    coefficients = [0j] * count
    for index, scale in enumerate(spectral_sd):
        if index in (0, count // 2):
            coefficients[index] = complex(rng.gauss(0, scale) / math.sqrt(2))
        else:
            line = complex(rng.gauss(0, scale), rng.gauss(0, scale)) / 2
            coefficients[index], coefficients[-index] = line, line.conjugate()
    return [value.real for value in fft(coefficients, inverse=True)]


def flicker_checks(config, settings):
    sample_hz, input_hz = config["sample_hz"], config["oversample_hz"]
    count, window_count = settings["synthesized_grid_samples"], config["average_samples"]
    corner, floor = settings["corner_hz"], settings["regularization_hz"]
    density = amplifier_density_v_per_sqrt_hz(config)
    seed = config["seed"] + settings["seed_offset"]
    rng = random.Random(seed)
    white_sd = white_input_sample_sd(density, input_hz)
    spacing = input_hz / count
    settle = round(settings["settling_seconds"] * sample_hz)
    spectral_sd = [count * density * math.sqrt(spacing * corner / max(index * spacing, floor))
                   for index in range(count // 2 + 1)]
    frequencies = settings["probe_frequencies_hz"]
    predicted = {
        frequency: tuple(input_noise_powers(
            lambda hz, fcorner=fcorner: density**2 * (1 + fcorner / max(hz, floor)),
            config, frequency, (0, floor, input_hz / 2), settings["integration_step_hz"],
        )[1] for fcorner in (0, corner))
        for frequency in frequencies
    }
    record_powers = {frequency: ([], []) for frequency in frequencies}
    for _ in range(settings["independent_records"]):
        # Draw the time-domain white and frequency-domain flicker components independently.
        white = [rng.gauss(0, white_sd) for _ in range(count)]
        flicker = flicker_waveform(spectral_sd, rng)
        adc_white = adc_samples(white, input_hz, sample_hz, config["front_end_cutoff_hz"])
        adc_flicker = adc_samples(flicker, input_hz, sample_hz, config["front_end_cutoff_hz"])
        starts = range(settle, len(adc_white) - window_count + 1, window_count)
        for frequency in frequencies:
            white_windows = [lock_in_voltage(adc_white[i:i + window_count], sample_hz, frequency, i)
                             for i in starts]
            flicker_windows = [lock_in_voltage(adc_flicker[i:i + window_count], sample_hz, frequency, i)
                               for i in starts]
            white_powers, mixed_powers = record_powers[frequency]
            white_powers.append(mean_power(white_windows))
            mixed_powers.append(mean_power(a + b for a, b in zip(white_windows, flicker_windows)))

    rows = []
    for frequency in frequencies:
        gain = abs(frontend(frequency, config))
        benchmark = config["probe_current_peak_a"] * abs(circuit_impedances(config, frequency)[1])
        observed_white = statistics.mean(record_powers[frequency][0])
        predicted_white = predicted[frequency][0]
        for condition, fcorner, expected_power, powers in zip(
            ("white_only", "white_plus_flicker"), (0, corner),
            predicted[frequency], record_powers[frequency],
        ):
            observed_power = statistics.mean(powers)
            standard_error = statistics.stdev(powers) / math.sqrt(len(powers))
            standard_errors = (observed_power - expected_power) / standard_error
            if abs(standard_errors) > 5:
                raise ValueError(f"Flicker simulation diverged from the PSD prediction at {frequency:g} Hz")
            rows.append({
                "stage_task": "5.3", "evidence": "isolated_amplifier_simulation_and_psd_prediction",
                "condition": condition, "probe_hz": frequency, "window_samples": window_count,
                "input_white_density_nv_per_sqrt_hz": density * 1e9,
                "input_corner_hz": fcorner, "input_regularization_hz": floor,
                "predicted_input_psd_ratio_at_probe": 1 + fcorner / max(frequency, floor),
                "predicted_input_psd_delta_at_probe_db": 10 * math.log10(1 + fcorner / max(frequency, floor)),
                "predicted_adc_domain_complex_rms_uv": math.sqrt(expected_power) * 1e6,
                "simulated_adc_domain_complex_rms_uv": math.sqrt(observed_power) * 1e6,
                "simulated_adc_domain_power_se_uv2": standard_error * 1e12,
                "simulated_minus_predicted_power_in_standard_errors": standard_errors,
                "predicted_window_power_ratio_vs_white": expected_power / predicted_white,
                "simulated_window_power_ratio_vs_white": observed_power / observed_white,
                "simulated_calibrated_complex_error_pct": 100 * math.sqrt(observed_power) / (gain * benchmark),
                "independent_records": len(powers), "windows_per_record": len(starts),
                "synthesis_fft_samples": count, "synthesis_spacing_hz": spacing, "seed": seed,
                "status": "PASS",
            })
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--settings", type=Path, default=SETTINGS)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--figure-dir", type=Path, default=ROOT / "figures")
    args = parser.parse_args()
    config, settings = load_config(args.config), load_config(args.settings)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, run in (("clock", clock_checks), ("harmonics", harmonic_checks), ("flicker", flicker_checks)):
        rows = run(config, settings[name])
        for row in rows:
            row.update(settings_id=settings["settings_id"], baseline_settings_id=args.config.stem)
        path = args.output_dir / f"stage5_{name}.csv"
        write_table(path, rows)
        print(f"PASS {len(rows)} checks in {path.name}", flush=True)
    generate(args.output_dir, args.figure_dir)


if __name__ == "__main__":
    main()
