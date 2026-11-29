"""Evaluate frozen tracker choices on the EESM19 held-out Wake participants."""

import argparse
from collections import defaultdict
import cmath
import csv
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import statistics

from src.acquisition import adc_samples, front_end_response
from src.drawback_preflight import read_release_window
from src.eesm19_frequency import bands_from_psd, periodogram
from src.eesm19_qc import linear_detrend
from src.impedance import DEFAULT_CONFIG, ROOT, contact_impedance, load_config
from src.recording_checks import write_table
from src.trackers import METHODS, track


SETTINGS = ROOT / "configs" / "stage8_replay.json"
FREEZE = ROOT / "results" / "tracking_freeze.json"


def rms(values):
    return math.sqrt(statistics.fmean(abs(value)**2 for value in values))


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def freeze(tuning_paths, selection, ratios, window_samples):
    """Record the development selection and analysis configuration before data access."""
    names = (DEFAULT_CONFIG, SETTINGS, ROOT / "configs" / "eesm19.json", ROOT / "src" / "trackers.py", *tuning_paths)
    return {"evidence": "prespecified_evaluation_configuration", "selected_method": selection,
            "kalman_ratio_by_frequency": ratios, "window_samples": window_samples,
            "settings_sha256": {p.relative_to(ROOT).as_posix(): digest(p) for p in names}}


def stage6_selection():
    """Read only the Stage 6 development and synthetic decision tables."""
    window = load_config(DEFAULT_CONFIG)["average_samples"]
    candidate = ROOT / "results" / "stage6_decision.csv"
    tuning = ROOT / "results" / "stage6_kalman_frozen.csv"
    with candidate.open(encoding="utf-8", newline="") as stream:
        choices = [row["method"] for row in csv.DictReader(stream) if int(row["probe_hz"]) == 90
                   and int(row["window_samples"]) == window and row["selected_for_held_out"] == "True"]
    if len(choices) != 1:
        raise ValueError("Require one verified Stage 6 choice at 90 Hz")
    with tuning.open(encoding="utf-8", newline="") as stream:
        rows = [row for row in csv.DictReader(stream) if int(row["window_samples"]) == window]
    cohort = set(load_config(ROOT / "configs" / "eesm19.json")["development"])
    if not rows or any(set(row["development_participants"].split()) != cohort for row in rows):
        raise ValueError("Kalman tuning source must match the development participants")
    ratios = {row["probe_hz"]: float(row["kalman_q_over_r"]) for row in rows}
    return freeze((candidate, tuning, ROOT / "configs" / "stage6_tracking.json"), choices[0], ratios, window)


def validate_freeze(path):
    settings = load_config(path)
    required = {"configs/baseline.json", "configs/eesm19.json", "configs/stage8_replay.json"}
    hashes = settings["settings_sha256"]
    if not required < hashes.keys() or settings["window_samples"] <= 0:
        raise ValueError("Incomplete pre-evaluation freeze")
    for name, expected in hashes.items():
        candidate = (ROOT / name).resolve()
        if not candidate.is_relative_to(ROOT) or digest(candidate) != expected:
            raise ValueError(f"Frozen input changed: {name}")
    if settings["selected_method"] not in METHODS:
        raise ValueError("Unknown tracker in the frozen selection")
    ratios = settings["kalman_ratio_by_frequency"]
    if set(ratios) != {str(f) for f in load_config(SETTINGS)["frequency_hz"]} or not all(
        math.isfinite(number) and number > 0 for number in ratios.values()
    ):
        raise ValueError("A positive frozen Kalman ratio is required at every evaluated frequency")
    if settings != stage6_selection():
        raise ValueError("Freeze does not match the current Stage 6 selection")
    return settings


def evaluation_recordings(sample_hz):
    release = load_config(ROOT / "configs" / "eesm19.json")
    with (ROOT / "results" / "eesm19_segments.csv").open(encoding="utf-8", newline="") as stream:
        records = [row for row in csv.DictReader(stream) if row["split"] == "held_out"]
    with (ROOT / "results" / "eesm19_stage_labels.csv").open(encoding="utf-8", newline="") as stream:
        wake = {row["segment_id"] for row in csv.DictReader(stream) if row["agreed_wake"] == "True"}
    subjects = {row["participant"] for row in records}
    if (subjects != set(release["held_out"]) or subjects & set(release["development"])
            or len(subjects) != len(records) or len(subjects) < 3):
        raise ValueError("Evaluation requires the frozen, participant-disjoint split")
    for row in records:
        if row["segment_id"] not in wake or float(row["sample_hz"]) != sample_hz or row["units"] != "uV":
            raise ValueError(f"Expected verified Wake at the native ADC rate: {row['segment_id']}")
        original = read_release_window(ROOT / "data" / "eesm19", row)
        detrended, _, _ = linear_detrend(original)
        yield row, detrended


