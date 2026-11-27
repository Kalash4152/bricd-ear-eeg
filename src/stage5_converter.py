"""Quantify conditional current limits and EEG errors in the ideal ADC model."""

import argparse
import cmath
import csv
import math
from pathlib import Path

from src.acquisition import front_end_response
from src.adc import IdealADC
from src.drawback_preflight import read_release_window
from src.impedance import (DEFAULT_CONFIG, ROOT, circuit_impedances, fit_voltage, load_config,
                           lock_in_voltage, tone_samples, wrapped_phase_error_degrees)
from src.recording_checks import write_table


def rms(samples):
    return math.sqrt(math.fsum(value**2 for value in samples) / len(samples))


def acquire_case(background_v, probe, adc, rate, frequency, window):
    """Digitize the total once, then estimate and remove the probe in coherent blocks."""
    if not background_v or len(background_v) % window:
        raise ValueError("Converter cases require complete, nonempty windows")
    n = len(background_v)
    probe_samples = tone_samples(probe, rate, frequency, n)
    inputs = [background + signal for background, signal in zip(background_v, probe_samples)]
    converted = [adc.convert(value) for value in inputs]
    codes, outputs, flags = zip(*converted)
    clipped = [max(-adc.full_scale_peak_v, min(adc.full_scale_peak_v, sample)) for sample in inputs]
    quantization = [quantized - limited for quantized, limited in zip(outputs, clipped)]
    if max(map(abs, quantization)) > adc.step_v / 2 + math.ulp(adc.full_scale_peak_v):
        raise RuntimeError("Ideal ADC exceeded its half-LSB limit after rail clipping")
    expected_flags = [int(value > adc.full_scale_peak_v) - int(value < -adc.full_scale_peak_v) for value in inputs]
    if tuple(expected_flags) != flags:
        raise RuntimeError("Rail flags disagree with direct analog input limits")

    estimates, residuals = [], []
    for start in range(0, n, window):
        frame = outputs[start:start + window]
        no_dc = [value - frame[0] for value in frame]
        estimate = lock_in_voltage(no_dc, rate, frequency, start)
        if start == 0:
            fit = fit_voltage(no_dc, rate, frequency, start)
            if abs(estimate - fit) > 1e-12:
                raise RuntimeError("Coherent ADC estimate and independent sine fit disagree")
        reconstructed = tone_samples(estimate, rate, frequency, window, start)
        residuals.extend(value - signal for value, signal in zip(frame, reconstructed))
        estimates.append(estimate)

    errors = [residual - reference for residual, reference in zip(residuals, background_v)]
    mean_error = math.fsum(errors) / n
    paired_off = [adc.convert(value)[1] for value in background_v]
    amplitude_ratio = math.fsum(abs(estimate) for estimate in estimates) / len(estimates) / abs(probe)
    mean_estimate = sum(estimates) / len(estimates)
    return {
        "sample_count": n,
        "windows": len(estimates),
        "adc_bits": adc.bits,
        "adc_lsb_uv": adc.step_v * 1e6,
        "probe_at_adc_peak_uv": abs(probe) * 1e6,
        "clipped_samples": flags.count(-1) + flags.count(1),
        "clipped_pct": (flags.count(-1) + flags.count(1)) * 100 / n,
        "output_codes": len(set(codes)),
        "mean_block_path_magnitude_error_pct": 100 * (amplitude_ratio - 1),
        "mean_path_wrapped_phase_error_deg": wrapped_phase_error_degrees(mean_estimate, probe) if mean_estimate else None,
        "path_complex_rms_error_pct": 100 * math.sqrt(math.fsum(abs(value - probe)**2 for value in estimates) / len(estimates)) / abs(probe),
        "quantization_only_rms_uv": rms(quantization) * 1e6,
        "analog_overrange_rms_uv": rms([value - limited for value, limited in zip(inputs, clipped)]) * 1e6,
        "background_reconstruction_rms_uv": rms(errors) * 1e6,
        "background_reconstruction_ac_rms_uv": rms([value - mean_error for value in errors]) * 1e6,
        "cleanup_difference_from_probe_off_adc_rms_uv": rms([after - off for after, off in zip(residuals, paired_off)]) * 1e6,
    }, residuals


