"""Causal peak-phasor trackers at the ADC sample timestamps."""

import cmath
import math
from functools import lru_cache


METHODS = ("boxcar", "one_pole", "butterworth", "kalman")


@lru_cache(maxsize=32)
def butterworth_coefficients(sample_hz, cutoff_hz):
    """Unity-DC bilinear low-pass biquad from a Butterworth pole pair."""
    k = math.tan(math.pi * cutoff_hz / sample_hz)
    scale = 1 + math.sqrt(2) * k + k*k
    b = k*k / scale
    return (b, 2*b, b), (2*(k*k-1) / scale, (1-math.sqrt(2)*k+k*k) / scale)


def biquad(samples, numerator, denominator):
    b0, b1, b2 = numerator
    a1, a2 = denominator
    delay1 = delay2 = 0j
    outputs = []
    for value in samples:
        filtered = b0 * value + delay1
        delay1 = b1 * value - a1 * filtered + delay2
        delay2 = b2 * value - a2 * filtered
        outputs.append(filtered)
    return outputs


def fixed_impulse(method, sample_hz, window_samples, cutoff_hz=None):
    """Return an impulse response with at least 24 nominal window lengths."""
    if method == "boxcar":
        return [1 / window_samples] * window_samples
    if method == "one_pole":
        a = (window_samples - 1) / (window_samples + 1)
        return [(1 - a) * a**i for i in range(24 * window_samples)]
    if method == "butterworth":
        numerator, denominator = butterworth_coefficients(sample_hz, cutoff_hz)
        return [z.real for z in biquad([1] + [0] * (24 * window_samples - 1), numerator, denominator)]
    raise ValueError(f"Unknown fixed smoother {method!r}")


@lru_cache(maxsize=32)
def matched_cutoff_hz(sample_hz, window_samples):
    """Solve for the Butterworth cutoff matching the boxcar noise bandwidth."""
    low, high = sample_hz / (100 * window_samples), sample_hz / window_samples
    for _ in range(40):
        cutoff = (low + high) / 2
        impulse = fixed_impulse("butterworth", sample_hz, window_samples, cutoff)
        if math.fsum(val*val for val in impulse) < 1 / window_samples:
            low = cutoff
        else:
            high = cutoff
    return (low + high) / 2


@lru_cache(maxsize=96)
def references(sample_hz, probe_hz, window_samples):
    cycles = window_samples * probe_hz / sample_hz
    if round(cycles) < 1 or abs(cycles - round(cycles)) > 1e-12:
        raise ValueError("Tracker requires a coherent window containing at least one probe cycle")
    return tuple(cmath.exp(-1j * math.tau * round(cycles) * index / window_samples)
                 for index in range(window_samples))


@lru_cache(maxsize=128)
def kalman_gains(sample_hz, probe_hz, window_samples, ratio, count):
    """Precompute the covariance-only recursion. R is normalized to one."""
    refs = references(sample_hz, probe_hz, window_samples)
    gains = []
    pxx, pxy, pyy = 1.0, 0.0, 1.0
    for index in range(count):
        ref = refs[index % window_samples]
        h, k = ref.real, ref.imag
        pxx += ratio
        pyy += ratio
        left, right = pxx*h + pxy*k, pxy*h + pyy*k
        inverse_innovation_variance = 1 / (1 + h*left + k*right)
        gain_x, gain_y = left*inverse_innovation_variance, right*inverse_innovation_variance
        gains.append((gain_x, gain_y, h, k))
        pxx -= gain_x * left
        pxy -= gain_x * right
        pyy -= gain_y * right
    return gains


def track(samples_v, sample_hz, probe_hz, method, window_samples=100, kalman_ratio=None):
    """Return same-length peak ADC phasors, with None until the method warms up.

    Fix the offset from the first complete coherent window. This startup
    interval only affects outputs at or after its last sample.
    """
    if method not in METHODS:
        raise ValueError(f"Unknown method {method!r}")
    if not 0 < probe_hz < sample_hz / 2 or window_samples < 3:
        raise ValueError("Tracker needs an interior probe and at least three samples")
    if method == "kalman" and (kalman_ratio is None or not math.isfinite(kalman_ratio) or kalman_ratio <= 0):
        raise ValueError("Kalman method needs a finite positive Q/R ratio")
    refs = references(sample_hz, probe_hz, window_samples)
    count = len(samples_v)
    warmup = window_samples - 1 if method == "boxcar" else 4 * window_samples - 1
    if count <= warmup:
        return [None] * count
    dc = math.fsum(samples_v[:window_samples]) / window_samples
    if method == "kalman":
        x = y = 0.0
        values = []
        for measured, (gx, gy, h, k) in zip(
            samples_v, kalman_gains(sample_hz, probe_hz, window_samples, kalman_ratio, count)
        ):
            innovation = measured - dc - h*x - k*y
            x += gx*innovation
            y += gy*innovation
            values.append(complex(x, y))
    else:
        mixed = [2 * (value - dc) * refs[index % window_samples] for index, value in enumerate(samples_v)]
        if method == "boxcar":
            running = sum(mixed[:window_samples])
            values = [None] * (window_samples - 1) + [running / window_samples]
            for added, removed in zip(mixed[window_samples:], mixed):
                running += added - removed
                values.append(running / window_samples)
        elif method == "one_pole":
            a = (window_samples - 1) / (window_samples + 1)
            filtered = 0j
            values = []
            for value in mixed:
                filtered = (1-a)*value + a*filtered
                values.append(filtered)
        else:
            cutoff = matched_cutoff_hz(sample_hz, window_samples)
            values = biquad(mixed, *butterworth_coefficients(sample_hz, cutoff))
    values[:warmup] = [None] * warmup
    return values
