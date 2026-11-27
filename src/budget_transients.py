"""Separate contact-step delay and EEG subtraction loss from stationary noise."""

import cmath
import math
import statistics

from src.acquisition import adc_samples, front_end_response
from src.adc import IdealADC
from src.impedance import (
    circuit_impedances,
    contact_impedance,
    fit_voltage,
    lock_in_voltage,
    tone_samples,
)
from src.noise import boxcar_amplitude


def trailing_lock_in(samples, rate, frequency, window):
    """Return peak phasors indexed by the end sample of each complete window."""
    references = [cmath.exp(-1j * math.tau * frequency * n / rate) for n in range(len(samples))]
    mixed = [voltage * reference for voltage, reference in zip(samples, references)]
    running = sum(mixed[:window])
    estimates = [2 * running / window]
    for added, removed in zip(mixed[window:], mixed):
        running += added - removed
        estimates.append(2 * running / window)
    for end in (window - 1, len(samples) - 1):
        start = end - window + 1
        direct = lock_in_voltage(samples[start:end + 1], rate, frequency, start)
        if abs(estimates[start] - direct) > 1e-12:
            raise RuntimeError("Rolling and direct coherent lock-in disagree")
    return estimates


def motion_rows(config, budget, cross_check_probe=None):
    rate, grid = config["sample_hz"], config["oversample_hz"]
    benchmark_frequency = config["probe_hz"]
    frequency = cross_check_probe if cross_check_probe is not None else benchmark_frequency
    window = config["average_samples"]
    cutoff, current = config["front_end_cutoff_hz"], config["probe_current_peak_a"]
    fixed_return = config["return_ohm"]
    time_step = budget["step_time_seconds"]
    duration = budget["record_seconds"]
    if not budget["settling_seconds"] < time_step < duration:
        raise ValueError("The simulated contact step must lie inside the settled record")
    grid_count = round(duration * grid)
    adc_step = round(time_step * rate)
    grid_step = round(time_step * grid)
    if time_step != adc_step / rate or time_step != grid_step / grid:
        raise ValueError("The contact step must align with both simulation and ADC sample clocks")

    benchmark_peak = current * abs(circuit_impedances(config, benchmark_frequency)[1])
    initial = current * circuit_impedances(config, frequency)[1]
    new_contact = dict(config["contact"], parallel_ohm=budget["step_parallel_ohm"])
    final = current * (contact_impedance(frequency, **new_contact) + fixed_return)
    transition = final - initial
    if not transition:
        raise ValueError("The final impedance must differ from the initial value")
    response = front_end_response(frequency, grid, cutoff)
    steady = tone_samples(initial, grid, frequency, grid_count)
    stepped = steady[:grid_step] + tone_samples(final, grid, frequency, grid_count - grid_step, grid_step)

    # Preserve the parallel capacitor voltage at the instant resistance changes.
    # The difference between the two periodic solutions then decays at the new RC time constant.
    transient_start = (-transition * cmath.exp(1j * math.tau * frequency * time_step)).real
    time_constant = new_contact["parallel_ohm"] * new_contact["capacitance_f"]
    for index in range(grid_step, grid_count):
        stepped[index] += transient_start * math.exp(-(index - grid_step) / (grid * time_constant))
    pulse_sd = budget["movement_pulse_sd_seconds"]
    movement = [
        config["synthetic"]["movement_peak_v"] * math.exp(-0.5 * ((index / grid - time_step) / pulse_sd)**2)
        for index in range(grid_count)
    ]
    baseline_adc = adc_samples(steady, grid, rate, cutoff)
    stepped_adc = adc_samples(stepped, grid, rate, cutoff)
    movement_adc = adc_samples(movement, grid, rate, cutoff)
    converter = IdealADC(**config["adc"])
    offset = config["synthetic"]["offset_v"]
    cases = (
        ("movement_voltage_only", baseline_adc, True, initial),
        ("true_contact_step_only", stepped_adc, False, final),
        ("movement_voltage_and_contact_step", stepped_adc, True, final),
    )
    output = []
    for name, probe, pulse_on, post_step in cases:
        waveform = [value + offset + (pulse if pulse_on else 0) for value, pulse in zip(probe, movement_adc)]
        converted = [converter.convert(value) for value in waveform]
        iq = trailing_lock_in([sample[1] for sample in converted], rate, frequency, window)
        indices = range(max(round(budget["settling_seconds"] * rate), window - 1), len(waveform))
        estimates = [iq[index - window + 1] / response for index in indices]
        errors = [
            abs(estimate - (initial if index < adc_step else post_step))
            for index, estimate in zip(indices, estimates)
        ]
        scoring_span = budget["motion_scoring_half_width_seconds"] * rate
        local_errors = [error for index, error in zip(indices, errors) if abs(index - adc_step) < scoring_span]
        rise = (None, None, None)
        settling = None
        if post_step != initial:
            progress = [((estimate - initial) / transition).real for estimate in estimates]
            rise = tuple(next((
                1e3 * (index - adc_step) / rate
                for index, level in zip(indices, progress) if index >= adc_step and level >= fraction
            ), None) for fraction in (0.1, 0.5, 0.9))
            last_outside = max(index for index, error in zip(indices, errors)
                               if index >= adc_step and error > 0.05 * abs(transition))
            settling = 1e3 * (last_outside + 1 - adc_step) / rate if last_outside + 1 < len(waveform) else None
            # A half-LSB error per sample can bound the reconstructed phasor only
            # to one LSB after I/Q's factor of two, before calibration.
            if rise[1] is None or abs(estimates[-1] - final) > converter.step_v / abs(response) + 1e-12:
                raise RuntimeError("The contact tracker did not converge to the steady-state step target")
        event_rms = math.sqrt(statistics.fmean(error**2 for error in local_errors))
        output.append({
            "source": name,
            "evidence": "simulation",
            "evidence_role": "same_motion_cross_check" if cross_check_probe is not None else "benchmark",
            "benchmark_probe_hz": benchmark_frequency,
            "benchmark_input_probe_peak_v": benchmark_peak,
            "probe_hz": frequency,
            "adc_sample_hz": rate,
            "window_samples": window,
            "timestamp": "trailing_window_end",
            "contact_step_or_movement_time_s": time_step,
            "initial_parallel_ohm": config["contact"]["parallel_ohm"],
            "final_parallel_ohm": new_contact["parallel_ohm"] if post_step != initial else config["contact"]["parallel_ohm"],
            "initial_phasor_peak_uv": abs(initial) * 1e6,
            "final_phasor_peak_uv": abs(post_step) * 1e6,
            "complex_step_size_uv": abs(post_step - initial) * 1e6,
            "movement_input_peak_uv": config["synthetic"]["movement_peak_v"] * 1e6 if pulse_on else 0,
            "movement_pulse_sd_s": pulse_sd if pulse_on else None,
            "record_scored_windows": len(errors),
            "event_scored_windows": len(local_errors),
            "event_half_width_s": budget["motion_scoring_half_width_seconds"],
            "full_record_complex_rms_uv": math.sqrt(statistics.fmean(error**2 for error in errors)) * 1e6,
            "event_complex_rms_uv": event_rms * 1e6,
            "event_relative_rms_pct": 100 * event_rms / benchmark_peak,
            "event_rms_relative_to_test_probe_pct": 100 * event_rms / abs(initial),
            "observed_maximum_window_error_uv": max(errors) * 1e6,
            "observed_maximum_window_error_pct": 100 * max(errors) / benchmark_peak,
            "last_complex_error_uv": errors[-1] * 1e6,
            "crossing_10_pct_ms": rise[0],
            "crossing_50_pct_ms": rise[1],
            "crossing_90_pct_ms": rise[2],
            "settling_within_5_pct_ms": settling,
            "clipped_samples": sum(item[2] != 0 for item in converted),
        })
    return output


