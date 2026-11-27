"""Synthetic EEG loss, motion residue and cleanup comparisons at 25 and 90 Hz."""

import argparse
import cmath
import math
import statistics
from collections import defaultdict
from pathlib import Path

from .acquisition import adc_samples, front_end_response
from .budget_transients import trailing_lock_in
from .eesm19_frequency import bands_from_psd, periodogram
from .impedance import DEFAULT_CONFIG, ROOT, circuit_impedances, fit_voltage, load_config, tone_samples
from .recording_checks import write_table
from .stage5_interference import window_response


SETTINGS = ROOT / "configs" / "stage7_cleanup.json"


def rms(samples):
    return math.sqrt(statistics.fmean(abs(value) ** 2 for value in samples))


def fold_hz(frequency, sample_hz):
    """Canonical signed digital frequency, with one Nyquist endpoint."""
    return (frequency + sample_hz / 2) % sample_hz - sample_hz / 2


def boxcar_transfer(frequency, sample_hz, window):
    return window_response(frequency, sample_hz, window).conjugate()


def cleanup_transfer(frequency, probe_hz, sample_hz, window):
    return 1 - boxcar_transfer(frequency - probe_hz, sample_hz, window) - boxcar_transfer(
        frequency + probe_hz, sample_hz, window)


def notch_edges(response, center, sample_hz, threshold_db):
    target = 10 ** (threshold_db / 20)
    if abs(response(center)) >= target:
        raise ValueError("The requested threshold must sit above the notch minimum")
    edges = []
    for direction in (-1, 1):
        inner, outer = center, center + direction * 0.05
        while 0 < outer < sample_hz / 2 and abs(response(outer)) < target:
            inner, outer = outer, outer + direction * 0.05
        if not 0 < outer < sample_hz / 2:
            raise ValueError("Notch threshold crossing falls outside the scanned band")
        for _ in range(40):
            midpoint = (inner + outer) / 2
            if abs(response(midpoint)) < target:
                inner = midpoint
            else:
                outer = midpoint
        edges.append((inner + outer) / 2)
    return tuple(edges)


def notch_coefficients(probe_hz, sample_hz, target_width_hz):
    """Unity-DC, causal second-order notch with pole radius set from target width."""
    radius = math.exp(-math.pi * target_width_hz / sample_hz)
    cosine = math.cos(math.tau * probe_hz / sample_hz)
    a1, a2 = -2 * radius * cosine, radius ** 2
    scale = (1 + a1 + a2) / (2 - 2 * cosine)
    return scale, -2 * cosine * scale, scale, a1, a2


def notch_response(frequency, sample_hz, coefficients):
    b0, b1, b2, a1, a2 = coefficients
    z = cmath.exp(-1j * math.tau * frequency / sample_hz)
    return (b0 + b1 * z + b2 * z ** 2) / (1 + a1 * z + a2 * z ** 2)


def causal_notch(samples, coefficients):
    b0, b1, b2, a1, a2 = coefficients
    result = []
    first = second = 0.0
    for value in samples:
        output = b0 * value + first
        first, second = b1 * value - a1 * output + second, b2 * value - a2 * output
        result.append(output)
    return result


def phasor_samples(phases, sample_count, window, centered=False):
    """Align estimates to output n, interpolating the even-window half-sample centers."""
    output = [None] * sample_count
    if not centered:
        output[window - 1:] = phases
        return output
    left_shift = (window - 1) // 2
    right_shift = window // 2
    for index in range(right_shift, sample_count - right_shift):
        left = index + left_shift - window + 1
        right = index + right_shift - window + 1
        output[index] = (phases[left] + phases[right]) / 2
    return output


def subtract_phasors(samples, phasors, sample_hz, probe_hz):
    angle = math.tau * probe_hz / sample_hz
    return [None if phasor is None else value - (phasor * cmath.exp(1j * angle * n)).real
            for n, (value, phasor) in enumerate(zip(samples, phasors, strict=True))]


def trailing_phasors_uv(samples_uv, sample_hz, probe_hz, window):
    return [value * 1e6 for value in trailing_lock_in(
        [sample * 1e-6 for sample in samples_uv], sample_hz, probe_hz, window)]