def contact_trace(baseline, settings, frequency, count, scenario):
    """Simulate a known probe using an exact within-step parallel RC update."""
    wave, truth = contact_waveform(baseline, settings, frequency, count, scenario)
    filtered = adc_samples(wave, baseline["oversample_hz"], baseline["sample_hz"],
                           baseline["front_end_cutoff_hz"])
    return filtered, truth


def contact_waveform(baseline, settings, frequency, count, scenario):
    """Return the oversampled input voltage and ADC-rate quasi-static phasor."""
    rate, grid = baseline["sample_hz"], baseline["oversample_hz"]
    stride = grid // rate
    if grid != stride * rate:
        raise ValueError("Synthesis grid must be divisible by the sample rate")
    original = settings["alternative_contact"] if scenario == "alternative_contact" else baseline["contact"]
    initial = original["parallel_ohm"]
    high = initial * settings["step_factor"]
    series = original["series_ohm"] + baseline["return_ohm"]
    dt, omega = 1 / grid, math.tau * frequency
    step = settings["anchor_step_time_s"]
    ramp_start, ramp_end = settings["ramp_time_s"]
    current = baseline["probe_current_peak_a"]

    @lru_cache(maxsize=32768)
    def rc(parallel):
        capacitance = original["capacitance_f"]
        branch = contact_impedance(frequency, 0, parallel, capacitance)
        decay = math.exp(-dt / (parallel * capacitance))
        return current * branch, decay

    phase_step = cmath.exp(1j * omega * dt)
    capacitor = rc(initial)[0].real
    truth, wave = [], []
    for i in range(count * stride):
        time_s = i / grid
        parallel = initial
        if scenario == "step_and_ramp" and time_s >= step:
            progress = max(0, min(1, (time_s - ramp_start) / (ramp_end - ramp_start)))
            parallel = high + (initial - high) * progress
        phase = cmath.exp(1j * omega * time_s)
        wave.append(capacitor + current * series * phase.real)
        phasor, decay = rc(parallel)
        if i % stride == 0:
            truth.append(phasor + current * series)
        capacitor = decay * (capacitor - (phasor * phase).real) + (phasor * phase * phase_step).real
    return wave, truth


def evaluate(background, injected, truth, baseline, settings, frequency, tracker, window, ratio, moving):
    rate = baseline["sample_hz"]
    response = front_end_response(frequency, baseline["oversample_hz"], baseline["front_end_cutoff_hz"])
    measured = [before + probe for before, probe in zip(background, injected, strict=True)]
    start = round(settings["common_warmup_s"] * rate)
    indices = range(start, len(measured))
    if tracker == "raw":
        corrected = measured[start:]
        removed_background = [0.0] * len(indices)
        residuals = injected[start:]
        metrics = {name: None for name in ("path_complex_rms_ohm", "path_relative_rms_pct", "path_magnitude_rms_ohm",
                                            "path_phase_rms_deg", "step_t50_ms", "step_event_complex_rms_ohm")}
    else:
        output = track(measured, rate, frequency, tracker, window_samples=window, kalman_ratio=ratio)
        control = track(background, rate, frequency, tracker, window_samples=window, kalman_ratio=ratio)
        if len(output) != len(measured) or any(output[i] is None or control[i] is None for i in indices):
            raise ValueError(f"Warm-up too short to compare {tracker} at {frequency} Hz")
        reconstructed = [cmath.exp(1j * math.tau * frequency * i / rate) for i in indices]
        corrected = [measured[i] - (output[i] * reference).real for i, reference in zip(indices, reconstructed)]
        removed_background = [(control[i] * reference).real for i, reference in zip(indices, reconstructed)]
        residuals = [corrected[j] - (background[i] - removed_background[j]) for j, i in enumerate(indices)]
        scale = baseline["probe_current_peak_a"]
        estimate = [output[i] / response / scale for i in indices]
        expected = [truth[i] / scale for i in indices]
        complex_errors = [observed - reference for observed, reference in zip(estimate, expected)]
        metrics = {"path_complex_rms_ohm": rms(complex_errors),
                   "path_relative_rms_pct": 100 * rms(e / abs(ref) for e, ref in zip(complex_errors, expected)),
                   "path_magnitude_rms_ohm": rms(abs(a) - abs(b) for a, b in zip(estimate, expected)),
                   "path_phase_rms_deg": rms(math.degrees(cmath.phase(a / b)) for a, b in zip(estimate, expected)),
                   "step_t50_ms": None, "step_event_complex_rms_ohm": None}
        if moving:
            event = round(settings["anchor_step_time_s"] * rate)
            last = round(settings["step_end_for_scoring_s"] * rate)
            transition = truth[event] - truth[event - 1]
            # The on/off tracker difference isolates the known probe response
            # on paired input and avoids a noise-only false half crossing.
            metrics["step_t50_ms"] = next((1000 * (i - event) / rate for i in range(event, last)
                                           if (((output[i] - control[i]) / response - truth[event - 1]) / transition).real >= 0.5), None)
            metrics["step_event_complex_rms_ohm"] = rms(complex_errors[event - start:last - start])

    original = background[start:]
    distortion = [a - b for a, b in zip(corrected, original)]
    if max(abs(total - (probe - removed)) for total, probe, removed in zip(distortion, residuals, removed_background)) > 1e-12:
        raise RuntimeError("Paired EEG-removal and probe residual components do not close")
    frequencies, background_psd = periodogram(original, rate)
    _, corrected_psd = periodogram(corrected, rate)
    original_band = bands_from_psd(frequencies, background_psd, settings["preservation_bands_hz"])
    corrected_band = bands_from_psd(frequencies, corrected_psd, settings["preservation_bands_hz"])
    band_changes = {f"band_{band}_change_db": 10 * math.log10(corrected_band[band] / power)
                    for band, power in original_band.items()}
    return {**metrics, "scored_samples": len(indices), "first_scored_sample": start,
            "eeg_waveform_rms_uv": rms(distortion) * 1e6,
            "probe_only_rms_uv": rms(residuals) * 1e6,
            "probe_only_residual_peak_uv": max(map(abs, residuals)) * 1e6,
            "background_only_subtraction_rms_uv": rms(removed_background) * 1e6, **band_changes,
            "protected_band_screen": all(abs(band_changes[f"band_{band}_change_db"]) <= settings["preservation_screen_db"]
                                         for band in ("alpha", "beta"))}


