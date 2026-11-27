"""Measure how energy above the ADC Nyquist frequency leaks into the probe bin."""

import argparse
import cmath
import csv
import math
import random
from pathlib import Path

from .acquisition import adc_samples, front_end_response
from .impedance import (
    DEFAULT_CONFIG,
    ROOT,
    fit_voltage,
    load_config,
    lock_in_voltage,
    phase_degrees,
    tone_samples,
)


def signed_alias_bin(input_bin, window_samples):
    """Fold an input DFT bin into the signed ADC frequency interval."""
    return (input_bin + window_samples // 2) % window_samples - window_samples // 2


def predicted_adc(tone_phasors, bin_hz, window_samples, oversample_hz, cutoff_hz):
    """Fold complex tones and predict coherent leakage and time-domain RMS."""
    folded = {}
    for input_bin, phasor in tone_phasors.items():
        if cutoff_hz is not None:
            frequency_hz = input_bin * bin_hz
            gain = front_end_response(frequency_hz, oversample_hz, cutoff_hz)
            prewarped_ratio = math.tan(math.pi * frequency_hz / oversample_hz) / math.tan(
                math.pi * cutoff_hz / oversample_hz
            )
            expected_gain_magnitude = 1 / math.sqrt(1 + prewarped_ratio**8)
            if not math.isclose(abs(gain), expected_gain_magnitude, rel_tol=1e-8):
                raise AssertionError(f"Butterworth gain mismatch at {frequency_hz:g} Hz")
            phasor *= gain
        signed_bin = signed_alias_bin(input_bin, window_samples)
        if signed_bin < 0:
            phasor = phasor.conjugate()
        folded_bin = abs(signed_bin)
        folded[folded_bin] = folded.get(folded_bin, 0j) + phasor

    # DC and Nyquist are real at ADC sample times. Other bins each have two sides.
    mean_square = math.fsum(
        phasor.real**2 if index == 0 or 2 * index == window_samples else abs(phasor)**2 / 2
        for index, phasor in folded.items()
    )
    return folded, math.sqrt(mean_square)


def synthesize(tone_phasors, bin_hz, oversample_hz, sample_count):
    """Generate the high-rate waveform before filtering and decimating."""
    samples = [0.0] * sample_count
    for input_bin, phasor in tone_phasors.items():
        tone = tone_samples(phasor, oversample_hz, input_bin * bin_hz, sample_count)
        for index, voltage in enumerate(tone):
            samples[index] += voltage
    return samples


def run(config_path, output_dir):
    config_path = Path(config_path)
    config = load_config(config_path)
    sample_hz = config["sample_hz"]
    oversample_hz = config["oversample_hz"]
    cutoff_hz = config["front_end_cutoff_hz"]
    probe_hz = config["probe_hz"]
    window_samples = config["average_samples"]
    bin_hz = sample_hz / window_samples
    probe_bin = round(probe_hz / bin_hz)
    if not 0 < probe_bin < window_samples / 2 or not math.isclose(probe_hz, probe_bin * bin_hz):
        raise ValueError("The alias test requires the probe to be a coherent ADC bin below Nyquist.")

    lower_tone_bin = window_samples - probe_bin
    upper_tone_bin = window_samples + probe_bin
    low_bin = math.ceil(11 * window_samples / 20)
    high_bin = math.floor(min(12 * window_samples / 5, 9 * oversample_hz * window_samples / (20 * sample_hz)))
    if upper_tone_bin * bin_hz >= oversample_hz / 2 or high_bin < low_bin:
        raise ValueError("The high-rate grid must resolve the alias tones and broadband stress.")

    seed = config["seed"]
    rng = random.Random(seed)
    band_bin_count = high_bin - low_bin + 1
    tone_peak_v = config["synthetic"]["alias_tone_peak_v"]
    band_tone_peak_v = config["synthetic"]["alias_multisine_rms_v"] * math.sqrt(2 / band_bin_count)
    scenarios = {
        "tone_below_first_adc_image": {
            lower_tone_bin: cmath.rect(tone_peak_v, math.radians(25)),
        },
        "tone_above_first_adc_image": {
            upper_tone_bin: cmath.rect(tone_peak_v, math.radians(-35)),
        },
        # Random phases form a synthetic high-band stress with an exact input RMS.
        "broadband_muscle_like_stress": {
            index: cmath.rect(band_tone_peak_v, rng.uniform(0, math.tau))
            for index in range(low_bin, high_bin + 1)
        },
    }

    # Begin on an integer number of coherent windows after the filter settles.
    warmup_samples = max(1, math.ceil(sample_hz / window_samples)) * window_samples
    decimation = round(oversample_hz / sample_hz)
    if oversample_hz != decimation * sample_hz:
        raise ValueError("The high-rate sample frequency must be an integer multiple of the ADC rate.")
    acquisition_samples = (warmup_samples + window_samples) * decimation
    rows = []

    for scenario, tone_phasors in scenarios.items():
        high_rate = synthesize(tone_phasors, bin_hz, oversample_hz, acquisition_samples)
        tone_bins = sorted(tone_phasors)
        aliases_at_probe = [
            signed_alias_bin(index, window_samples) * bin_hz
            for index in tone_bins
            if abs(signed_alias_bin(index, window_samples)) == probe_bin
        ]
        predicted_bypass_peak = measured_bypass_peak = 0.0
        for mode, filter_cutoff in (("bypass", None), ("butterworth_order_4", cutoff_hz)):
            folded, predicted_rms = predicted_adc(
                tone_phasors, bin_hz, window_samples, oversample_hz, filter_cutoff
            )
            expected_probe = folded.get(probe_bin, 0j)
            adc = adc_samples(high_rate, oversample_hz, sample_hz, filter_cutoff)
            settled = adc[warmup_samples:]
            if len(settled) != window_samples:
                raise AssertionError(f"Expected {window_samples} ADC samples, got {len(settled)}")
            demod_probe = lock_in_voltage(settled, sample_hz, probe_hz, start_sample=warmup_samples)
            fitted_probe = fit_voltage(settled, sample_hz, probe_hz, start_sample=warmup_samples)
            observed_rms = math.sqrt(math.fsum(value * value for value in settled) / window_samples)
            if mode == "bypass":
                predicted_bypass_peak = abs(expected_probe)
                measured_bypass_peak = abs(demod_probe)
            expected_attenuation_db = None
            observed_attenuation_db = None
            if predicted_bypass_peak > 0 and abs(expected_probe) > 0:
                expected_attenuation_db = 20 * math.log10(abs(expected_probe) / predicted_bypass_peak)
            if measured_bypass_peak > 0 and abs(demod_probe) > 0:
                observed_attenuation_db = 20 * math.log10(abs(demod_probe) / measured_bypass_peak)
            phasor_error = abs(demod_probe - expected_probe)
            fit_error = abs(demod_probe - fitted_probe)
            rms_error = abs(observed_rms - predicted_rms)
            tolerance_v = 1e-9
            passed = max(phasor_error, rms_error, fit_error) < tolerance_v
            rows.append({
                "evidence": "simulation_with_analytical_prediction",
                "settings_id": config_path.stem,
                "scenario": scenario,
                "seed": seed,
                "mode": mode,
                "oversample_hz": oversample_hz,
                "adc_hz": sample_hz,
                "cutoff_hz": filter_cutoff,
                "probe_hz": probe_hz,
                "analysis_samples": window_samples,
                "analysis_start_sample": warmup_samples,
                "input_low_hz": tone_bins[0] * bin_hz,
                "input_high_hz": tone_bins[-1] * bin_hz,
                "input_tone_count": len(tone_bins),
                "input_spacing_hz": bin_hz if len(tone_bins) > 1 else None,
                "input_tone_phase_deg": phase_degrees(tone_phasors[tone_bins[0]])
                if len(tone_bins) == 1 else None,
                "input_rms_uv": 1e6 * math.sqrt(math.fsum(abs(p)**2 / 2 for p in tone_phasors.values())),
                "signed_aliases_at_probe_hz": " ".join(f"{alias:g}" for alias in aliases_at_probe),
                "predicted_probe_real_uv": 1e6 * expected_probe.real,
                "predicted_probe_imag_uv": 1e6 * expected_probe.imag,
                "predicted_probe_peak_uv": 1e6 * abs(expected_probe),
                "predicted_probe_phase_deg": phase_degrees(expected_probe),
                "demodulated_probe_real_uv": 1e6 * demod_probe.real,
                "demodulated_probe_imag_uv": 1e6 * demod_probe.imag,
                "demodulated_probe_peak_uv": 1e6 * abs(demod_probe),
                "demodulated_probe_phase_deg": phase_degrees(demod_probe),
                "fitted_probe_real_uv": 1e6 * fitted_probe.real,
                "fitted_probe_imag_uv": 1e6 * fitted_probe.imag,
                "fitted_probe_peak_uv": 1e6 * abs(fitted_probe),
                "fitted_probe_phase_deg": phase_degrees(fitted_probe),
                "predicted_probe_attenuation_db": expected_attenuation_db,
                "measured_probe_attenuation_db": observed_attenuation_db,
                "predicted_adc_rms_uv": 1e6 * predicted_rms,
                "observed_adc_rms_uv": 1e6 * observed_rms,
                "probe_complex_error_uv": 1e6 * phasor_error,
                "probe_fit_agreement_uv": 1e6 * fit_error,
                "adc_rms_error_uv": 1e6 * rms_error,
                "absolute_tolerance_uv": 1e6 * tolerance_v,
                "status": "PASS" if passed else "FAIL",
            })

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "alias_stress.csv"
    with output_path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for row in rows:
        print(
            f"{row['status']} {row['scenario']} {row['mode']}: "
            f"{row['demodulated_probe_peak_uv']:.6f} uV peak at the probe, "
            f"{row['observed_adc_rms_uv']:.6f} uV ADC RMS"
        )
    print(output_path)
    if any(row["status"] == "FAIL" for row in rows):
        raise SystemExit("Alias stress results exceed the analytical prediction tolerance.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    run(args.config, args.output_dir)


if __name__ == "__main__":
    main()
