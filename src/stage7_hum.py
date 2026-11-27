"""Fit and score an explicit drifting mains model on synthetic-only recordings."""

import argparse
import cmath
import itertools
import math
import random
import statistics
from pathlib import Path

from .acquisition import front_end_response
from .impedance import DEFAULT_CONFIG, ROOT, load_config, tone_samples
from .recording_checks import write_table
from .stage7_cleanup import rms, steady_probe_uv


SETTINGS = ROOT / "configs" / "stage7_hum.json"
METHODS = ("no_hum_model", "fixed_mains", "estimated_prior_mains", "oracle_mains")


def dot(left, right):
    return math.fsum(a * b for a, b in zip(left, right, strict=True))


def scaled_decomposition(columns):
    """Column-scaled QR and original scales for a small dense regression."""
    scaled_vectors, scales = [], []
    for column in columns:
        scale = math.sqrt(dot(column, column))
        if scale <= 1e-14:
            raise ValueError("Rank loss: a design column is zero")
        scales.append(scale)
        scaled_vectors.append([value / scale for value in column])
    size = len(columns)
    upper = [[0.0] * size for _ in columns]
    orthogonal = []
    for j, vector in enumerate(scaled_vectors):
        residual = vector[:]
        # A second pass removes roundoff left by the first orthogonalization.
        for _ in range(2):
            for i, basis in enumerate(orthogonal):
                projection = dot(basis, residual)
                upper[i][j] += projection
                residual = [value - projection * q for value, q in zip(residual, basis, strict=True)]
        norm = math.sqrt(dot(residual, residual))
        if norm <= 1e-11:
            raise ValueError("Rank loss: the scaled design columns are linearly dependent")
        upper[j][j] = norm
        orthogonal.append([value / norm for value in residual])
    return scaled_vectors, scales, upper, orthogonal


def singular_values(scaled_columns):
    """Eigenvalues of the small scaled Gram matrix by symmetric Jacobi rotation."""
    size = len(scaled_columns)
    gram = [[dot(left, right) for right in scaled_columns] for left in scaled_columns]
    pairs = tuple(itertools.combinations(range(size), 2))
    for _ in range(30 * size ** 2):
        p, q = max(pairs, key=lambda pair: abs(gram[pair[0]][pair[1]]))
        joint = gram[p][q]
        if abs(joint) < 1e-15:
            return sorted(math.sqrt(max(0.0, gram[i][i])) for i in range(size))
        skew = (gram[q][q] - gram[p][p]) / (2 * joint)
        tangent = math.copysign(1 / (abs(skew) + math.hypot(1, skew)), skew)
        cosine = 1 / math.hypot(1, tangent)
        sine = tangent * cosine
        for i in range(size):
            if i in (p, q):
                continue
            left, right = gram[i][p], gram[i][q]
            gram[i][p] = gram[p][i] = cosine * left - sine * right
            gram[i][q] = gram[q][i] = sine * left + cosine * right
        gram[p][p] -= tangent * joint
        gram[q][q] += tangent * joint
        gram[p][q] = gram[q][p] = 0.0
    raise ValueError("Jacobi rotation did not converge on the scaled Gram matrix")


def least_squares(columns, signal):
    scaled, scales, upper, basis = scaled_decomposition(columns)
    coordinates = [dot(column, signal) for column in basis]
    weights = [0.0] * len(scales)
    for j in reversed(range(len(scales))):
        higher = math.fsum(upper[j][k] * weights[k] for k in range(j + 1, len(scales)))
        weights[j] = (coordinates[j] - higher) / upper[j][j]
    values = singular_values(scaled)
    return [weight / scale for weight, scale in zip(weights, scales, strict=True)], values[-1] / values[0], values[0]


def design(times, probe_hz, hum_phase):
    delay = [math.tau * probe_hz * time for time in times]
    columns = [[1.0] * len(times), [math.cos(angle) for angle in delay], [math.sin(angle) for angle in delay]]
    if hum_phase is not None:
        for harmonic in (1, 2, 3):
            columns += ([math.cos(harmonic * phase) for phase in hum_phase],
                        [math.sin(harmonic * phase) for phase in hum_phase])
    return columns