def run(output_dir, freeze_path):
    frozen = validate_freeze(freeze_path)
    baseline = load_config(DEFAULT_CONFIG)
    settings = load_config(SETTINGS)
    window, choice = frozen["window_samples"], frozen["selected_method"]
    methods = ("raw", *METHODS)
    rows = []
    for metadata, background in evaluation_recordings(baseline["sample_hz"]):
        for frequency in settings["frequency_hz"]:
            ratio = frozen["kalman_ratio_by_frequency"][str(frequency)]
            for scenario in ("stationary", "step_and_ramp", "alternative_contact"):
                injected, truth = contact_trace(baseline, settings, frequency, len(background), scenario)
                for method in methods:
                    row = evaluate(background, injected, truth, baseline, settings, frequency, method, window,
                                   ratio if method == "kalman" else None, scenario == "step_and_ramp")
                    rows.append({"evidence": "simulated_probe_on_held_out_recorded_Wake_EEG", "participant": metadata["participant"],
                                 "recording_id": metadata["segment_id"], "native_sample_hz": baseline["sample_hz"],
                                 "probe_hz": frequency, "scenario": scenario, "method": method,
                                 "frozen_primary": method == choice,
                                 "front_end_condition": "known_model_gain_and_phase", "window_samples": window,
                                 "kalman_ratio": ratio if method == "kalman" else None, **row})
    output_dir.mkdir(parents=True, exist_ok=True)
    write_table(output_dir / "stage8_replay.csv", rows)
    groups = defaultdict(list)
    for row in rows:
        groups[(row["probe_hz"], row["scenario"], row["method"])].append(row)
    pooled = []
    for (frequency, scenario, method), matched in groups.items():
        timings = [row["step_t50_ms"] for row in matched if row["step_t50_ms"] is not None]
        pooled.append({"evidence": "equal_weight_summary_of_held_out_replays", "probe_hz": frequency, "scenario": scenario,
                       "method": method, "frozen_primary": method == choice, "participants": len(matched),
                       **{key: rms(row[key] for row in matched) if matched[0][key] is not None else None
                          for key in ("path_complex_rms_ohm", "path_relative_rms_pct", "path_magnitude_rms_ohm",
                                      "path_phase_rms_deg", "step_event_complex_rms_ohm", "eeg_waveform_rms_uv",
                                      "probe_only_rms_uv", "background_only_subtraction_rms_uv")},
                       "mean_step_t50_ms": statistics.fmean(timings) if timings else None,
                       "participants_with_step_crossing": len(timings) if scenario == "step_and_ramp" and method != "raw" else None,
                       "all_protected_bands_pass": all(row["protected_band_screen"] for row in matched)})
    write_table(output_dir / "stage8_replay_summary.csv", pooled)
    print(f"Wrote {len(rows)} matched participant-level comparisons and {len(pooled)} pooled rows.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--freeze", type=Path, default=FREEZE)
    parser.add_argument("--write-freeze", action="store_true", help="Record the Stage 6 decision and exit before data are opened")
    args = parser.parse_args()
    if args.write_freeze:
        selection = stage6_selection()
        args.freeze.parent.mkdir(parents=True, exist_ok=True)
        with args.freeze.open("x", encoding="utf-8") as stream:
            json.dump(selection, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print(f"Froze {selection['selected_method']} and the Stage 6 ratios in {args.freeze.name}.")
        return
    run(args.output_dir, args.freeze)


if __name__ == "__main__":
    main()
