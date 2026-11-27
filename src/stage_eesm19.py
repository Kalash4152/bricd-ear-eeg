"""Stage a bounded native EEG segment from each configured EESM19 participant."""

import csv
import hashlib
import io
import json
import math
import struct
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

from src.impedance import ROOT, load_config


BASE = "https://s3.amazonaws.com/openneuro.org"


def fetch_small(url):
    with urlopen(url, timeout=25) as response:
        content = response.read(65537)
    if len(content) > 65536:
        raise ValueError(f"Metadata exceeds 64 KiB at {url}")
    return content


def fetch_range(url, start, length, version=None):
    end = start + length - 1
    headers = {"Range": f"bytes={start}-{end}"}
    if version is not None:
        headers["If-Match"] = version
    with urlopen(Request(url, headers=headers), timeout=25) as response:
        if response.status != 206 or not response.headers["Content-Range"].startswith(f"bytes {start}-{end}/"):
            raise ValueError(f"Server did not honor the bounded byte range at {url}")
        payload = response.read(length + 1)
        if len(payload) != length:
            raise ValueError(f"Incomplete byte range at {url}")
        return payload, response.headers["ETag"], response.headers.get("x-amz-version-id", "")


def mat_tag(header, offset):
    kind, length = struct.unpack_from("<2I", header, offset)
    small_length = kind >> 16
    if small_length:
        return kind & 0xFFFF, small_length, offset + 4, offset + 8
    return kind, length, offset + 8, offset + 8 + ((length + 7) // 8) * 8


def mat_record_layout(header, read_header):
    """Read EESM19's uncompressed little-endian EEGLAB MAT v5 data header."""
    if not header.startswith(b"MATLAB 5.0 MAT-file") or header[126:128] != b"IM":
        raise ValueError("Expected an uncompressed little-endian MATLAB v5 header")
    cursor = 128
    chunk_start = 0
    scalars = {}
    mat_numbers = {1: "b", 2: "B", 3: "h", 4: "H", 5: "i", 6: "I", 7: "f", 9: "d"}
    for _ in range(40):
        if cursor + 128 > chunk_start + len(header):
            chunk_start = cursor
            header = read_header(chunk_start, 1024)
        kind, _, flags, next_element = mat_tag(header, cursor - chunk_start)
        cursor = chunk_start + next_element
        if kind != 14:
            raise ValueError(f"Unsupported top-level MAT element type {kind}")
        _, _, _, dimensions = mat_tag(header, flags)
        _, dims_size, dims, name = mat_tag(header, dimensions)
        _, name_size, label, values = mat_tag(header, name)
        variable = header[label:label + name_size]
        if variable in (b"srate", b"nbchan", b"pnts"):
            data_type, scalar_length, start, _ = mat_tag(header, values)
            if data_type not in mat_numbers or scalar_length != struct.calcsize(mat_numbers[data_type]):
                raise ValueError(f"Expected numeric MAT scalar for {variable.decode()}")
            scalars[variable] = struct.unpack_from(f"<{mat_numbers[data_type]}", header, start)[0]
        if variable == b"data":
            if b"srate" not in scalars or dims_size != 8:
                raise ValueError("Missing sample rate or two-dimensional sample array")
            channels, samples = struct.unpack_from("<2i", header, dims)
            data_type, data_length, start, _ = mat_tag(header, values)
            formats = {7: "f", 9: "d"}
            if data_type not in formats:
                if data_type in (4, 16, 17) and b"nbchan" in scalars and b"pnts" in scalars:
                    return scalars[b"srate"], int(scalars[b"nbchan"]), int(scalars[b"pnts"]), 0, "f"
                raise ValueError(f"Unsupported MAT sample type {data_type}")
            sample_format = formats[data_type]
            if data_length != channels * samples * struct.calcsize(sample_format):
                raise ValueError("MAT data size does not match the sample dimensions")
            return scalars[b"srate"], channels, samples, chunk_start + start, sample_format
    raise ValueError("MAT sample array not found in the first 40 variables")


def acquire_segment(dataset_url, subject, session, config, channel_count):
    record = f"{subject}_{session}_task-sleep_acq-PSG_eeg"
    url = f"{dataset_url}/{subject}/{session}/eeg/{record}.set"
    header, etag, version = fetch_range(url, 0, 65536)
    rate, channels, total, data_offset, sample_format = mat_record_layout(
        header, lambda start, length: fetch_range(url, start, length, etag)[0]
    )
    if channels != channel_count or rate != config["expected_sample_hz"]:
        raise ValueError(f"MAT and BIDS sampling characteristics differ for {record}")
    first_sample = round(rate * config["start_seconds"])
    count = round(rate * config["duration_seconds"])
    if first_sample + count > total:
        raise ValueError(f"Requested segment exceeds the recording for {record}")
    columns = struct.Struct(f"<{channels}{sample_format}")
    start = data_offset + first_sample * columns.size
    if not data_offset:
        url = url.removesuffix(".set") + ".fdt"
    payload, payload_etag, payload_version = fetch_range(url, start, count * columns.size, etag if data_offset else None)
    frames = list(columns.iter_unpack(payload))
    return record, rate, first_sample, frames, start, payload, etag, version, url, payload_etag, payload_version


def main():
    config = load_config(ROOT / "configs" / "eesm19.json")
    subjects = config["development"] + config["held_out"]
    if len(set(subjects)) != len(subjects) or not config["development"] or not config["held_out"]:
        raise ValueError("Development and held-out participant lists must be nonempty and disjoint")
    dataset_url = f"{BASE}/{config['dataset']}"
    description = json.loads(fetch_small(f"{dataset_url}/dataset_description.json"))
    if not description["DatasetDOI"].endswith(f".v{config['release']}"):
        raise ValueError("The OpenNeuro S3 release does not match the configured release")
    channels = list(csv.DictReader(io.StringIO(fetch_small(f"{dataset_url}/acq-PSG_channels.tsv").decode()), delimiter="\t"))
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(acquire_segment, dataset_url, subject, config["session"], config, len(channels)) for subject in subjects]
        segments = [future.result() for future in futures]
    channel_index = next((i for i, row in enumerate(channels)
                          if row["name"].startswith(("EL", "ER"))
                          and all(math.isfinite(frame[i]) for segment in segments for frame in segment[3])), None)
    if channel_index is None:
        raise ValueError("No common finite ear channel in the configured windows")
    channel = channels[channel_index]
    data_dir = ROOT / "data" / "eesm19"
    data_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for subject, segment in zip(subjects, segments):
        record, rate, first, frames, byte_start, payload, etag, version, url, payload_etag, payload_version = segment
        segment_id = f"{record}_{channel['name']}_{first}-{first + len(frames)}"
        destination = data_dir / f"{segment_id}.csv"
        with destination.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["native_sample_index", "eeg_uV"])
            writer.writerows((sample, frame[channel_index]) for sample, frame in enumerate(frames, first))
        rows.append({
            "evidence": "recorded_data_availability",
            "segment_id": segment_id,
            "participant": subject,
            "split": "development" if subject in config["development"] else "held_out",
            "session": config["session"],
            "channel": channel["name"],
            "channel_reference": channel["reference"],
            "units": channel["units"],
            "sample_hz": rate,
            "first_native_sample": first,
            "end_native_sample_exclusive": first + len(frames),
            "nonfinite_samples": 0,
            "set_etag": etag,
            "set_s3_version_id": version,
            "range_source_url": url,
            "range_source_etag": payload_etag,
            "range_source_s3_version_id": payload_version,
            "range_start_byte": byte_start,
            "range_end_byte_inclusive": byte_start + len(payload) - 1,
            "range_sha256": hashlib.sha256(payload).hexdigest(),
            "local_csv_sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
        })
        print(f"Staged {segment_id} ({len(frames)} finite samples at {rate:g} Hz)")
    manifest = ROOT / "results" / "eesm19_segments.csv"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    with manifest.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