def completed_cycle_estimates(samples, sample_hz, probe_hz, completed_cycles):
    """Fit one periodic template using only samples in the previous complete cycles."""
    if int(sample_hz) != sample_hz or int(probe_hz) != probe_hz or completed_cycles < 1:
        raise ValueError("Cycle-template timing requires integer rates and positive cycle count")
    rate, probe = int(sample_hz), int(probe_hz)
    def first_sample(cycle):
        return (cycle * rate + probe - 1) // probe

    result = [None] * len(samples)
    final_cycle = (len(samples) - 1) * probe // rate
    for cycle in range(completed_cycles, final_cycle + 1):
        start, end = first_sample(cycle - completed_cycles), first_sample(cycle)
        fit = fit_voltage(samples[start:end], rate, probe, start)
        next_boundary = min(len(samples), first_sample(cycle + 1))
        result[end:next_boundary] = [fit] * (next_boundary - end)
    return result


def cleanup_methods(samples_uv, sample_hz, probe_hz, window_samples, threshold_uv, notch_bandwidth_hz,
                    template_cycles=5, flag_fast_cycles=1):
    """Return aligned output/flag arrays, including raw preservation and blank warm-up samples."""
    samples = list(samples_uv)
    if len(samples) < window_samples:
        raise ValueError("Cleanup requires at least one complete lock-in window")
    phases = trailing_phasors_uv(samples, sample_hz, probe_hz, window_samples)
    slow = phasor_samples(phases, len(samples), window_samples)
    trailing = subtract_phasors(samples, slow, sample_hz, probe_hz)
    template = completed_cycle_estimates(samples, sample_hz, probe_hz, template_cycles)
    fast = completed_cycle_estimates(samples, sample_hz, probe_hz, flag_fast_cycles)
    flags = [short is not None and long is not None and abs(short - long) > threshold_uv
             for short, long in zip(fast, slow, strict=True)]
    flagged = [raw if flag else corrected for raw, corrected, flag in zip(samples, trailing, flags, strict=True)]
    unflagged = [False] * len(samples)
    return {
        "raw": (samples, unflagged),
        "trailing_iq": (trailing, unflagged),
        "five_cycle_template": (subtract_phasors(samples, template, sample_hz, probe_hz), unflagged),
        "causal_notch": (causal_notch(samples, notch_coefficients(probe_hz, sample_hz, notch_bandwidth_hz)), unflagged),
        "flagged_raw": (flagged, flags),
    }


def arm_coefficients(phasor, frequency, probe_hz, sample_hz, window):
    """Signed DFT coefficients after I-only and Q-only demodulation/remodulation."""
    source, i_arm, q_arm = defaultdict(complex), defaultdict(complex), defaultdict(complex)
    for signed, amplitude in ((frequency, phasor / 2), (-frequency, phasor.conjugate() / 2)):
        direct = fold_hz(signed, sample_hz)
        source[direct] += amplitude
        for shift in (-probe_hz, probe_hz):
            contribution = amplitude * boxcar_transfer(signed + shift, sample_hz, window) / 2
            image = fold_hz(signed + 2 * shift, sample_hz)
            i_arm[direct] += contribution
            q_arm[direct] += contribution
            i_arm[image] += contribution
            q_arm[image] -= contribution
    return source, i_arm, q_arm


def measured_signed_coefficient(samples, frequency, sample_hz, start):
    if frequency == 0:
        return complex(statistics.fmean(samples))
    if frequency == -sample_hz / 2:
        return complex(statistics.fmean(value * (-1) ** n for n, value in enumerate(samples, start)))
    fitted = fit_voltage(samples, sample_hz, abs(frequency), start) / 2
    return fitted.conjugate() if frequency < 0 else fitted


def steady_probe_uv(config, probe_hz):
    path = circuit_impedances(config, probe_hz)[1]
    response = front_end_response(probe_hz, config["oversample_hz"], config["front_end_cutoff_hz"])
    return path * config["probe_current_peak_a"] * response * 1e6


