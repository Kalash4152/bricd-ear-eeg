"""Complex contact model and two voltage estimators using peak phasors."""

import cmath
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "configs" / "baseline.json"


def load_config(path=DEFAULT_CONFIG):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def contact_impedance(frequency_hz, series_ohm, parallel_ohm, capacitance_f):
    return series_ohm + 1 / (1 / parallel_ohm + 1j * math.tau * frequency_hz * capacitance_f)


def circuit_impedances(config, frequency_hz):
    ear = contact_impedance(frequency_hz, **config["contact"])
    return ear, ear + config["return_ohm"]


def phase_degrees(phasor):
    return math.degrees(cmath.phase(phasor))


def wrapped_phase_error_degrees(observed, expected):
    return phase_degrees(observed / expected)


def tone_samples(phasor, sample_hz, frequency_hz, count, start_sample=0):
    return [
        abs(phasor) * math.cos(math.tau * frequency_hz * index / sample_hz + cmath.phase(phasor))
        for index in range(start_sample, start_sample + count)
    ]


def lock_in_voltage(samples, sample_hz, frequency_hz, start_sample=0):
    """Use positive cosine and sine references across a coherent window."""
    if not 0 < frequency_hz < sample_hz / 2:
        raise ValueError("I/Q frequency must lie between DC and Nyquist")
    cycles = len(samples) * frequency_hz / sample_hz
    whole_cycles = round(cycles)
    if whole_cycles < 1 or not math.isclose(cycles, whole_cycles, rel_tol=0, abs_tol=1e-12):
        raise ValueError("I/Q average requires a nonempty whole-cycle window below Nyquist")
    angle_per_sample = math.tau * frequency_hz / sample_hz
    in_phase = math.fsum(
        voltage * math.cos(angle_per_sample * index)
        for index, voltage in enumerate(samples, start_sample)
    ) / len(samples)
    quadrature = math.fsum(
        voltage * math.sin(angle_per_sample * index)
        for index, voltage in enumerate(samples, start_sample)
    ) / len(samples)
    return 2 * complex(in_phase, -quadrature)


def fit_voltage(samples, sample_hz, frequency_hz, start_sample=0):
    """Fit cosine, sine and a DC intercept by least squares, with no coherence assumption."""
    if len(samples) < 3 or not 0 < frequency_hz < sample_hz / 2:
        raise ValueError("Sine-wave fit requires at least three samples and a tone below Nyquist")
    angle_per_sample = math.tau * frequency_hz / sample_hz
    indices = range(start_sample, start_sample + len(samples))
    basis = (
        [math.cos(angle_per_sample * index) for index in indices],
        [math.sin(angle_per_sample * index) for index in indices],
        [1.0] * len(samples),
    )
    # Solve the three normal equations with partial pivoting. This fit uses the
    # full Gram matrix, including cross-terms that vanish on a coherent window.
    matrix = [
        [math.fsum(a * b for a, b in zip(column, other)) for other in basis]
        + [math.fsum(a * b for a, b in zip(column, samples))]
        for column in basis
    ]
    for index in range(3):
        pivot = max(range(index, 3), key=lambda row: abs(matrix[row][index]))
        matrix[index], matrix[pivot] = matrix[pivot], matrix[index]
        scale = matrix[index][index]
        if abs(scale) <= 1e-14 * len(samples):
            raise ValueError("Sine-wave fit is rank deficient or ill conditioned")
        matrix[index] = [value / scale for value in matrix[index]]
        for row in range(index + 1, 3):
            weight = matrix[row][index]
            matrix[row] = [a - weight * b for a, b in zip(matrix[row], matrix[index])]
    sine = matrix[1][3] - matrix[1][2] * matrix[2][3]
    cosine = matrix[0][3] - matrix[0][1] * sine - matrix[0][2] * matrix[2][3]
    return complex(cosine, -sine)
