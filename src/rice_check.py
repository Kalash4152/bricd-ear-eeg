"""Compare calculated Gaussian-coordinate magnitude predictions with a seeded simulation."""

import argparse
import csv
import math
import random
from pathlib import Path

from src.impedance import DEFAULT_CONFIG, ROOT, load_config


def predicted_mean_normalized(amplitude_over_s):
    # Poisson-weighted mean of the chi distributions with 2+2k degrees of freedom.
    intensity = amplitude_over_s**2 / 2
    term = math.exp(-intensity) * math.sqrt(math.pi / 2)
    terms = [term]
    for k in range(1, 201):
        term *= intensity * (k + 0.5) / k**2
        terms.append(term)
    return math.fsum(terms)


def predictions(config):
    sample_sd = config["synthetic"]["ideal_white_sample_sd_v"]
    coordinate_sd = sample_sd * math.sqrt(2 / config["average_samples"])
    rows = []
    for ratio in (0, 1, 2, 3, 5, 10):
        mean = predicted_mean_normalized(ratio)
        rows.append({
            "amplitude_over_s": ratio,
            "coordinate_sd_v": coordinate_sd,
            "mean_magnitude_v": mean * coordinate_sd,
            "mean_square_magnitude_v2": (ratio**2 + 2) * coordinate_sd**2,
            "relative_bias_pct": 100 * (mean / ratio - 1) if ratio else None,
            "evidence": "analytical_prediction",
        })
    return rows


def compare_predictions(config, expected_rows):
    rng = random.Random(config["seed"])
    trials = config["synthetic"]["rice_trials"]
    rows = []
    for expected in expected_rows:
        ratio = expected["amplitude_over_s"]
        scale = expected["coordinate_sd_v"]
        magnitude = [math.hypot(ratio + rng.gauss(0, 1), rng.gauss(0, 1)) for _ in range(trials)]
        mean = math.fsum(magnitude) / trials
        mean_square = math.fsum(value**2 for value in magnitude) / trials
        expected_mean = expected["mean_magnitude_v"] / scale
        expected_mean_square = expected["mean_square_magnitude_v2"] / scale**2
        mean_se = math.sqrt((expected_mean_square - expected_mean**2) / trials)
        square_se = math.sqrt((4 + 4 * ratio**2) / trials)
        mean_error_se = (mean - expected_mean) / mean_se
        square_error_se = (mean_square - expected_mean_square) / square_se
        rows.append({
            "amplitude_over_s": ratio,
            "coordinate_sd_v": scale,
            "mean_magnitude_v": mean * scale,
            "mean_magnitude_se_v": mean_se * scale,
            "mean_square_magnitude_v2": mean_square * scale**2,
            "mean_square_se_v2": square_se * scale**2,
            "relative_bias_pct": 100 * (mean / ratio - 1) if ratio else None,
            "mean_error_standard_errors": mean_error_se,
            "mean_square_error_standard_errors": square_error_se,
            "pass": max(abs(mean_error_se), abs(square_error_se)) < 5,
            "trials": trials,
            "seed": config["seed"],
            "evidence": "simulation",
        })
    return rows


def write_table(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    config = load_config(args.config)
    expected = predictions(config)
    write_table(args.output_dir / "rice_predictions.csv", expected)
    rows = compare_predictions(config, expected)
    write_table(args.output_dir / "rice_simulation.csv", rows)
    for row in rows:
        bias = row["relative_bias_pct"]
        bias_label = f"{bias:.3f}%" if bias is not None else "undefined"
        print(f"A/s={row['amplitude_over_s']:2d}: mean={row['mean_magnitude_v'] * 1e6:.5f} uV, bias={bias_label}")
    if not all(row["pass"] for row in rows):
        raise SystemExit("FAIL: a Monte Carlo moment differs by at least five standard errors")
    print("PASS: the simulated first and second moments match the Rician predictions.")


if __name__ == "__main__":
    main()
