"""Document sleep annotations and prepare native EESM19 development windows."""

import argparse
import csv
import hashlib
import io
import json
import math
import statistics
import struct
from decimal import Decimal

from src.impedance import ROOT, load_config
from src.stage_eesm19 import BASE, fetch_range, fetch_small


DATA_DIR = ROOT / "data" / "eesm19"
SCORING_DIR = DATA_DIR / "scoring"
RESULTS_DIR = ROOT / "results"
MANIFEST = RESULTS_DIR / "eesm19_segments.csv"


def linear_detrend(samples):
    """Return residuals, midpoint offset and slope per sample of an affine fit."""
    if len(samples) < 2 or not all(math.isfinite(value) for value in samples):
        raise ValueError("Linear detrending requires at least two finite samples")
    center = (len(samples) - 1) / 2
    offset = statistics.fmean(samples)
    centered = [value - offset for value in samples]
    sample_indices = [index - center for index in range(len(samples))]
    slope = math.fsum(index * value for index, value in zip(sample_indices, centered))
    slope /= math.fsum(index * index for index in sample_indices)
    residual = [value - slope * index for index, value in zip(sample_indices, centered)]
    return residual, offset, slope


def read_development_window(row):
    if row["split"] != "development":
        raise ValueError("Waveform QC is restricted to the development split")
    path = DATA_DIR / f"{row['segment_id']}.csv"
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != row["local_csv_sha256"]:
        raise ValueError(f"Sample hash differs from the staging manifest for {path.name}")
    first = int(row["first_native_sample"])
    end = int(row["end_native_sample_exclusive"])
    samples = []
    reader = csv.DictReader(io.StringIO(payload.decode("utf-8")))
    for index, sample in enumerate(reader, first):
        if int(sample["native_sample_index"]) != index:
            raise ValueError(f"Native sample index gap in {path.name}")
        samples.append(float(sample["eeg_uV"]))
    if len(samples) != end - first:
        raise ValueError(f"Unexpected sample count for {path.name}")
    return samples


def development_statistics(row):
    samples = read_development_window(row)
    residual, offset, slope = linear_detrend(samples)
    _, residual_offset, residual_slope = linear_detrend(residual)
    rate = float(row["sample_hz"])
    if abs(residual_offset) > 1e-9 or abs(residual_slope * rate) > 1e-9:
        raise ValueError(f"Residual DC or slope exceeds 1e-9 for {row['segment_id']}")
    return {
        "evidence": "recorded_development_availability_qc",
        "segment_id": row["segment_id"],
        "participant": row["participant"],
        "sample_count": len(samples),
        "raw_mean_uV": offset,
        "raw_population_sd_uV": statistics.pstdev(samples),
        "raw_fitted_slope_uV_per_s": slope * rate,
        "detrended_mean_uV": residual_offset,
        "detrended_population_sd_uV": statistics.pstdev(residual),
        "detrended_fitted_slope_uV_per_s": residual_slope * rate,
    }


def reference_statistics(row):
    samples = read_development_window(row)
    payload = (SCORING_DIR / f"{row['participant']}_native_uV.fdt").read_bytes()
    if hashlib.sha256(payload).hexdigest() != row["range_sha256"]:
        raise ValueError(f"Native range hash differs from the staging manifest for {row['participant']}")
    # Release 1.0.2 acq-PSG_channels.tsv lists ELA first of 25 channels.
    frames = struct.Struct("<25f")
    if row["channel"] != "ELA" or len(payload) != frames.size * len(samples):
        raise ValueError("Expected 25-channel EESM19 PSG native frames with ELA first")
    spatial_means = []
    finite_counts = []
    for expected_ela, frame in zip(samples, frames.iter_unpack(payload), strict=True):
        if expected_ela != frame[0]:
            raise ValueError(f"Staged ELA values differ from native frames for {row['participant']}")
        finite = [value for value in frame if math.isfinite(value)]
        spatial_means.append(statistics.fmean(finite))
        finite_counts.append(len(finite))
    return {
        "evidence": "recorded_development_native_frame_qc",
        "segment_id": row["segment_id"],
        "participant": row["participant"],
        "sample_count": len(samples),
        "native_channel_count": 25,
        "min_finite_channels": min(finite_counts),
        "max_finite_channels": max(finite_counts),
        "finite_spatial_mean_temporal_mean_uV": statistics.fmean(spatial_means),
        "finite_spatial_mean_temporal_sd_uV": statistics.pstdev(spatial_means),
        "range_sha256": row["range_sha256"],
    }


