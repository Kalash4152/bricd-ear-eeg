"""Radix-2 discrete Fourier transform for the standard-library simulation."""

import cmath
import math


def fft(samples, inverse=False):
    """Return the complex DFT, or its 1/N-normalized inverse, of a power-of-two sequence."""
    output = list(map(complex, samples))
    count = len(output)
    if count == 0 or count & (count - 1):
        raise ValueError("FFT requires a nonempty power-of-two length")

    reversed_index = 0
    for index in range(1, count):
        bit = count >> 1
        while reversed_index & bit:
            reversed_index ^= bit
            bit >>= 1
        reversed_index ^= bit
        if index < reversed_index:
            output[index], output[reversed_index] = output[reversed_index], output[index]

    span = 2
    direction = 1 if inverse else -1
    while span <= count:
        half_span = span // 2
        twiddles = [cmath.exp(direction * 1j * math.tau * k / span) for k in range(half_span)]
        for start in range(0, count, span):
            for k, twiddle in enumerate(twiddles):
                first = start + k
                second = first + half_span
                even = output[first]
                odd = output[second] * twiddle
                output[first] = even + odd
                output[second] = even - odd
        span *= 2
    return [value / count for value in output] if inverse else output
