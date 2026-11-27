"""Recalculate lock-in noise rankings using explicit amplifier anchors and stresses."""

import argparse
import csv
import math
from collections import defaultdict
from pathlib import Path
from statistics import fmean

from src.impedance import DEFAULT_CONFIG, ROOT, load_config
from src.noise import amplifier_density_v_per_sqrt_hz, input_noise_powers
from src.recording_checks import write_table
from src.stage4_decision import compare_candidates


TI_OUTPUT_RATE_HZ = 500
TI_DECIMATION = 2048
TI_RMS_V = 0.20e-6
XU_RMS_V = 0.8e-6
XU_BAND_WIDTH_HZ = 100 - 0.5


def sinc3_enbw_hz(output_rate=TI_OUTPUT_RATE_HZ, decimation=TI_DECIMATION):
    """One-sided equivalent bandwidth of three cascaded unit-gain boxcars."""
    taps = [1]
    for _ in range(3):
        running = 0
        result = []
        for index in range(len(taps) + decimation - 1):
            if index < len(taps):
                running += taps[index]
            if decimation <= index < len(taps) + decimation:
                running -= taps[index-decimation]
            result.append(running)
        taps = result
    if sum(taps) != decimation**3:
        raise RuntimeError("The sinc filter must have unit normalized DC gain")
    return output_rate*decimation*sum(value**2 for value in taps)/(2*decimation**6)


def noise_profiles(config):
    return [
        ("no_extra_amplifier", 0.0, 0.0),
        ("ti_ads1299_white_equivalent", TI_RMS_V / math.sqrt(sinc3_enbw_hz()), 0.0),
        ("xu_active_eeg_white_equivalent", XU_RMS_V / math.sqrt(XU_BAND_WIDTH_HZ), 0.0),
        ("stress_white", amplifier_density_v_per_sqrt_hz(config), 0.0),
        ("stress_with_stage5_flicker", amplifier_density_v_per_sqrt_hz(config), 25.0),
    ]


