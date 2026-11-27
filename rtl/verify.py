"""Generate deterministic lock-in vectors and compare Python and Icarus cycle by cycle."""

import argparse
import cmath
from collections import Counter
import csv
import itertools
import math
from pathlib import Path
import random
import re
import shutil
import subprocess
import tempfile

from .reference import Q_SCALE, SAMPLE_MAX, SAMPLE_MIN, SAMPLE_RATE, direct_cycles, sliding_cycles, table


RTL = Path(__file__).resolve().parent
SEED = 27112026
CASES = [(probe, count, False) for probe in (25, 90) for count in (100, 200, 400, 99)]
CASES += [(probe, 100, True) for probe in (25, 90)]


def stimulus(probe_hz, window, refs, seed):
    """Create `(label, synchronous reset, sample-valid, signed sample)` cycles."""
    rng = random.Random(seed)
    length = 2 * window + len(refs) + 9
    def run(label, samples, insert_stalls=False):
        yield label, 1, 1, SAMPLE_MAX
        for index, sample in enumerate(samples):
            if insert_stalls and (index % 13 == 0 or index in (window - 1, window, 2 * window)):
                # Change the inactive input to catch unintended data or phase advances.
                yield label, 0, 0, SAMPLE_MIN
                yield label, 0, 0, SAMPLE_MAX
            yield label, 0, 1, sample
        yield label, 0, 0, SAMPLE_MAX
        yield label, 0, 0, 0

    yield from run("zero", itertools.repeat(0, length))
    yield from run("positive_rail", itertools.repeat(SAMPLE_MAX, length))
    yield from run("negative_rail", itertools.repeat(SAMPLE_MIN, length))
    yield from run("alternating_rails", itertools.islice(itertools.cycle((SAMPLE_MIN, SAMPLE_MAX)), length))
    yield from run("max_difference", itertools.chain(
        itertools.repeat(SAMPLE_MIN, window), itertools.repeat(SAMPLE_MAX, window),
        itertools.repeat(SAMPLE_MIN, window),
    ), True)
    for name, ref_component, sign in (("large_positive_i", 0, 1),
                                      ("large_negative_i", 0, -1),
                                      ("large_positive_q", 1, 1),
                                      ("large_negative_q", 1, -1)):
        values = (SAMPLE_MAX if sign * refs[index % len(refs)][ref_component] >= 0 else SAMPLE_MIN
                  for index in range(length))
        yield from run(name, values)
    for phase in (0, 45, -45, 90, -90, 179):
        angle = math.radians(phase)
        values = (round(350000 * math.cos(math.tau * probe_hz * index / SAMPLE_RATE + angle))
                  for index in range(length))
        yield from run(f"tone_{phase:+d}_deg", values, True)
    yield from run("seeded_random", (rng.randint(SAMPLE_MIN, SAMPLE_MAX) for _ in range(6 * window + len(refs))), True)

    # Reset on the exact cycle a pending first valid result would otherwise appear.
    yield "reset_pipeline", 1, 0, 0
    for _ in range(window):
        yield "reset_pipeline", 0, 1, SAMPLE_MAX
    yield "reset_pipeline", 1, 1, SAMPLE_MIN
    yield "reset_pipeline", 0, 0, SAMPLE_MIN
    yield from run("post_reset_stale_memory", (1, -1, *itertools.repeat(0, length - 2)), True)


def find_tool(name, override):
    if override is not None:
        return str(override.resolve())
    location = shutil.which(name)
    if location is None:
        raise FileNotFoundError(f"Could not find {name} on PATH")
    return location