def fitted_notch_edge(method, edge_hz, probe_hz, sample_hz, window, coefficients, start, count, threshold_db):
    """Measure an amplitude crossing with sampled tones, bracketed by the predicted edge."""
    target = 10 ** (threshold_db / 20)
    inside, outside = edge_hz - math.copysign(0.03, edge_hz - probe_hz), edge_hz + math.copysign(0.03, edge_hz - probe_hz)

    def amplitude(frequency):
        tone = tone_samples(1 + 0j, sample_hz, frequency, count)
        if method == "causal_notch":
            corrected = causal_notch(tone, coefficients)
        else:
            phasors = trailing_phasors_uv(tone, sample_hz, probe_hz, window)
            corrected = subtract_phasors(tone, phasor_samples(phasors, len(tone), window), sample_hz, probe_hz)
        return abs(fit_voltage(corrected[start:], sample_hz, frequency, start))

    if amplitude(inside) >= target or amplitude(outside) <= target:
        raise ValueError("Sampled tones did not bracket the predicted notch edge")
    for _ in range(12):
        mid = (inside + outside) / 2
        if amplitude(mid) < target:
            inside = mid
        else:
            outside = mid
    return (inside + outside) / 2


def tone_transfer_rows(config, settings):
    sample_hz, window = config["sample_hz"], config["average_samples"]
    start = sample_hz
    count = round(sample_hz * (1 + settings["tone_fit_seconds"]))
    transfers, images, widths = [], [], []
    for probe in settings["probe_hz"]:
        def transfer(frequency):
            return cleanup_transfer(frequency, probe, sample_hz, window)

        coefficients = notch_coefficients(probe, sample_hz, settings["comparison_notch_target_width_hz"])
        for name, response in (("trailing_iq", transfer),
                                ("causal_notch", lambda hz: notch_response(hz, sample_hz, coefficients))):
            threshold_db = settings["notch_width_threshold_db"]
            low, high = notch_edges(response, probe, sample_hz, threshold_db)
            measured_low, measured_high = (fitted_notch_edge(
                name, edge, probe, sample_hz, window, coefficients, 2 * sample_hz, count, threshold_db) for edge in (low, high))
            if max(abs(measured_low - low), abs(measured_high - high)) > 3e-5:
                raise ValueError("Sampled-tone width differs from the analytical width")
            widths.append({"evidence": "analytical_and_synthetic_tone_fit", "probe_hz": probe, "method": name,
                           "threshold_db": threshold_db, "predicted_lower_edge_hz": low,
                           "predicted_upper_edge_hz": high, "predicted_width_hz": high - low,
                           "measured_lower_edge_hz": measured_low, "measured_upper_edge_hz": measured_high,
                           "measured_width_hz": measured_high - measured_low})
        carrier = [cmath.exp(1j * math.tau * probe * n / sample_hz) for n in range(start, count)]
        injected = tone_samples(steady_probe_uv(config, probe), sample_hz, probe, count)
        settled_probe_estimate = trailing_phasors_uv(injected, sample_hz, probe, window)[start - window + 1:]
        steady_residue = [value - (phase * ref).real for value, phase, ref in zip(
            injected[start:], settled_probe_estimate, carrier, strict=True)]
        if max(map(abs, steady_residue)) > 1e-8:
            raise ValueError("A coherent injected probe did not cancel on the tone control")
        transfers.append({"evidence": "synthetic_control", "probe_hz": probe, "eeg_tone_hz": None,
                          "eeg_input_phase_deg": None, "predicted_retained_amplitude_pct": None,
                          "observed_retained_amplitude_pct": None, "predicted_transfer_real": None,
                          "predicted_transfer_imag": None, "observed_transfer_real": None,
                          "observed_transfer_imag": None, "observed_phase_change_deg": None,
                          "probe_only_residual_peak_uv": max(map(abs, steady_residue))})
        for frequency in settings["tone_frequencies_hz"][str(probe)]:
            for angle in settings["tone_phases_deg"]:
                phasor = cmath.rect(settings["tone_peak_uv"], math.radians(angle))
                eeg = tone_samples(phasor, sample_hz, frequency, count)
                samples = [a + b for a, b in zip(injected, eeg, strict=True)]
                estimates = trailing_phasors_uv(samples, sample_hz, probe, window)[start - window + 1:]
                after = [value - (phase * ref).real for value, phase, ref in zip(
                    samples[start:], estimates, carrier, strict=True)]
                observed = fit_voltage(after, sample_hz, frequency, start) / phasor
                expected = transfer(frequency)
                if abs(observed - expected) > 1e-8:
                    raise ValueError(f"Tone transfer disagrees at {frequency:g} Hz with {probe:g} Hz probe")
                transfers.append({"evidence": "synthetic_and_analytical", "probe_hz": probe,
                                  "eeg_tone_hz": frequency, "eeg_input_phase_deg": angle,
                                  "predicted_retained_amplitude_pct": 100 * abs(expected),
                                  "observed_retained_amplitude_pct": 100 * abs(observed),
                                  "predicted_transfer_real": expected.real, "predicted_transfer_imag": expected.imag,
                                  "observed_transfer_real": observed.real, "observed_transfer_imag": observed.imag,
                                  "observed_phase_change_deg": math.degrees(cmath.phase(observed)) if abs(observed) > 1e-8 else None,
                                  "probe_only_residual_peak_uv": max(map(abs, steady_residue))})

                eeg_estimates = trailing_phasors_uv(eeg, sample_hz, probe, window)[start - window + 1:]
                i_samples = [value.real * ref.real for value, ref in zip(eeg_estimates, carrier, strict=True)]
                q_samples = [-value.imag * ref.imag for value, ref in zip(eeg_estimates, carrier, strict=True)]
                direct, i_arm, q_arm = arm_coefficients(phasor, frequency, probe, sample_hz, window)
                folded_images = {fold_hz(sign * frequency + shift, sample_hz)
                                 for sign in (-1, 1) for shift in (-2 * probe, 2 * probe)}
                for folded in sorted(set(direct) | folded_images):
                    expected_removed = i_arm[folded] + q_arm[folded]
                    expected_corrected = direct[folded] - expected_removed
                    measured_i = measured_signed_coefficient(i_samples, folded, sample_hz, start)
                    measured_q = measured_signed_coefficient(q_samples, folded, sample_hz, start)
                    measured = measured_signed_coefficient(after, folded, sample_hz, start)
                    if max(abs(measured_i - i_arm[folded]), abs(measured_q - q_arm[folded]),
                           abs(measured - expected_corrected)) > 1e-7:
                        raise ValueError(f"Folded cleanup image failed at {probe=} {frequency=} {folded=}")
                    images.append({"evidence": "synthetic_and_analytical", "probe_hz": probe,
                                   "eeg_tone_hz": frequency, "eeg_phase_deg": angle, "signed_folded_hz": folded,
                                   "contains_original_line": folded in direct, "contains_generated_arm_image": folded in folded_images,
                                   "dc_or_nyquist": folded in (0, -sample_hz / 2),
                                   "expected_i_real_uv": i_arm[folded].real, "expected_i_imag_uv": i_arm[folded].imag,
                                   "expected_q_real_uv": q_arm[folded].real, "expected_q_imag_uv": q_arm[folded].imag,
                                   "measured_i_real_uv": measured_i.real, "measured_i_imag_uv": measured_i.imag,
                                   "measured_q_real_uv": measured_q.real, "measured_q_imag_uv": measured_q.imag,
                                   "expected_output_real_uv": expected_corrected.real, "expected_output_imag_uv": expected_corrected.imag,
                                   "measured_output_real_uv": measured.real, "measured_output_imag_uv": measured.imag})
    return transfers, images, widths