def preservation_rows(config, budget):
    rate, grid = config["sample_hz"], config["oversample_hz"]
    probe, window = config["probe_hz"], config["average_samples"]
    cutoff, current = config["front_end_cutoff_hz"], config["probe_current_peak_a"]
    peak = config["synthetic"]["coincident_brain_peak_v"]
    count = round(rate * budget["preservation_duration_seconds"])
    start = rate
    total_count = start + count
    if start < window - 1:
        raise ValueError("Preservation check must begin after a complete lock-in window")
    response = front_end_response(probe, grid, cutoff)
    probe_phasor = current * circuit_impedances(config, probe)[1] * response
    probe_samples = tone_samples(probe_phasor, rate, probe, total_count)
    carrier = [cmath.exp(1j * math.tau * probe * n / rate) for n in range(start, total_count)]

    def subtract(samples):
        estimates = trailing_lock_in(samples, rate, probe, window)[start - window + 1:]
        return [sample - (phasor * ref).real for sample, phasor, ref in zip(samples[start:], estimates, carrier)]

    def smoother(frequency):
        folded = math.remainder(frequency, rate)
        return boxcar_amplitude(folded, rate, window) * cmath.exp(-1j * math.pi * (window - 1) * folded / rate)

    probe_residual = math.sqrt(statistics.fmean(value**2 for value in subtract(probe_samples)))
    output = []
    for delta in budget["preservation_relative_tone_hz"]:
        frequency = probe + delta
        transfer = 1 - smoother(frequency - probe) - smoother(frequency + probe)
        for phase in budget["preservation_input_phase_deg"]:
            eeg_phasor = cmath.rect(peak, math.radians(phase)) * front_end_response(frequency, grid, cutoff)
            eeg = tone_samples(eeg_phasor, rate, frequency, total_count)
            before = eeg[start:]
            after = subtract([a + b for a, b in zip(eeg, probe_samples)])
            fitted_in = fit_voltage(before, rate, frequency, start)
            fitted_out = fit_voltage(after, rate, frequency, start)
            relative_amplitude = abs(fitted_out) / abs(fitted_in)
            waveform_error = math.sqrt(statistics.fmean((a - b)**2 for a, b in zip(before, after)))
            if abs(fitted_out / fitted_in - transfer) > 1e-8:
                raise RuntimeError("EEG subtraction differs from the predicted complex response")
            output.append({
                "evidence": "simulation_with_analytical_prediction",
                "probe_hz": probe,
                "eeg_tone_hz": frequency,
                "eeg_input_phase_deg": phase,
                "adc_sample_hz": rate,
                "window_samples": window,
                "evaluated_samples": count,
                "adc_is_ideal_continuous_in_this_test": True,
                "original_adc_eeg_peak_uv": abs(fitted_in) * 1e6,
                "corrected_adc_eeg_peak_uv": abs(fitted_out) * 1e6,
                "predicted_retained_amplitude_pct": 100 * abs(transfer),
                "observed_retained_amplitude_pct": 100 * relative_amplitude,
                "waveform_distortion_rms_uv": waveform_error * 1e6,
                "probe_only_post_subtraction_rms_uv": probe_residual * 1e6,
            })
    return output