def recorded_backgrounds():
    config = load_config(ROOT / "configs" / "eesm19.json")
    with (ROOT / "results" / "eesm19_segments.csv").open(encoding="utf-8", newline="") as stream:
        rows = {row["participant"]: row for row in csv.DictReader(stream) if row["split"] == "development"}
    if set(rows) != set(config["development"]):
        raise ValueError("Stage 5 needs exactly the configured development subjects")
    return {
        subject: (rows[subject]["segment_id"], read_release_window(ROOT / "data" / "eesm19", rows[subject]))
        for subject in config["development"]
    }


def ceiling_rows(config, converter, backgrounds, impedance, response):
    rail = config["adc"]["full_scale_peak_v"]
    z_adc = abs(impedance * response)
    compliance = converter["source_compliance_peak_v"] / abs(impedance)
    contamination = converter["allowed_raw_probe_peak_v"] / z_adc
    for subject, (segment_id, background) in backgrounds.items():
        lower = min(background)
        upper = max(background)
        headroom = min(rail + lower, rail - upper)
        reserved_headroom = max(0, headroom - converter["other_signal_headroom_reserve_v"])
        headroom_current = reserved_headroom / z_adc
        for classification, limits in converter["iec_patient_auxiliary_current_ua_rms"].items():
            for condition, current_ua_rms in limits.items():
                standard_peak = math.sqrt(2) * current_ua_rms * 1e-6
                limits_peak = {"iec_table_3": standard_peak, "adc_range": headroom_current,
                               "source_compliance": compliance, "raw_probe_contamination": contamination}
                binding = min(limits_peak, key=limits_peak.get)
                yield {
                    "evidence": "conditional_calculation_using_recorded_extrema" if segment_id else "conditional_synthetic_calculation",
                    "participant_or_scenario": subject, "segment_id": segment_id,
                    "classification_scenario": classification, "condition": condition,
                    "probe_hz": config["probe_hz"],
                    "path_magnitude_ohm": abs(impedance), "adc_volts_per_amp": z_adc,
                    "iec_table_3_ua_rms": current_ua_rms,
                    "illustrative_400kohm_voltage_at_table_current_v_rms": current_ua_rms * 0.4,
                    "input_peak_min_v": lower, "input_peak_max_v": upper,
                    "remaining_rail_margin_v": headroom, "other_signal_reserve_v": converter["other_signal_headroom_reserve_v"],
                    "iec_sinusoidal_equivalent_peak_na": standard_peak * 1e9,
                    "headroom_limited_peak_na": headroom_current * 1e9,
                    "source_compliance_limited_peak_na": compliance * 1e9,
                    "raw_probe_limited_peak_na": contamination * 1e9,
                    "conditional_peak_ceiling_na": limits_peak[binding] * 1e9,
                    "limiting_assumption": binding,
                }