def physical_probe(config, settings, probe, transition):
    """Continuous capacitor voltage with a sinusoidal drive and held-R grid intervals."""
    if transition not in ("steady", "step", "ramp"):
        raise ValueError(f"Unknown motion scenario {transition}")
    grid, rate = config["oversample_hz"], config["sample_hz"]
    before = config["contact"]["parallel_ohm"]
    after = settings["new_parallel_ohm"]
    capacitor = config["contact"]["capacitance_f"]
    current = config["probe_current_peak_a"]
    series_v = current * (config["contact"]["series_ohm"] + config["return_ohm"])
    start = settings["motion_start_s"] * grid
    ramp = settings["ramp_duration_s"] * grid
    angle = math.tau * probe / grid

    def held_response(resistance):
        return current / complex(1 / resistance, math.tau * probe * capacitor), math.exp(-1 / (grid * resistance * capacitor))

    initial, final = held_response(before), held_response(after)
    value = initial[0].real
    result = [value + series_v]
    for n in range(1, round(settings["motion_seconds"] * grid)):
        midpoint = n - 0.5
        if transition == "steady" or midpoint < start:
            phasor, decay = initial
        elif transition == "step" or midpoint >= start + ramp:
            phasor, decay = final
        else:
            phasor, decay = held_response(before + (after - before) * (midpoint - start) / ramp)
        previous_particular = (phasor * cmath.exp(1j * angle * (n - 1))).real
        current_particular = (phasor * cmath.exp(1j * angle * n)).real
        value = current_particular + decay * (value - previous_particular)
        result.append(value + series_v * math.cos(angle * n))
    return [value * 1e6 for value in adc_samples(result, grid, rate, config["front_end_cutoff_hz"])]


