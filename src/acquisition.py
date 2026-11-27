"""Fourth-order low-pass on the oversampled grid, followed by integer decimation."""

import cmath
import math


def butterworth_sections(oversample_hz, cutoff_hz):
    """Return two unity-DC biquads from the fourth-order Butterworth pole pairs."""
    if not 0 < cutoff_hz < oversample_hz / 2:
        raise ValueError("Front-end cutoff must lie between DC and oversampled Nyquist")
    k = math.tan(math.pi * cutoff_hz / oversample_hz)
    for pole_angle in (math.pi / 8, 3 * math.pi / 8):
        damping = 2 * math.cos(pole_angle)
        scale = 1 + damping * k + k * k
        b0 = k * k / scale
        a1 = 2 * (k * k - 1) / scale
        a2 = (1 - damping * k + k * k) / scale
        yield b0, 2 * b0, b0, a1, a2


def low_pass(samples, oversample_hz, cutoff_hz):
    for b0, b1, b2, a1, a2 in butterworth_sections(oversample_hz, cutoff_hz):
        first = second = 0.0
        filtered = []
        for value in samples:
            output = b0 * value + first
            first = b1 * value - a1 * output + second
            second = b2 * value - a2 * output
            filtered.append(output)
        samples = filtered
    return samples


def front_end_response(frequency_hz, oversample_hz, cutoff_hz):
    if cutoff_hz is None:
        return 1 + 0j
    delay = cmath.exp(-1j * math.tau * frequency_hz / oversample_hz)
    response = 1 + 0j
    for b0, b1, b2, a1, a2 in butterworth_sections(oversample_hz, cutoff_hz):
        response *= (b0 + b1 * delay + b2 * delay**2) / (1 + a1 * delay + a2 * delay**2)
    return response


def adc_samples(samples, oversample_hz, sample_hz, cutoff_hz):
    ratio, remainder = divmod(oversample_hz, sample_hz)
    if remainder or ratio < 1:
        raise ValueError("The ADC sampling rate must divide the oversampled grid rate")
    if cutoff_hz is not None:
        samples = low_pass(samples, oversample_hz, cutoff_hz)
    return samples[::int(ratio)]