def stage_for_window(payload, scorer, levels, first, end):
    """Collect every scorer epoch that overlaps the window, in recording time."""
    labels = []
    overlap_start = []
    covered = Decimal(0)
    previous_end = first
    time_tolerance = Decimal("0.000001")
    reader = csv.DictReader(io.StringIO(payload.decode("utf-8-sig")), delimiter="\t")
    for event in reader:
        onset = Decimal(event["onset"])
        overlap_first = max(first, onset)
        overlap_end = min(end, onset + Decimal(event["duration"]))
        if overlap_end <= overlap_first:
            continue
        if overlap_first < previous_end - time_tolerance:
            raise ValueError(f"Overlapping or out-of-order epochs in scorer {scorer}")
        covered += overlap_end - max(overlap_first, previous_end)
        previous_end = overlap_end
        code = event[f"Scoring{scorer}"].strip()
        if code and code[0].isdigit():
            code = f"s{code}"
        labels.append(levels.get(code, "Unscored"))
        overlap_start.append(onset)
    stage_names = ";".join(dict.fromkeys(labels)) or "Unscored"
    full_coverage = covered >= end - first - time_tolerance
    return stage_names, covered, full_coverage, ";".join(str(value) for value in overlap_start)


def scoring_name(row, scorer):
    return f"{row['participant']}_{row['session']}_task-sleep_acq-scoring{scorer}_events.tsv"


def annotation_summary(row, sidecar, sidecar_sha256):
    rate = Decimal(row["sample_hz"])
    first = Decimal(row["first_native_sample"]) / rate
    end = Decimal(row["end_native_sample_exclusive"]) / rate
    result = {
        "evidence": "official_scoring_metadata",
        "segment_id": row["segment_id"],
        "participant": row["participant"],
        "split": row["split"],
        "first_s": first,
        "end_s_exclusive": end,
        "scoring_sidecar_sha256": sidecar_sha256,
    }
    for scorer in (1, 2):
        name = scoring_name(row, scorer)
        payload = (SCORING_DIR / name).read_bytes()
        levels = sidecar[f"Scoring{scorer}"]["levels"]
        stage, covered, full_coverage, onsets = stage_for_window(payload, scorer, levels, first, end)
        result.update({
            f"scorer{scorer}_stage": stage,
            f"scorer{scorer}_annotated_s": covered,
            f"scorer{scorer}_full_coverage": full_coverage,
            f"scorer{scorer}_epoch_onsets_s": onsets,
            f"scorer{scorer}_source_sha256": hashlib.sha256(payload).hexdigest(),
        })
    result["agreed_wake"] = all(result[f"scorer{scorer}_stage"] == "Wake"
                                and result[f"scorer{scorer}_full_coverage"] for scorer in (1, 2))
    return result


def write_table(name, rows):
    with (RESULTS_DIR / name).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def fetch_inputs(rows):
    config = load_config(ROOT / "configs" / "eesm19.json")
    dataset_url = f"{BASE}/{config['dataset']}"
    description = json.loads(fetch_small(f"{dataset_url}/dataset_description.json"))
    if not description["DatasetDOI"].endswith(f".v{config['release']}"):
        raise ValueError("The OpenNeuro S3 release does not match the configured release")
    SCORING_DIR.mkdir(parents=True, exist_ok=True)
    sidecar_name = "task-sleep_events.json"
    (SCORING_DIR / sidecar_name).write_bytes(fetch_small(f"{dataset_url}/{sidecar_name}"))
    for row in rows:
        participant, session = row["participant"], row["session"]
        for scorer in (1, 2):
            name = scoring_name(row, scorer)
            url = f"{dataset_url}/{participant}/{session}/eeg/{name}"
            (SCORING_DIR / name).write_bytes(fetch_small(url))
        if row["split"] == "development":
            start = int(row["range_start_byte"])
            length = int(row["range_end_byte_inclusive"]) - start + 1
            payload, _, _ = fetch_range(row["range_source_url"], start, length, row["range_source_etag"])
            if hashlib.sha256(payload).hexdigest() != row["range_sha256"]:
                raise ValueError(f"Fetched native range differs from the staging manifest for {participant}")
            (SCORING_DIR / f"{participant}_native_uV.fdt").write_bytes(payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="Retrieve official annotations and bounded development frames")
    args = parser.parse_args()
    with MANIFEST.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if args.fetch:
        fetch_inputs(rows)
    sidecar_bytes = (SCORING_DIR / "task-sleep_events.json").read_bytes()
    sidecar_hash = hashlib.sha256(sidecar_bytes).hexdigest()
    sidecar = json.loads(sidecar_bytes)
    labels = [annotation_summary(row, sidecar, sidecar_hash) for row in rows]
    development = [row for row in rows if row["split"] == "development"]
    statistics_rows = [development_statistics(row) for row in development]
    reference_rows = [reference_statistics(row) for row in development]
    write_table("eesm19_stage_labels.csv", labels)
    write_table("eesm19_development_qc.csv", statistics_rows)
    write_table("eesm19_reference_qc.csv", reference_rows)
    for label in labels:
        print(f"{label['participant']}: {label['scorer1_stage']} / {label['scorer2_stage']}, "
              f"agreed wake: {label['agreed_wake']}")
    for row in statistics_rows:
        print(f"{row['participant']}: raw mean {row['raw_mean_uV']:.3f} uV, "
              f"raw SD {row['raw_population_sd_uV']:.3f} uV, "
              f"detrended SD {row['detrended_population_sd_uV']:.3f} uV")


if __name__ == "__main__":
    main()