def synthetic_eeg(count, sample_hz, settings):
    return [math.fsum(peak * math.cos(math.tau * hz * n / sample_hz + math.radians(phase))
                      for hz, peak, phase in settings["synthetic_eeg_tones"]) for n in range(count)]


def recovery_ms(residual, finish, sample_hz, interval_count, threshold):
    """First point after the last over-threshold forward RMS block in the observed tail."""
    last = len(residual)
    while residual[last - 1] is None:
        last -= 1
    failed = [n for n in range(finish, last - interval_count + 1) if rms(residual[n:n + interval_count]) > threshold]
    candidate = failed[-1] + 1 if failed else finish
    if candidate + interval_count > last:
        return None
    return 1000 * (candidate - finish) / sample_hz


def motion_cleanup_rows(config, settings):
    sample_hz, window = config["sample_hz"], config["average_samples"]
    start = round(sample_hz * settings["motion_start_s"])
    margin = round(sample_hz * settings["motion_score_margin_s"])
    recovery_count = round(sample_hz * settings["motion_recovery_criterion_ms"] / 1000)
    output = []
    for probe in settings["probe_hz"]:
        for motion in ("step", "ramp"):
            probe_samples = physical_probe(config, settings, probe, motion)
            eeg = synthetic_eeg(len(probe_samples), sample_hz, settings)
            full = [a + b for a, b in zip(eeg, probe_samples, strict=True)]
            estimates = trailing_phasors_uv(probe_samples, sample_hz, probe, window)
            full_estimates = trailing_phasors_uv(full, sample_hz, probe, window)
            finish = start + (round(sample_hz * settings["ramp_duration_s"]) if motion == "ramp" else 0)
            for method, centered in (("causal_trailing", False), ("offline_centered_interp", True)):
                output_adc = subtract_phasors(probe_samples, phasor_samples(
                    estimates, len(probe_samples), window, centered), sample_hz, probe)
                output_full = subtract_phasors(full, phasor_samples(
                    full_estimates, len(full), window, centered), sample_hz, probe)
                span = range(start - margin, finish + margin)
                local = [output_adc[n] for n in span]
                pre_event = [output_adc[n] for n in range(start - margin, start)]
                distortion = [output_full[n] - output_adc[n] - eeg[n] for n in span]
                output.append({"evidence": "synthetic_motion", "probe_hz": probe, "motion": motion, "method": method,
                               "motion_start_s": start / sample_hz, "motion_finish_s": finish / sample_hz,
                               "score_start_s": (start - margin) / sample_hz, "score_end_s_exclusive": (finish + margin) / sample_hz,
                               "estimator_center_lag_ms": 0 if centered else 1000 * (window - 1) / (2 * sample_hz),
                               "uses_future_samples": centered, "lookahead_ms": 1000 * (window // 2) / sample_hz if centered else 0,
                               "peak_residual_probe_uv": max(map(abs, local)),
                               "pre_event_peak_residual_probe_uv": max(map(abs, pre_event)),
                               "integrated_residual_probe_energy_uv2_s": math.fsum(value**2 for value in local) / sample_hz,
                               "event_residual_probe_rms_uv": rms(local), "event_eeg_distortion_rms_uv": rms(distortion),
                               "recovery_threshold_rms_uv": settings["motion_recovery_threshold_uv"],
                               "recovery_rms_window_ms": 1000 * recovery_count / sample_hz,
                               "recovery_from_motion_finish_ms": recovery_ms(output_adc, finish, sample_hz, recovery_count,
                                                                             settings["motion_recovery_threshold_uv"])})
    return output


def cleanup_comparison_rows(config, settings):
    sample_hz, window = config["sample_hz"], config["average_samples"]
    results = []
    for probe in settings["probe_hz"]:
        for motion in ("steady", "step", "ramp"):
            probe_samples = physical_probe(config, settings, probe, motion)
            eeg = synthetic_eeg(len(probe_samples), sample_hz, settings)
            full = [a + b for a, b in zip(eeg, probe_samples, strict=True)]
            parameters = (sample_hz, probe, window, settings["flag_phasor_difference_threshold_uv"],
                          settings["comparison_notch_target_width_hz"], settings["template_completed_cycles"],
                          settings["flag_fast_cycles"])
            observed = cleanup_methods(full, *parameters)
            probe_run = cleanup_methods(probe_samples, *parameters)
            eeg_run = cleanup_methods(eeg, *parameters)
            if motion == "steady":
                first, last = 2 * sample_hz, (2 + settings["steady_score_seconds"]) * sample_hz
            else:
                first = round((settings["motion_start_s"] - 1) * sample_hz)
                last = round((settings["motion_start_s"] + 2) * sample_hz)
            span = range(first, last)

            def alpha_power(samples):
                frequencies, power = periodogram(samples, sample_hz)
                return bands_from_psd(frequencies, power, {"alpha": (8, 12)})["alpha"]

            target_alpha = alpha_power(eeg[first:last])
            target_tones = {hz: abs(fit_voltage(eeg[first:last], sample_hz, hz, first))
                            for hz in (25, 26, 89, 90, 91)}
            for method, (output, flags) in observed.items():
                probe_only, _ = probe_run[method]
                eeg_only, _ = eeg_run[method]
                # Paired component differences include any gating changes for flagged_raw.
                recovered_eeg = [output[n] - probe_only[n] for n in span]
                probe_residue = [output[n] - eeg_only[n] for n in span]
                recovered_alpha = alpha_power(recovered_eeg)
                row = {"evidence": "synthetic_paired_cleanup", "probe_hz": probe, "motion": motion, "method": method,
                       "score_start_s": first / sample_hz, "score_end_s_exclusive": last / sample_hz,
                       "score_samples": len(span), "output_vs_clean_eeg_rms_uv": rms(output[n] - eeg[n] for n in span),
                       "eeg_distortion_rms_uv": rms(value - eeg[n] for value, n in zip(recovered_eeg, span, strict=True)),
                       "remaining_probe_rms_uv": rms(probe_residue),
                       "alpha_8_to_12_hz_power_change_db": 10 * math.log10(recovered_alpha / target_alpha),
                       "flagged_samples": sum(flags[n] for n in span),
                       "flagged_percent": 100 * sum(flags[n] for n in span) / len(span),
                       "raw_trace_available": method in ("raw", "flagged_raw")}
                for hz, origin in target_tones.items():
                    row[f"retained_{hz}_hz_amplitude_pct"] = 100 * abs(fit_voltage(recovered_eeg, sample_hz, hz, first)) / origin
                results.append(row)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--settings", type=Path, default=SETTINGS)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    config, settings = load_config(args.config), load_config(args.settings)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    transfer, images, widths = tone_transfer_rows(config, settings)
    for name, rows in (("tone_transfer", transfer), ("tone_images", images), ("notch_width", widths),
                       ("motion_cleanup", motion_cleanup_rows(config, settings)),
                       ("cleanup_methods", cleanup_comparison_rows(config, settings))):
        for row in rows:
            row.update(settings_id=settings["settings_id"], baseline_settings_id=args.config.stem)
        destination = args.output_dir / f"stage7_{name}.csv"
        write_table(destination, rows)
        print(f"{len(rows)} rows in {destination.name}")


if __name__ == "__main__":
    main()
