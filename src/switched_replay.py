"""Replay periodic calibration gaps and sweep deterministic ADC launch phase."""

import argparse
import cmath
import math
from pathlib import Path
from statistics import fmean

from src.acquisition import adc_samples, front_end_response
from src.adc import IdealADC
from src.eesm19_frequency import bands_from_psd, periodogram
from src.impedance import ROOT, circuit_impedances, load_config, lock_in_voltage, tone_samples
from src.recording_checks import write_table
from src.stage8_replay import SETTINGS as REPLAY_SETTINGS, contact_waveform, evaluation_recordings, rms
from src.stage9_calibration import SETTINGS as SWITCH_SETTINGS, reference_phasor_noise
from src.trackers import track


def schedule(baseline, switch):
    rate, window = baseline["sample_hz"], baseline["average_samples"]
    cycle = round(rate * switch["cycle_seconds"])
    start = round(rate * switch["reference_switch_at_seconds"])
    guard = round(rate * switch["guard_seconds_each_switch"])
    reference_end = start + guard + window * switch["reference_windows"]
    path_start = reference_end + guard
    return cycle, start, start + guard, reference_end, path_start


def mux(path, reference, cycle, start, reference_end, stride, path_dc, reference_dc):
    return [reference[i] + reference_dc if start * stride <= i % (cycle * stride) < reference_end * stride
            else value + path_dc for i, value in enumerate(path)]


def band_power_by_run(signal, spans, rate, bands):
    """Measure power on contiguous retained runs with a common Hann taper."""
    for first, stop in spans:
        size = stop - first
        weights = [0.5 - 0.5 * math.cos(math.tau * i / (size - 1)) for i in range(size)]
        scale = fmean(w * w for w in weights)
        frequencies, powers = periodogram([signal[i] * w for i, w in enumerate(weights, first)], rate)
        yield bands_from_psd(frequencies, [p / scale for p in powers], bands)


def replay(background, path, truth, baseline, switch, settings, frequency, cutoff, step):
    rate, grid, window = baseline["sample_hz"], baseline["oversample_hz"], baseline["average_samples"]
    cycle, start, ref_start, ref_end, path_start = schedule(baseline, switch)
    current, resistance = baseline["probe_current_peak_a"], switch["reference_ohm"]
    reference = tone_samples(current * resistance, grid, frequency, len(path))
    coupled = mux(path, reference, cycle, start, ref_end, grid // rate,
                  switch["path_offset_v"], switch["reference_offset_v"])
    sampled = adc_samples(coupled, grid, rate, cutoff)
    converter = IdealADC(**baseline["adc"])
    # The dataset is already acquired. Add its native samples only to the path
    # branch, at the simulated ADC input. Guards exclude both switch transients.
    retained = [not start <= i % cycle < path_start for i in range(len(background))]
    digitized = [converter.convert(v + (eeg if keep else 0))
                 for v, eeg, keep in zip(sampled, background, retained, strict=True)]
    if any(flag for _, _, flag in digitized):
        raise ValueError("Replay clipped")
    volts = [value for _, value, _ in digitized]
    oscillator = [cmath.exp(1j * math.tau * frequency * i / rate) for i in range(len(volts))]
    cleanup = [0.0] * len(volts)
    shown, fresh = {}, {}
    denominator = None
    last_path = None
    estimate = None
    rolling = track(volts, rate, frequency, "boxcar", window_samples=window)
    for i, v in enumerate(volts):
        position = i % cycle
        if position == ref_end - 1:
            denominator = lock_in_voltage(volts[i - (ref_end - ref_start) + 1:i + 1],
                                          rate, frequency, i - (ref_end - ref_start) + 1)
        if retained[i]:
            has_path_window = (position < start and i >= window - 1) or position >= path_start + window - 1
            if has_path_window:
                last_path = rolling[i]
                if denominator is not None:
                    estimate = resistance * last_path / denominator
                    fresh[i] = estimate
            pred = (last_path * oscillator[i]).real if last_path is not None else 0.0
            cleanup[i] = v - switch["path_offset_v"] - pred
        if estimate is not None:
            shown[i] = estimate
    # Include only complete path runs after warmup. Join across the cycle
    # boundary where the switch remains in the path position.
    spans = [(base + path_start, base + cycle + start)
             for base in range(cycle, len(volts) - cycle - start + 1, cycle)]
    bands = {name: edges for name, edges in settings["preservation_bands_hz"].items()
             if name in ("alpha", "beta")}
    clean, original = (list(band_power_by_run(signal, spans, rate, bands))
                       for signal in (cleanup, background))
    band_change = {f"{name}_change_db": 10 * math.log10(fmean(run[name] for run in clean)
                                                      / fmean(run[name] for run in original))
                   for name in bands}
    peak_local_change = {f"{name}_largest_retained_run_abs_change_db":
                         max(abs(10 * math.log10(a[name] / b[name])) for a, b in zip(clean, original, strict=True))
                         for name in bands}
    anchor = round(step * rate)
    first_fresh = next(i for i in range(anchor, len(volts)) if i in fresh)
    next_return = anchor // cycle * cycle + path_start + window - 1
    if next_return < anchor:
        next_return += cycle

    def error(trace, i):
        expected = truth[i] / current
        return trace[i] / expected - 1

    scoring_length = round(0.6 * rate)
    return {**band_change, **peak_local_change,
            "band_screen_pass": all(abs(value) <= settings["preservation_screen_db"] for value in band_change.values()),
            "retained_eeg_pct": 100 * (cycle - path_start + start) / cycle,
            "no_fresh_pct": 100 * (path_start - start + window - 1) / cycle,
            "step_to_first_fresh_ms": 1000 * (first_fresh - anchor) / rate,
            "step_held_or_fresh_rms_pct": 100 * rms(error(shown, i) for i in range(anchor, anchor + scoring_length)),
            "first_post_gap_window_rms_pct": 100 * rms(error(fresh, i) for i in range(next_return, next_return + window)),
            "retained_waveform_rmse_uv": 1e6 * rms(cleanup[i] - background[i]
                                                 for first, stop in spans for i in range(first, stop))}