def invoke(command, directory):
    run = subprocess.run(command, cwd=directory, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if run.returncode:
        raise RuntimeError(f"{command[0]} exited {run.returncode}\n{run.stdout}{run.stderr}")
    return run.stdout


def compare_cycles(log, stimuli, direct, recurrence):
    rows = list(csv.reader(line for line in log.splitlines() if re.match(r"^\d+,", line)))
    if not len(rows) == len(stimuli) == len(direct) == len(recurrence):
        raise ValueError(f"Incorrect trace lengths: stimulus {len(stimuli)}, RTL {len(rows)}, "
                         f"direct {len(direct)}, recurrence {len(recurrence)}")
    by_pattern = Counter()
    reset_count = stall_count = valid_count = 0
    for cycle, (fields, stimulus_row, expected, sliding) in enumerate(zip(rows, stimuli, direct, recurrence)):
        label, reset, sample_valid, sample = stimulus_row
        if expected != sliding:
            raise ValueError(f"Python recurrence diverged at {cycle=} {label=}: {expected=} {sliding=}")
        actual_cycle, valid, i, q = map(int, fields)
        if actual_cycle != cycle or valid != int(expected is not None):
            raise ValueError(f"Icarus valid timing mismatch at {cycle=} {label=}, {actual_cycle=}, {valid=}")
        if expected is not None and (i, q) != expected:
            raise ValueError(f"Icarus result mismatch at {cycle=} {label=} {sample=}: {(i, q)} vs {expected}")
        if reset and (i or q):
            raise ValueError(f"Icarus accumulators were not cleared at {cycle=}")
        if valid:
            by_pattern[label] += 1
            valid_count += 1
        reset_count += reset
        stall_count += not reset and not sample_valid
    return valid_count, reset_count, stall_count, by_pattern


def write_rows(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def check_reference(probe_hz):
    refs = table(probe_hz)
    period = len(refs)
    angles = [math.tau * probe_hz * n / SAMPLE_RATE for n in range(period)]
    shift = next((m for m in range(period) if (4 * probe_hz * m) % (4 * SAMPLE_RATE) == SAMPLE_RATE), None)
    if probe_hz == 25:
        if shift != 5 or any(c != refs[(n + shift) % period][1] for n, (c, _) in enumerate(refs)):
            raise ValueError("The 25 Hz cosine cannot be recovered from the specified sine-table offset")
    elif shift is not None:
        raise ValueError("The 90 Hz reference unexpectedly has an integer quarter-cycle offset")

    amplitude_errors, phase_errors = [], []
    for phase in map(math.radians, range(360)):
        tone = [math.cos(angle + phase) for angle in angles]
        cosine = math.fsum(value * c for value, (c, _) in zip(tone, refs))
        sine = math.fsum(value * s for value, (_, s) in zip(tone, refs))
        expected = cmath.exp(1j * phase)
        observed = 2 * complex(cosine, -sine) / (period * Q_SCALE)
        amplitude_errors.append(abs(abs(observed) - abs(expected)))
        phase_errors.append(abs(math.degrees(cmath.phase(observed / expected))))
    if max(amplitude_errors) > 1e-4 or max(phase_errors) > .01:
        raise ValueError(f"Q1.15 normalization or sign check failed at {probe_hz} Hz")
    cosine_sum, sine_sum = (sum(component) for component in zip(*refs))
    dc_leakage = 2 * complex(cosine_sum, -sine_sum) / (period * Q_SCALE)
    return {
        "probe_hz": probe_hz, "sample_hz": SAMPLE_RATE, "reference_period_samples": period,
        "evidence": "q1p15_coefficient_calculation_and_360_phase_projection",
        "cosine_shift_samples_if_integer": shift, "period_cosine_code_sum": cosine_sum,
        "period_sine_code_sum": sine_sum, "dc_leakage_real_v_per_v": dc_leakage.real,
        "dc_leakage_imag_v_per_v": dc_leakage.imag,
        "dc_leakage_peak_at_40mv_uv": abs(dc_leakage) * .040 * 1e6,
        "dc_leakage_peak_at_106mv_uv": abs(dc_leakage) * .106 * 1e6,
        "max_tone_magnitude_error_ppm": max(amplitude_errors) * 1e6,
        "max_tone_phase_error_deg": max(phase_errors), "status": "PASS",
    }


def verify_case(iverilog, vvp, simulator_version, probe_hz, window, forced, directory, vector_dir):
    refs = table(probe_hz)
    period = len(refs)
    use_raw = window % period == 0 and not forced
    test_cycles = list(stimulus(probe_hz, window, refs, SEED + probe_hz))
    direct = list(direct_cycles(test_cycles, window, refs))
    recurrence = list(sliding_cycles(test_cycles, window, refs, use_raw))
    stem = f"{probe_hz}hz_n{window}" + ("_forced_product" if forced else "")
    vector_path = directory / f"{stem}.dat"
    vector_path.write_text("".join(f"{r} {v} {x}\n" for _, r, v, x in test_cycles), encoding="ascii")
    simulation = directory / f"{stem}.vvp"
    compile_command = [iverilog, "-g2012", "-Wall", "-s", "lockin_tb",
                       f"-Plockin_tb.PROBE_HZ={probe_hz}", f"-Plockin_tb.WINDOW={window}",
                       f"-Plockin_tb.FORCE_PRODUCT_BUFFER={int(forced)}", "-o", simulation.name,
                       str(RTL / "lockin.sv"), str(RTL / "lockin_tb.sv")]
    invoke(compile_command, directory)
    # A relative stimulus filename avoids platform differences in Verilog plusargs.
    output = invoke([vvp, simulation.name, f"+stimulus={vector_path.name}"], directory)
    valid, resets, stalls, patterns = compare_cycles(output, test_cycles, direct, recurrence)
    expected_patterns = {label for label, *_ in test_cycles} - {"reset_pipeline"}
    if patterns.keys() != expected_patterns:
        raise ValueError(f"Unexpected coverage for {stem}: {patterns.keys() ^ expected_patterns}")

    # Read the Icarus elaboration, not source-text occurrences in excluded generate branches.
    elaboration = simulation.read_text(encoding="utf-8")
    multiplier_widths = [int(width) for width in re.findall(r"\.arith/mult\s+(\d+),", elaboration)]
    product_width = 37 if use_raw else 36
    if multiplier_widths != [product_width, product_width]:
        raise ValueError(f"Unexpected elaborated multiplier widths for {stem}: {multiplier_widths}")
    history_arrays = re.findall(r'\.array/s\s+"(history(?:_[iq])?)", (\d+) 0, (\d+) 0;', elaboration)
    expected_arrays = [("history", str(window - 1), "19")] if use_raw else [
        (name, str(window - 1), "35") for name in ("history_i", "history_q")
    ]
    if sorted(history_arrays) != expected_arrays:
        raise ValueError(f"Unexpected history arrays in {stem}: {history_arrays}")
    history_bits = sum((int(depth_hi) + 1) * (int(width_hi) + 1) for _, depth_hi, width_hi in history_arrays)
    multipliers = len(multiplier_widths)
    if vector_dir is not None:
        shutil.copyfile(vector_path, vector_dir / vector_path.name)
        write_rows(vector_dir / f"{stem}_expected.csv", [
            {"cycle": cycle, "pattern": test[0], "expected_valid": int(result is not None),
             "expected_sum_i": result[0] if result else None, "expected_sum_q": result[1] if result else None}
            for cycle, (test, result) in enumerate(zip(test_cycles, direct))
        ])

    common = {"probe_hz": probe_hz, "sample_hz": SAMPLE_RATE, "reference_period_samples": period,
              "window_samples": window, "buffer": "raw" if use_raw else "product", "forced_product": forced}
    print(f"PASS {stem}: {valid:,} valid I/Q pairs, {len(test_cycles):,} clocks, {multipliers} multipliers")
    verification = {**common, "evidence": "python_integer_and_icarus_rtl_simulation", "simulator": simulator_version,
                    "seed": SEED + probe_hz, "clock_cycles": len(test_cycles), "valid_output_pairs": valid,
                    "reset_cycles": resets, "stall_cycles": stalls, "verified_patterns": len(patterns),
                    "pattern_valid_pairs": ";".join(f"{label}={count}" for label, count in sorted(patterns.items())),
                    "python_recurrence_mismatches": 0, "rtl_mismatches": 0, "status": "PASS"}
    resource = {**common, "evidence": "rtl_storage_accounting_and_icarus_operator_elaboration",
                "logical_reference_entries": period, "logical_rom_bits": period * (16 if probe_hz == 25 else 32),
                "logical_buffer_bits": history_bits, "alternative_product_buffer_bits": window * 72,
                "raw_buffer_reduction_factor_if_coherent": 3.6 if use_raw else None,
                "signed_sum_bits_per_branch": 36 + (window - 1).bit_length(), "guard_addition_extra_bits": 1,
                "products_per_accepted_sample": 2, "elaborated_multiplier_operators": multipliers,
                "elaborated_product_bits": product_width,
                "pipeline_cycles_after_capture": 1, "accepted_samples_for_first_output": window,
                "max_accepted_samples_per_clock": 1,
                "uniform_window_midpoint_age_ms": 1e3 * (window - 1) / (2 * SAMPLE_RATE)}
    return verification, resource


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=RTL.parent / "results")
    parser.add_argument("--vectors-dir", type=Path, help="also save generated inputs and cycle-level expected outputs")
    parser.add_argument("--iverilog", type=Path)
    parser.add_argument("--vvp", type=Path)
    args = parser.parse_args()
    iverilog = find_tool("iverilog", args.iverilog)
    vvp = find_tool("vvp", args.vvp)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.vectors_dir is not None:
        args.vectors_dir.mkdir(parents=True, exist_ok=True)
    version = invoke([iverilog, "-V"], RTL).splitlines()[0].strip()
    with tempfile.TemporaryDirectory(prefix="bricd-rtl-") as temporary:
        verification, resources = zip(*[
            verify_case(iverilog, vvp, version, *case, Path(temporary), args.vectors_dir) for case in CASES
        ])
    write_rows(args.output_dir / "stage8_rtl_verification.csv", verification)
    write_rows(args.output_dir / "stage8_rtl_resources.csv", resources)
    write_rows(args.output_dir / "stage8_rtl_reference_checks.csv", [check_reference(f) for f in (25, 90)])


if __name__ == "__main__":
    main()
