"""Stage 4 development-only recorded spectra and coherent probe comparison."""

import argparse
import cmath
import csv
import math
import statistics
from pathlib import Path

from src.acquisition import front_end_response
from src.eesm19_qc import MANIFEST, linear_detrend, read_development_window
from src.impedance import ROOT, circuit_impedances, load_config, phase_degrees, tone_samples
from src.noise import boxcar_amplitude
from src.spectrum import fft


SETTINGS = ROOT / "configs" / "eesm19_frequency.json"


def periodogram(samples, sample_hz):
    """Return signed frequency bins and a rectangular, two-sided density in units²/Hz."""
    if len(samples) < 2 or sample_hz <= 0:
        raise ValueError("Periodogram requires at least two samples and a positive sample rate")
    size = 1 << (len(samples) - 1).bit_length()
    frequencies = [(i if i < size // 2 else i - size) * sample_hz / size for i in range(size)]
    powers = [abs(value) ** 2 / (sample_hz * len(samples))
              for value in fft(list(samples) + [0.0] * (size - len(samples)))]
    return frequencies, powers


def mean_spectra(spectra):
    return [statistics.fmean(powers) for powers in zip(*spectra, strict=True)]


def bands_from_psd(frequencies, powers, bands):
    width = frequencies[1] - frequencies[0]
    return {band: width * math.fsum(power for frequency, power in zip(frequencies, powers, strict=True)
                                   if low <= abs(frequency) < high)
            for band, (low, high) in bands.items()}


def checked_parseval(samples, powers, width, tolerance):
    variance = statistics.pvariance(samples)
    mean_square = statistics.fmean(value * value for value in samples)
    integral = width * math.fsum(powers)
    relative_error = abs(integral - mean_square) / max(mean_square, 1e-30)
    if relative_error > tolerance:
        raise ValueError(f"Periodogram violates Parseval: relative error {relative_error:g}")
    return {"mean_uV": statistics.fmean(samples), "variance_uV2": variance,
            "mean_square_uV2": mean_square, "integrated_psd_uV2": integral,
            "parseval_relative_error": relative_error}


def recorded_participants(settings, sample_hz, window_samples):
    release = load_config(ROOT / "configs" / "eesm19.json")
    with MANIFEST.open(encoding="utf-8", newline="") as stream:
        records = [row for row in csv.DictReader(stream) if row["split"] == "development"]
    with MANIFEST.with_name("eesm19_stage_labels.csv").open(encoding="utf-8", newline="") as stream:
        wake_ids = {row["segment_id"] for row in csv.DictReader(stream)
                    if row["split"] == "development" and row["agreed_wake"] == "True"}
    if [row["participant"] for row in records] != release["development"]:
        raise ValueError("The staging manifest differs from the fixed development split")
    fold_size = round(settings["fold_seconds"] * sample_hz)
    if fold_size % window_samples:
        raise ValueError("PSD folds must contain an exact number of lock-in windows")

    participants = []
    validation = []
    for row in records:
        if row["segment_id"] not in wake_ids or float(row["sample_hz"]) != sample_hz:
            raise ValueError(f"Expected scorer-confirmed Wake at the native analysis rate: {row['segment_id']}")
        samples, _, _ = linear_detrend(read_development_window(row))
        fold_count, remainder = divmod(len(samples), fold_size)
        if remainder or fold_count < 2:
            raise ValueError("The development signal must contain at least two full PSD folds")
        spectra = []
        identity = {"participant": row["participant"], "segment_id": row["segment_id"]}
        first_sample = int(row["first_native_sample"])
        for fold in range(fold_count):
            start = fold * fold_size
            fold_samples = samples[start:start + fold_size]
            frequencies, powers = periodogram(fold_samples, sample_hz)
            spectra.append(powers)
            width_hz = frequencies[1] - frequencies[0]
            validation.append({"evidence": "recorded_development_psd", **identity,
                               "fold": fold + 1, "first_native_sample": first_sample + start,
                               "sample_count": fold_size, "dft_bin_hz": width_hz,
                               **checked_parseval(fold_samples, powers, width_hz,
                                                  settings["parseval_relative_tolerance"])})
        average_psd = mean_spectra(spectra)
        validation.append({"evidence": "recorded_development_psd", **identity,
                           "fold": "all", "first_native_sample": first_sample,
                           "sample_count": len(samples), "dft_bin_hz": width_hz,
                           **checked_parseval(samples, average_psd, width_hz,
                                              settings["parseval_relative_tolerance"])})
        start = window_samples - 1
        band_frequencies, band_powers = periodogram(samples[start:], sample_hz)
        bands = bands_from_psd(band_frequencies, band_powers, settings["bands_hz"])
        if min(bands.values()) <= 0:
            raise ValueError(f"No measurable power in one or more EEG bands for {row['segment_id']}")
        participants.append({**identity, "samples": samples, "sample_start": first_sample,
                             "fold_size": fold_size, "psd": average_psd, "frequencies": frequencies,
                             "fold_psd": spectra, "band_power": bands})
    return participants, validation


def rolling_iq_cleanup(samples, references):
    """Causal trailing-window lock-in and tone subtraction, starting at N−1."""
    window = len(references)
    history = [0j] * window
    running_sum = 0j
    estimates = []
    cleaned = []
    for index, value in enumerate(samples):
        position = index % window
        mixer = value * references[position]
        running_sum += mixer - history[position]
        history[position] = mixer
        if index >= window - 1:
            phasor = running_sum * (2 / window)
            estimates.append(phasor)
            cleaned.append(value - (phasor * references[position].conjugate()).real)
    return estimates, cleaned


def comparison_metrics(participant, baseline, settings, probe_hz, adc_probe):
    sample_hz, window = baseline["sample_hz"], baseline["average_samples"]
    references = [cmath.exp(-1j * math.tau * probe_hz * index / sample_hz) for index in range(window)]
    samples = participant["samples"]
    probe = tone_samples(adc_probe, sample_hz, probe_hz, len(samples))
    added = [sample + tone for sample, tone in zip(samples, probe, strict=True)]
    estimates, cleaned = rolling_iq_cleanup(added, references)
    _, cleaned_background = rolling_iq_cleanup(samples, references)
    residue = [value - original for value, original in zip(cleaned, cleaned_background, strict=True)]
    peak_probe_residue = max(abs(value) for value in residue)
    if peak_probe_residue > settings["coherent_cleanup_absolute_tolerance_uv"]:
        raise ValueError(f"Stationary clean probe did not cancel at {probe_hz} Hz on complete windows")
    raw = samples[window - 1:]
    rms_distortion = math.sqrt(statistics.fmean((a - b) ** 2 for a, b in zip(cleaned, raw, strict=True)))
    frequencies, powers = periodogram(cleaned, sample_hz)
    output_bands = bands_from_psd(frequencies, powers, settings["bands_hz"])
    errors = [value - adc_probe for value in estimates[::window]]
    return errors, {
        "cleanup_waveform_error_rms_uV": rms_distortion,
        "cleanup_waveform_error_pct": 100 * rms_distortion / math.sqrt(statistics.fmean(value * value for value in raw)),
        "cleanup_stationary_probe_residue_peak_uV": peak_probe_residue,
        **{f"{band}_input_uV2": power for band, power in participant["band_power"].items()},
        **{f"{band}_output_uV2": power for band, power in output_bands.items()},
        **{f"{band}_change_db": 10 * math.log10(power / participant["band_power"][band])
           for band, power in output_bands.items()},
    }


def empirical_metrics(errors, adc_probe_peak):
    mean = sum(errors) / len(errors)
    average_power = statistics.fmean(abs(error) ** 2 for error in errors)
    variance = statistics.fmean(abs(error - mean) ** 2 for error in errors)
    worst = max(map(abs, errors))
    return {"nonoverlap_windows": len(errors), "empirical_rms_adc_uV": math.sqrt(average_power),
            "empirical_relative_rms_pct": 100 * math.sqrt(average_power) / adc_probe_peak,
            "empirical_centered_variance_adc_uV2": variance,
            "empirical_bias_magnitude_adc_uV": abs(mean), "empirical_worst_adc_uV": worst,
            "empirical_relative_worst_pct": 100 * worst / adc_probe_peak}


def spectrum_scan(participants, baseline, settings):
    sample_hz, window = baseline["sample_hz"], baseline["average_samples"]
    frequencies = participants[0]["frequencies"]
    width = frequencies[1] - frequencies[0]
    scan_rows = []
    fold_rows = []
    protected_bands = ("alpha", "beta")
    threshold = settings["maximum_absolute_protected_band_change_db"]
    bands = list(settings["bands_hz"])
    for probe_hz in range(settings["minimum_probe_hz"], settings["maximum_probe_hz"] + 1, settings["step_hz"]):
        response = front_end_response(probe_hz, baseline["oversample_hz"], baseline["front_end_cutoff_hz"])
        _, path = circuit_impedances(baseline, probe_hz)
        input_probe = path * baseline["probe_current_peak_a"] * 1e6
        adc_probe = input_probe * response
        adc_peak = abs(adc_probe)
        cycles = window * probe_hz / sample_hz
        coherent = math.isclose(cycles, round(cycles), rel_tol=0, abs_tol=1e-12)
        mains = probe_hz in settings["excluded_mains_hz"]
        shared = {"probe_hz": probe_hz, "coherent": coherent, "excluded_mains": mains,
                  "nominal_50_hz_coherent": window * 50 % sample_hz == 0,
                  "alpha_8_to_12_hz": 8 <= probe_hz <= 12,
                  "alpha_second_harmonic_16_to_24_hz": 16 <= probe_hz <= 24,
                  "input_probe_peak_uV": abs(input_probe), "front_end_gain": abs(response),
                  "front_end_phase_deg": phase_degrees(response), "adc_probe_peak_uV": adc_peak}
        weights = [4 * width * boxcar_amplitude(frequency - probe_hz, sample_hz, window) ** 2
                   for frequency in frequencies]
        participant_rows = []
        all_errors = []
        for participant in participants:
            fold_powers = [math.fsum(density * weight for density, weight in zip(spectrum, weights, strict=True))
                           for spectrum in participant["fold_psd"]]
            predicted_power = statistics.fmean(fold_powers)
            row = {"evidence": "prediction_from_recorded_development_psd",
                   "participant": participant["participant"], "segment_id": participant["segment_id"], **shared,
                   "predicted_power_adc_uV2": predicted_power, "predicted_rms_adc_uV": math.sqrt(predicted_power),
                   "predicted_relative_rms_pct": 100 * math.sqrt(predicted_power) / adc_peak}
            if coherent:
                errors, preservation = comparison_metrics(participant, baseline, settings, probe_hz, adc_probe)
                all_errors.extend(errors)
                empirical = empirical_metrics(errors, adc_peak)
                row.update({**empirical, **preservation, "replay_evidence": "simulated_probe_on_recorded_development_eeg",
                            "empirical_to_predicted_rms_ratio": empirical["empirical_rms_adc_uV"] / math.sqrt(predicted_power),
                            "protected_band_screen": all(abs(preservation[f"{band}_change_db"]) <= threshold
                                                         for band in protected_bands)})
                windows_per_fold = participant["fold_size"] // window
                for index in range(len(fold_powers)):
                    fold_prediction = statistics.fmean(power for fold, power in enumerate(fold_powers) if fold != index)
                    fold_errors = errors[index * windows_per_fold:(index + 1) * windows_per_fold]
                    fold_empirical = empirical_metrics(fold_errors, adc_peak)
                    fold_rows.append({"evidence": "disjoint_development_block_comparison",
                                      "participant": participant["participant"], "segment_id": participant["segment_id"],
                                      "validation_fold": index + 1, **shared,
                                      "validation_first_native_sample": participant["sample_start"] + index * participant["fold_size"],
                                      "psd_training_samples": (len(fold_powers) - 1) * participant["fold_size"],
                                      "predicted_power_adc_uV2": fold_prediction, "predicted_rms_adc_uV": math.sqrt(fold_prediction),
                                      "predicted_relative_rms_pct": 100 * math.sqrt(fold_prediction) / adc_peak,
                                      **fold_empirical,
                                      "empirical_to_predicted_rms_ratio": fold_empirical["empirical_rms_adc_uV"] / math.sqrt(fold_prediction)})
            participant_rows.append(row)
        avg_power = statistics.fmean(row["predicted_power_adc_uV2"] for row in participant_rows)
        pooled = {"evidence": "prediction_from_recorded_development_psd", "participant": "development_equal_power",
                  "segment_id": "two_fixed_Wake_windows", **shared, "predicted_power_adc_uV2": avg_power,
                  "predicted_rms_adc_uV": math.sqrt(avg_power), "predicted_relative_rms_pct": 100 * math.sqrt(avg_power) / adc_peak}
        if coherent:
            if len(all_errors) != len(participant_rows) * participant_rows[0]["nonoverlap_windows"]:
                raise ValueError("Equal-power pooling requires equal empirical window counts")
            empirical = empirical_metrics(all_errors, adc_peak)
            pooled.update({**empirical, "empirical_to_predicted_rms_ratio": empirical["empirical_rms_adc_uV"] / math.sqrt(avg_power),
                           "replay_evidence": "simulated_probe_on_recorded_development_eeg",
                           "cleanup_waveform_error_rms_uV": math.sqrt(statistics.fmean(
                               row["cleanup_waveform_error_rms_uV"] ** 2 for row in participant_rows)),
                           "cleanup_stationary_probe_residue_peak_uV": max(row["cleanup_stationary_probe_residue_peak_uV"]
                                                                            for row in participant_rows),
                           "protected_band_screen": all(row["protected_band_screen"] for row in participant_rows),
                           "worst_absolute_protected_band_change_db": max(abs(row[f"{band}_change_db"])
                                                                           for row in participant_rows for band in protected_bands)})
            for band in bands:
                power_in = statistics.fmean(row[f"{band}_input_uV2"] for row in participant_rows)
                power_out = statistics.fmean(row[f"{band}_output_uV2"] for row in participant_rows)
                pooled.update({f"{band}_input_uV2": power_in, f"{band}_output_uV2": power_out,
                               f"{band}_change_db": 10 * math.log10(power_out / power_in)})
        for row in (*participant_rows, pooled):
            row["eligible_under_screen"] = coherent and not mains and row.get("protected_band_screen", False)
        scan_rows.extend((*participant_rows, pooled))
    return scan_rows, fold_rows


def write_table(path, rows):
    columns = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def run(baseline_path, settings_path, output_dir, figure_dir):
    from src.eesm19_frequency_figure import draw_scan

    baseline, settings = load_config(baseline_path), load_config(settings_path)
    participants, validation = recorded_participants(settings, baseline["sample_hz"], baseline["average_samples"])
    output_dir.mkdir(parents=True, exist_ok=True)
    figure_dir.mkdir(parents=True, exist_ok=True)
    scan, folds = spectrum_scan(participants, baseline, settings)
    psd = [{"evidence": "recorded_development_psd", "participant": participant["participant"],
            "segment_id": participant["segment_id"], "signed_frequency_hz": frequency,
            "two_sided_psd_uV2_per_hz": power}
           for participant in participants
           for frequency, power in sorted(zip(participant["frequencies"], participant["psd"], strict=True))]
    for name, data in (("eesm19_psd.csv", psd), ("eesm19_psd_validation.csv", validation),
                       ("eesm19_frequency_scan.csv", scan), ("eesm19_frequency_folds.csv", folds)):
        write_table(output_dir / name, data)
    draw_scan(figure_dir / "eesm19_frequency_scan.svg", scan, settings)
    return scan, folds, validation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", default=ROOT / "configs" / "baseline.json", type=Path)
    parser.add_argument("--settings", default=SETTINGS, type=Path)
    parser.add_argument("--output-dir", default=ROOT / "results", type=Path)
    parser.add_argument("--figure-dir", default=ROOT / "figures", type=Path)
    args = parser.parse_args()
    scan, folds, validation = run(args.baseline, args.settings, args.output_dir, args.figure_dir)
    pool = [row for row in scan if row["participant"] == "development_equal_power"]
    print(f"PSD Parseval max relative error: {max(row['parseval_relative_error'] for row in validation):.3g}")
    print(f"Scanned {len(pool)} frequencies, compared {len(folds)} disjoint within-participant blocks")
    for row in pool:
        if row["coherent"]:
            print(f"{row['probe_hz']:2} Hz: predicted / empirical RMS {row['predicted_relative_rms_pct']:.3f}% / "
                  f"{row['empirical_relative_rms_pct']:.3f}%, worst alpha/beta power change "
                  f"{row['worst_absolute_protected_band_change_db']:.3f} dB, eligible={row['eligible_under_screen']}")


if __name__ == "__main__":
    main()