def read_table(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def fold_backgrounds(folds, expected_frequencies, participants):
    results = defaultdict(list)
    identities = set()
    for row in folds:
        frequency = int(row["probe_hz"])
        identity = frequency, row["participant"], int(row["validation_fold"])
        if (frequency not in expected_frequencies or row["participant"] not in participants
                or identity[2] not in {1, 2, 3} or identity in identities):
            raise ValueError(f"Unexpected or duplicate development fold: {identity}")
        identities.add(identity)
        results[frequency].append(float(row["empirical_relative_rms_pct"]))
    if any(len(results[f]) != 3*len(participants) for f in expected_frequencies):
        raise ValueError("Need three validation folds from both development participants for every coherent frequency")
    return results


def sensitivity_rows(config, candidates, folds):
    settings = config["synthetic"]
    start, stop = settings["eeg_1_over_f_band_hz"]
    eeg_weight = settings["eeg_1_over_f_input_rms_v"]**2 / math.log(stop/start)
    input_rate = config["oversample_hz"]
    profiles = noise_profiles(config)
    unit_density = 1e-9
    spectra = {
        f: (
            input_noise_powers(lambda hz: eeg_weight/hz, config, f, (start, stop), .025)[1],
            {corner: input_noise_powers(lambda hz: unit_density**2*(1+corner/max(hz, 1)),
                                       config, f, (0, 1, input_rate/2), .05)[1]
             for corner in {profile[2] for profile in profiles}},
        )
        for f in (candidate["probe_hz"] for candidate in candidates)
    }
    output = []
    for label, density, corner in profiles:
        additions = []
        for candidate in candidates:
            f = candidate["probe_hz"]
            adc_probe = candidate["adc_probe_peak_uv"]
            eeg_power, unit_amp_powers = spectra[f]
            amp_power = unit_amp_powers[corner] * (density/unit_density)**2
            rms_uv = {
                "amplifier": math.sqrt(amp_power)*1e6,
                "synthetic_eeg": math.sqrt(eeg_power)*1e6,
                "hum": candidate["hum_0p1mv_hypothetical_rms_pct"]*adc_probe/100,
            }
            fractions = {source: 100*err/adc_probe for source, err in rms_uv.items()}
            synthetic_sum = math.hypot(*fractions.values())
            recorded = candidate["predicted_relative_rms_pct"]
            amp = fractions["amplifier"]
            added = math.hypot(recorded, amp)
            if label == "stress_white" and not math.isclose(
                added, candidate["recorded_plus_extra_amplifier_hypothetical_rms_pct"], rel_tol=1e-10
            ):
                raise RuntimeError(f"Stress reproducer disagrees with prior white-only rank at {f} Hz")
            row = {
                "evidence": "analytical_stationary_sensitivity_with_recorded_psd_comparator",
                "amplifier_profile": label,
                "amplifier_white_input_nv_per_sqrt_hz": density*1e9,
                "assumed_flicker_corner_hz": corner,
                "flicker_regularization_hz": 1 if corner else None,
                "probe_hz": f,
                "adc_probe_peak_uv": adc_probe,
                "eligible_under_development_screen": candidate["eligible"],
                "window_samples": config["average_samples"],
                "hum_frequency_hz": settings["hum_hz"],
                "hum_assumed_input_peak_uv": 100,
                **{f"{source}_rms_adc_uv": value for source,value in rms_uv.items()},
                **{f"{source}_relative_rms_pct": value for source,value in fractions.items()},
                "synthetic_largest_source_by_power": max(fractions, key=fractions.get),
                "synthetic_total_rms_adc_uv": synthetic_sum*adc_probe/100,
                "synthetic_total_relative_rms_pct": synthetic_sum,
                "synthetic_amplifier_power_share_pct": 100*(amp/synthetic_sum)**2,
                "recorded_delivery_relative_rms_pct": recorded,
                "recorded_delivery_plus_extra_amp_relative_rms_pct": added,
                "recorded_delivery_plus_extra_amp_and_hum_relative_rms_pct": math.hypot(
                    added, fractions["hum"],
                ),
                "recorded_only_empirical_fold_min_pct": min(folds[f]),
                "recorded_only_empirical_fold_max_pct": max(folds[f]),
                "empirical_development_folds": len(folds[f]),
                "synthetic_hum_peak_uv_equal_to_eeg_rms_error": 100*fractions["synthetic_eeg"]/fractions["hum"],
                "synthetic_amp_white_density_equal_to_eeg_nv_per_sqrt_hz": math.sqrt(eeg_power/unit_amp_powers[0]),
            }
            additions.append(row)
        for field, label in (
            ("synthetic_total_relative_rms_pct", "synthetic_total_rank"),
            ("recorded_delivery_plus_extra_amp_relative_rms_pct", "recorded_plus_extra_amp_rank"),
            ("recorded_delivery_plus_extra_amp_and_hum_relative_rms_pct", "recorded_plus_extra_amp_and_hum_rank"),
        ):
            eligible = [row for row in additions if row["eligible_under_development_screen"]]
            ranks = {row["probe_hz"]: rank
                     for rank,row in enumerate(sorted(eligible,key=lambda row:row[field]),1)}
            for row in additions:
                row[label] = ranks.get(row["probe_hz"])
        output.extend(additions)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--scan", type=Path, default=ROOT / "results" / "eesm19_frequency_scan.csv")
    parser.add_argument("--folds", type=Path, default=ROOT / "results" / "eesm19_frequency_folds.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    config = load_config(args.config)
    scan_settings = load_config(ROOT / "configs" / "eesm19_frequency.json")
    participants = load_config(ROOT / "configs" / "eesm19.json")["development"]
    tolerance = load_config(ROOT / "configs" / "drawback_preflight.json")["cutoff_tolerance_fraction"]
    candidates = compare_candidates(read_table(args.scan), config, scan_settings, participants, tolerance)
    folds = fold_backgrounds(read_table(args.folds), {row["probe_hz"] for row in candidates}, participants)
    rows = sensitivity_rows(config, candidates, folds)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    path = args.output_dir / "stage9_noise_sensitivity.csv"
    write_table(path, rows)
    print(f"TI sinc³ one-sided ENBW: {sinc3_enbw_hz():.6f} Hz.")
    for row in rows:
        if row["recorded_plus_extra_amp_rank"] == 1:
            print(f"{row['amplifier_profile']}: eligible minimum {row['probe_hz']} Hz, "
                  f"{row['recorded_delivery_plus_extra_amp_relative_rms_pct']:.4f}% RMS.")
    print(f"Saved {len(rows)} scenario rows to {path}.")


if __name__ == "__main__":
    main()
