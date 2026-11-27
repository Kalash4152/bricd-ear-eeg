"""Check pre-Stage-4 noise predictions against independent time-domain evidence."""

import argparse
import csv
import gzip
import math
import statistics
from pathlib import Path

from src.acquisition import front_end_response, low_pass
from src.impedance import DEFAULT_CONFIG, ROOT, circuit_impedances, load_config, lock_in_voltage
from src.noise import (
    amplifier_density_v_per_sqrt_hz,
    complex_noise_power,
    input_noise_powers,
    line_noise_rms_and_worst,
    white_input_sample_sd,
)
from src.recording_checks import write_table


def covariance_check(config):
    """Derive the exact window power from the simulated filter's impulse response."""
    high_rate = config["oversample_hz"]
    sample_hz = config["sample_hz"]
    window = config["average_samples"]
    frequency = config["probe_hz"]
    impulse = low_pass([1.0] + [0.0] * (high_rate - 1), high_rate, config["front_end_cutoff_hz"])
    input_variance = white_input_sample_sd(amplifier_density_v_per_sqrt_hz(config), high_rate)**2
    stride = high_rate // sample_hz
    covariances = [
        input_variance * math.fsum(a * b for a, b in zip(impulse, impulse[lag * stride:]))
        for lag in range(window)
    ]
    weighted_lag_sum = math.fsum(
        (window - lag) * covariances[lag] * math.cos(math.tau * frequency * lag / sample_hz)
        for lag in range(1, window)
    )
    return covariances[0], 4 * (window * covariances[0] + 2 * weighted_lag_sum) / window**2