def frequency_grid(settings, sample_hz):
    count = round(settings["prior_seconds"] * sample_hz)
    radius = round(settings["prior_search_half_width_hz"] / settings["prior_search_step_hz"])
    step = settings["prior_search_step_hz"]
    if count < 3 or radius < 1:
        raise ValueError("The prior-window frequency search needs an interior grid and at least three samples")
    tapers = [math.sin(math.pi * index / (count - 1)) ** 2 for index in range(count)]
    all_grids = {}
    for nominal in settings["mains_hz"]:
        frequencies = [nominal + index * step for index in range(-radius, radius + 1)]
        references = [([math.cos(math.tau * f * index / sample_hz) * w for index, w in enumerate(tapers)],
                       [math.sin(math.tau * f * index / sample_hz) * w for index, w in enumerate(tapers)])
                      for f in frequencies]
        all_grids[nominal] = (frequencies, references)
    return count, step, all_grids


def prior_frequency(samples, frequencies, references, step_hz):
    """Hann-projection peak using only the supplied, already completed prior block."""
    mean = statistics.fmean(samples)
    centered = [value - mean for value in samples]
    powers = [dot(centered, cosine) ** 2 + dot(centered, sine) ** 2 for cosine, sine in references]
    best = max(range(len(frequencies)), key=powers.__getitem__)
    if best in (0, len(frequencies) - 1):
        return frequencies[best], True
    left, middle, right = powers[best - 1:best + 2]
    correction = 0.5 * (left - right) / (left - 2 * middle + right)
    return frequencies[best] + correction * step_hz, False


def synthetic_hum(times, nominal, drift, peak_uv, config, settings, rng):
    offset, slope = drift["initial_offset_hz"], drift["slope_hz_per_s"]
    phases = [math.tau * ((nominal + offset) * time + slope * time ** 2 / 2) for time in times]
    middle_frequency = nominal + offset + slope * statistics.fmean(times)
    analog_base = (config["oversample_hz"], config["front_end_cutoff_hz"])
    harmonics = [peak_uv * ratio * front_end_response(order * middle_frequency, *analog_base)
                 * cmath.exp(1j * rng.uniform(0, math.tau))
                 for order, ratio in enumerate(settings["harmonic_peak_ratios"], start=1)]
    waveform = [math.fsum((value * cmath.exp(1j * harmonic * phase)).real
                          for harmonic, value in enumerate(harmonics, start=1)) for phase in phases]
    return waveform, phases