def run(config, converter, output_dir, skip_recorded):
    frequency = config["probe_hz"]
    rate = config["sample_hz"]
    window = config["average_samples"]
    current = config["probe_current_peak_a"]
    _, impedance = circuit_impedances(config, frequency)
    response = front_end_response(frequency, config["oversample_hz"], config["front_end_cutoff_hz"])
    probe = current * impedance * response
    adc = IdealADC(**config["adc"])
    tones = converter["synthetic_eeg"]
    simulated_eeg = [0.0] * window
    for tone in tones:
        brain_hz = tone["frequency_hz"]
        brain_response = front_end_response(brain_hz, config["oversample_hz"], config["front_end_cutoff_hz"])
        phasor = brain_response * cmath.rect(tone["input_peak_v"], math.radians(tone["phase_deg"]))
        simulated_eeg = [a + b for a, b in zip(simulated_eeg, tone_samples(phasor, rate, brain_hz, window))]

    backgrounds = {"nominal_synthetic": ("", [config["synthetic"]["offset_v"] + value for value in simulated_eeg])}
    if not skip_recorded:
        backgrounds.update(recorded_backgrounds())
    sweep = []
    for name, (segment_id, background) in backgrounds.items():
        for factor in converter["current_factors"]:
            metrics, _ = acquire_case(background, probe * factor, adc, rate, frequency, window)
            sweep.append({
                "evidence": "recorded_background_with_simulated_probe_and_adc" if segment_id else "simulation",
                "participant_or_scenario": name, "segment_id": segment_id, "probe_hz": frequency,
                "current_factor": factor, "probe_current_peak_na": current * factor * 1e9,
                "probe_current_rms_na": current * factor * 1e9 / math.sqrt(2),
                "required_peak_source_voltage_v": current * factor * abs(impedance),
                "within_assumed_raw_probe_cap": abs(probe * factor) <= converter["allowed_raw_probe_peak_v"],
                **metrics,
            })

    stress = []
    offsets = {f"stress_{offset:g}_v": offset for offset in converter["converter_dc_stress_v"]}
    offsets.update({f"{name}_recorded_mean": math.fsum(background) / len(background)
                    for name, (segment_id, background) in backgrounds.items() if segment_id})
    for bits in converter["converter_bits"]:
        quantizer = IdealADC(adc.full_scale_peak_v, bits)
        ideal_sqnr = 20 * math.log10(abs(probe) * math.sqrt(6) / quantizer.step_v)
        for label, offset in offsets.items():
            background = [offset + value for value in simulated_eeg]
            metrics, residuals = acquire_case(background, probe, quantizer, rate, frequency, window)
            rest = [value - residuals[0] for value in residuals]
            fitted_amplitudes = {
                f"fitted_output_to_original_amplitude_{tone['frequency_hz']:g}hz_pct":
                100 * abs(fit_voltage(rest, rate, tone["frequency_hz"])) /
                abs(fit_voltage(simulated_eeg, rate, tone["frequency_hz"])) for tone in tones
            }
            stress.append({
                "evidence": "simulation_with_recorded_dc_assumption" if label.endswith("recorded_mean") else "simulation_stress",
                "offset_scenario": label, "dc_offset_v": offset, "adc_range_peak_v": adc.full_scale_peak_v,
                "probe_hz": frequency, "sample_hz": rate, "ideal_raw_sine_sqnr_db": ideal_sqnr, **metrics, **fitted_amplitudes,
            })
    at_19 = next(row for row in stress if row["adc_bits"] == 19 and row["dc_offset_v"] == 0)
    saturated = next(row for row in stress if row["adc_bits"] == 19 and row["dc_offset_v"] == 0.205)
    if not (at_19["clipped_pct"] == 0 and saturated["clipped_pct"] == 100
            and saturated["mean_path_wrapped_phase_error_deg"] is None):
        raise RuntimeError("Nominal and fully saturated converter controls did not separate")

    output_dir.mkdir(parents=True, exist_ok=True)
    ceilings = list(ceiling_rows(config, converter, backgrounds, impedance, response))
    write_table(output_dir / "stage5_current_ceilings.csv", ceilings)
    write_table(output_dir / "stage5_current_sweep.csv", sweep)
    write_table(output_dir / "stage5_converter.csv", stress)
    print(f"Current ceiling scenarios: {len(ceilings)}. Current sensitivity cases: {len(sweep)}. ADC stresses: {len(stress)}.")
    print(f"19-bit ideal sine SQNR: {at_19['ideal_raw_sine_sqnr_db']:.3f} dB. Fully saturated control: undefined phase.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--settings", type=Path, default=ROOT / "configs" / "stage5_converter.json")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--skip-recorded", action="store_true")
    args = parser.parse_args()
    run(load_config(args.config), load_config(args.settings), args.output_dir, args.skip_recorded)


if __name__ == "__main__":
    main()