def saved_noise_check(recording, config):
    """Compare disjoint windows of the saved Stage 3 amplifier component."""
    sample_hz = config["sample_hz"]
    frequency = config["probe_hz"]
    window = config["average_samples"]
    start = sample_hz + window  # Reproduce the audit's 1.2 s start at 500 samples/s.
    with gzip.open(recording, "rt", encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        noise = [float(row["filtered_amplifier_noise_v"]) for row in reader]
    expected_count = round(config["duration_seconds"] * sample_hz)
    if len(noise) != expected_count or not all(math.isfinite(value) for value in noise):
        raise ValueError("Unexpected noise record length or nonfinite samples")
    powers = [
        abs(lock_in_voltage(noise[i:i + window], sample_hz, frequency, i))**2
        for i in range(start, len(noise) - window + 1, window)
    ]
    if len(powers) < 2:
        raise ValueError("At least two settled, disjoint noise windows are required")
    error_power = statistics.mean(powers)
    power_se = statistics.stdev(powers) / math.sqrt(len(powers))
    sample_power = math.fsum(value**2 for value in noise[start:]) / (len(noise) - start)
    return sample_power, error_power, power_se, len(powers), start


def checks(config, recording):
    probe_hz = config["probe_hz"]
    sample_hz = config["sample_hz"]
    high_rate = config["oversample_hz"]
    cutoff = config["front_end_cutoff_hz"]
    window = config["average_samples"]
    settings = config["synthetic"]
    path = circuit_impedances(config, probe_hz)[1]
    probe_v = config["probe_current_peak_a"] * abs(path)
    gain = abs(front_end_response(probe_hz, high_rate, cutoff))
    common = {"probe_hz": probe_hz, "sample_hz": sample_hz, "window_samples": window,
              "oversample_hz": high_rate, "cutoff_hz": cutoff, "benchmark_probe_peak_v": probe_v}

    def entry(source, method, evidence, sample_power, error_power, calibration=1.0,
              worst_v=None, power_se=None, count=None, start=None, seed=None):
        rms = math.sqrt(error_power)
        return {
            **common,
            "source": source,
            "method": method,
            "evidence": evidence,
            "sample_rms_v": math.sqrt(sample_power) if sample_power is not None else None,
            "complex_rms_v": rms,
            "complex_power_v2": error_power,
            "complex_power_standard_error_v2": power_se,
            "relative_complex_rms_pct": 100 * rms / (calibration * probe_v),
            "worst_phase_complex_v": worst_v,
            "relative_worst_phase_complex_pct": 100 * worst_v / (calibration * probe_v) if worst_v is not None else None,
            "front_end_gain_used_for_relative_error_v_per_v": calibration,
            "windows": count,
            "first_sample": start,
            "seed": seed,
        }

    ideal_sample_variance = settings["ideal_white_sample_sd_v"]**2
    ideal_error_power = 4 * ideal_sample_variance / window
    ideal_grid_power = complex_noise_power(
        lambda _: ideal_sample_variance / sample_hz, sample_hz, probe_hz, window,
        (-sample_hz / 2, sample_hz / 2),
    )
    if not math.isclose(ideal_grid_power, ideal_error_power, rel_tol=1e-9):
        raise ValueError("Numerical PSD integral failed the ideal-white scale check")

    density = amplifier_density_v_per_sqrt_hz(config)
    amp_psd = lambda _: density**2
    input_band = (0, high_rate / 2)
    amp_sample, amp_complex = input_noise_powers(amp_psd, config, probe_hz, input_band)
    fine_sample, fine_complex = input_noise_powers(amp_psd, config, probe_hz, input_band, 0.05)
    covariance_sample, covariance_complex = covariance_check(config)
    for name, predicted, fine, covariance in (
        ("ADC variance", amp_sample, fine_sample, covariance_sample),
        ("lock-in error power", amp_complex, fine_complex, covariance_complex),
    ):
        if not all(math.isclose(predicted, other, rel_tol=1e-8) for other in (fine, covariance)):
            raise ValueError(f"PSD integration and independent covariance disagree for {name}")

    observed_sample, observed_complex, power_se, count, start = saved_noise_check(recording, config)
    if abs(observed_complex - amp_complex) > 4 * power_se:
        raise ValueError("Saved amplifier-noise waveform disagrees statistically with the PSD prediction")

    low, high = settings["eeg_1_over_f_band_hz"]
    eeg_scale = settings["eeg_1_over_f_input_rms_v"]**2 / math.log(high / low)
    eeg_sample, eeg_complex = input_noise_powers(lambda frequency: eeg_scale / frequency,
                                               config, probe_hz, (low, high), 0.025)
    hum_rms, hum_worst = line_noise_rms_and_worst(settings["hum_peak_v"], settings["hum_hz"], config, probe_hz)

    return [
        entry("ideal_white_at_adc", "independent_samples_bound", "idealised_analytical_bound",
              ideal_sample_variance, ideal_error_power),
        entry("amplifier", "filtered_aliased_psd_integral", "analytical_prediction", amp_sample, amp_complex, gain),
        entry("amplifier", "impulse_response_covariance", "independent_analytical_check",
              covariance_sample, covariance_complex, gain),
        entry("amplifier", "saved_disjoint_lock_in_windows", "simulation_check",
              observed_sample, observed_complex, gain, power_se=power_se, count=count, start=start, seed=config["seed"]),
        entry("illustrative_1_over_f_eeg", "filtered_aliased_psd_integral", "analytical_prediction",
              eeg_sample, eeg_complex, gain),
        entry("hum", "filtered_random_phase_psd_lines", "analytical_prediction",
              None, hum_rms**2, gain, worst_v=hum_worst),
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--recording", type=Path, default=ROOT / "results" / "synthetic_30s.csv.gz")
    args = parser.parse_args()
    rows = checks(load_config(args.config), args.recording)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_table(args.output_dir / "noise_model_check.csv", rows)
    for row in rows:
        print(f"{row['source']} / {row['method']}: {row['complex_rms_v'] * 1e6:.6f} uV RMS"
              f" ({row['relative_complex_rms_pct']:.4f}%)")
    print("PASS: PSD integration, grid convergence, independent covariance and seeded waveform agree.")


if __name__ == "__main__":
    main()