def hum_comparison_rows(config, settings):
    rate, window = config["sample_hz"], config["average_samples"]
    prior_count, step_hz, grids = frequency_grid(settings, rate)
    count = prior_count + window * settings["scored_windows_per_record"]
    first_fit = range(prior_count, count, window)
    times = [index / rate for index in range(count)]
    seed = config["seed"] + settings["seed_offset"]
    rng = random.Random(seed)
    rows = []
    for probe, nominal, amplitude, drift in itertools.product(
            settings["probe_hz"], settings["mains_hz"], settings["mains_input_peak_uv"], settings["drift_cases"]):
        probe_phasor = steady_probe_uv(config, probe)
        response = front_end_response(probe, config["oversample_hz"], config["front_end_cutoff_hz"])
        probe_signal = tone_samples(probe_phasor, rate, probe, count)
        trial_data = {name: [] for name in METHODS}
        for _ in range(settings["independent_phase_noise_records"]):
            injected, oracle_phases = synthetic_hum(times, nominal, drift, amplitude, config, settings, rng)
            eeg = [tone_samples(cmath.rect(peak, rng.uniform(0, math.tau)), rate, hz, count)
                   for hz, peak in settings["adc_domain_eeg_tones"]]
            samples = [raw + hum + sum(tone[n] for tone in eeg) + config["synthetic"]["offset_v"] * 1e6
                       + rng.gauss(0, settings["adc_domain_white_sample_sd_uv"])
                       for n, (raw, hum) in enumerate(zip(probe_signal, injected, strict=True))]
            if max(map(abs, samples)) >= config["adc"]["full_scale_peak_v"] * 1e6:
                raise ValueError("The synthetic hum case exceeds nominal modeled headroom")
            for start in first_fit:
                end = start + window
                fit_times = times[start:end]
                center_frequency = nominal + drift["initial_offset_hz"] + drift["slope_hz_per_s"] * statistics.fmean(fit_times)
                estimated, edge = prior_frequency(samples[start - prior_count:start], *grids[nominal], step_hz)
                # An arbitrary local time origin is acceptable because cos/sin coefficients are both free.
                phase_models = (None, [math.tau * nominal * t for t in fit_times],
                                [math.tau * estimated * t for t in fit_times], oracle_phases[start:end])
                for name, phases in zip(METHODS, phase_models, strict=True):
                    columns = design(fit_times, probe, phases)
                    coefficients, condition, singular = least_squares(columns, samples[start:end])
                    modeled_hum = [math.fsum(coefficient * basis for coefficient, basis in zip(coefficients[3:], col, strict=True))
                                   for col in zip(*columns[3:], strict=True)] if phases is not None else [0.0] * window
                    residual = rms(actual - modeled for actual, modeled in zip(injected[start:end], modeled_hum, strict=True))
                    error = (complex(coefficients[1], -coefficients[2]) - probe_phasor) / response
                    selected_hz = {"fixed_mains": nominal, "estimated_prior_mains": estimated,
                                   "oracle_mains": center_frequency}.get(name)
                    trial_data[name].append((residual, error, condition, singular, selected_hz, center_frequency, edge))
        for name, trials in trial_data.items():
            residual, error, condition, singular, estimate, truth, edge = zip(*trials, strict=True)
            fit_prior = prior_count if name == "estimated_prior_mains" else 0
            rows.append({"evidence": "synthetic_with_known_probe_and_hum", "probe_hz": probe,
                         "mains_family_hz": nominal, "mains_input_fundamental_peak_uv": amplitude,
                         "drift_case": drift["name"], "initial_mains_offset_hz": drift["initial_offset_hz"],
                         "fundamental_slope_hz_per_s": drift["slope_hz_per_s"], "method": name,
                         "adc_sample_hz": rate, "fit_samples": window, "prior_samples": fit_prior,
                         "earliest_output_sample": fit_prior + window - 1,
                         "first_valid_time_ms": 1000 * (fit_prior + window - 1) / rate,
                         "fit_center_to_output_ms": 1000 * (window - 1) / (2 * rate),
                         "prior_center_to_fit_center_ms": 500 * (prior_count + window) / rate if fit_prior else None,
                         "window_count": len(trials), "independent_records": settings["independent_phase_noise_records"],
                         "seed": seed, "remaining_hum_adc_rms_uv": rms(residual),
                         "calibrated_probe_complex_rmse_uv": rms(error),
                         "calibrated_probe_complex_worst_uv": max(map(abs, error)),
                         "scaled_design_condition_max": max(condition), "scaled_design_sigma_min": min(singular),
                         "fundamental_center_frequency_rmse_hz": rms(a - b for a, b in zip(estimate, truth, strict=True))
                         if name != "no_hum_model" else None,
                         "frequency_search_boundary_count": sum(edge) if fit_prior else None})
    return rows


def coincidence_rows(config, settings):
    rate, window = config["sample_hz"], config["average_samples"]
    times = [index / rate for index in range(window)]
    cases = []
    for nominal, harmonic, separation in itertools.product(
            settings["mains_hz"], (1, 2, 3), settings["near_coincidence_offsets_hz"]):
        probe = nominal * harmonic + separation
        phases = [math.tau * nominal * time for time in times]
        columns = design(times, probe, phases)
        scalings = [math.sqrt(dot(column, column)) for column in columns]
        scaled = [[value / scale for value in column] for column, scale in zip(columns, scalings, strict=True)]
        values = singular_values(scaled)
        try:
            scaled_decomposition(columns)
            rank_loss = False
        except ValueError:
            rank_loss = True
        if rank_loss != (separation == 0):
            raise ValueError(f"Unexpected experimental rank state for nominal {nominal} Hz, harmonic {harmonic}")
        cases.append({"evidence": "synthetic_design_rank_test", "mains_family_hz": nominal, "harmonic": harmonic,
                      "probe_hz": probe, "separation_from_harmonic_hz": separation, "window_samples": window,
                      "columns": len(columns), "rank_loss": rank_loss, "numerical_rank": len(columns) - 2 if rank_loss else len(columns),
                      "scaled_sigma_min": 0.0 if rank_loss else values[0],
                      "scaled_sigma_max": values[-1], "scaled_condition_number": None if rank_loss else values[-1] / values[0],
                      "interpretation": "nonidentifiable_probe_and_hum" if rank_loss else "full_rank"})
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--settings", type=Path, default=SETTINGS)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    config, settings = load_config(args.config), load_config(args.settings)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, results in (("hum_fit", hum_comparison_rows(config, settings)),
                          ("hum_rank", coincidence_rows(config, settings))):
        for row in results:
            row.update(settings_id=settings["settings_id"], baseline_settings_id=args.config.stem)
        path = args.output_dir / f"stage7_{name}.csv"
        write_table(path, results)
        print(f"{len(results)} rows in {path.name}")


if __name__ == "__main__":
    main()