def phase_sweep(baseline, switch, frequency, cutoff, phases):
    cycle, start, ref_start, ref_end, path_start = schedule(baseline, switch)
    rate, grid, window = baseline["sample_hz"], baseline["oversample_hz"], baseline["average_samples"]
    current, resistance = baseline["probe_current_peak_a"], switch["reference_ohm"]
    _, truth = circuit_impedances(baseline, frequency)
    offsets = (switch["path_offset_v"], switch["reference_offset_v"])
    count = cycle * (grid // rate)

    def basis(phase, dc):
        path = tone_samples(current * truth * phase, grid, frequency, count)
        ref = tone_samples(current * resistance * phase, grid, frequency, count)
        raw = mux(path, ref, cycle, start, ref_end, grid // rate, *dc)
        return adc_samples(raw, grid, rate, cutoff)

    dc, cosine, sine = basis(0, offsets), basis(1, (0, 0)), basis(1j, (0, 0))
    adc = IdealADC(**baseline["adc"])
    nominal_gain = front_end_response(frequency, grid, baseline["front_end_cutoff_hz"])
    results = {"nominal": [], "switched": []}
    for index in range(phases):
        angle = math.tau * index / phases
        a, b = math.cos(angle), math.sin(angle)

        def observed(first, stop):
            return lock_in_voltage([adc.convert(dc[i] + a * cosine[i] + b * sine[i])[1]
                                    for i in range(first, stop)], rate, frequency, first)

        path = observed(path_start, path_start + window)
        ref = observed(ref_start, ref_end)
        for method, z in (("nominal", path / (current * nominal_gain * cmath.exp(1j * angle))),
                          ("switched", resistance * path / ref)):
            relative = z / truth
            results[method].append((100 * abs(relative - 1), abs(math.degrees(cmath.phase(relative)))))
    variance, _ = reference_phasor_noise(frequency, cutoff, resistance, baseline, switch)
    ref_peak = abs(current * resistance * front_end_response(frequency, grid, cutoff))
    for method, errors in results.items():
        magnitude, phase = zip(*errors)
        yield {"evidence": "ideal_undithered_adc_launch_phase_sweep", "frequency_hz": frequency,
               "cutoff_hz": cutoff, "method": method, "phase_count": phases,
               "complex_min_pct": min(magnitude), "complex_max_pct": max(magnitude),
               "phase_max_deg": max(phase), "zero_launch_complex_pct": magnitude[0],
               "reference_analog_noise_uv_rms": 1e6 * math.sqrt(variance),
               "reference_only_complex_rms_pct": 100 * math.sqrt(variance) / ref_peak if method == "switched" else 0}


def replay_cases(baseline, switch, settings, recordings, offsets):
    for frequency in (75, 80):
        for offset in offsets:
            step = 10 + switch["reference_switch_at_seconds"] + offset
            path, truth = contact_waveform(baseline, {**settings, "anchor_step_time_s": step},
                                           frequency, len(recordings[0][1]), "step_and_ramp")
            for cutoff in (95, 100):
                for metadata, signal in recordings:
                    yield {"evidence": "simulated_switched_probe_on_recorded_Wake_EEG",
                           "participant": metadata["participant"], "segment_id": metadata["segment_id"],
                           "frequency_hz": frequency, "cutoff_hz": cutoff, "step_offset_s": offset,
                           **replay(signal, path, truth, baseline, switch, settings, frequency, cutoff, step)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    baseline, switch, settings = map(load_config, (ROOT / "configs/baseline.json", SWITCH_SETTINGS, REPLAY_SETTINGS))
    recordings = list(evaluation_recordings(baseline["sample_hz"]))
    rows = list(replay_cases(baseline, switch, settings, recordings, (-0.10, 0.18, 0.44, 0.65)))
    late_rows = list(replay_cases(baseline, switch, settings, recordings, (0.54, 0.556)))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_table(args.output_dir / "switched_gap_replay.csv", rows)
    write_table(args.output_dir / "switched_late_refill.csv", late_rows)
    sweep = [row for cutoff in switch["common_cutoff_hz"]
             for row in phase_sweep(baseline, switch, 75, cutoff, 2000)]
    write_table(args.output_dir / "switched_adc_phase_sweep.csv", sweep)
    print(f"Wrote {len(rows)} replay rows, {len(late_rows)} late-refill rows and {len(sweep)} phase-sweep summaries")


if __name__ == "__main__":
    main()
