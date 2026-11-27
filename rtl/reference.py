"""Independent direct integer correlation and sliding-buffer reference models."""

from collections import deque
import math


SAMPLE_MIN = -(1 << 19)
SAMPLE_MAX = (1 << 19) - 1
Q_SCALE = 1 << 15
SAMPLE_RATE = 500


def table(probe_hz):
    """Return the chronological Q1.15 cosine/sine pairs for one exact period."""
    if probe_hz not in (25, 90):
        raise ValueError("Supported reference frequencies are 25 and 90 Hz")
    period = SAMPLE_RATE // math.gcd(probe_hz, SAMPLE_RATE)
    return [tuple(min(Q_SCALE - 1, max(-Q_SCALE, round(value * Q_SCALE))) for value in (
        math.cos(math.tau * probe_hz * n / SAMPLE_RATE),
        math.sin(math.tau * probe_hz * n / SAMPLE_RATE),
    )) for n in range(period)]


def direct_cycles(stimuli, window, refs):
    """Recompute every window from product sums and model one cycle of output delay."""
    recent = deque(maxlen=window)
    accepted = 0
    pending = None
    for _, resetting, valid, sample in stimuli:
        if resetting:
            recent.clear()
            accepted = 0
            pending = None
            yield None
            continue
        yield pending
        pending = None
        if valid:
            recent.append((sample, *refs[accepted % len(refs)]))
            accepted += 1
            if len(recent) == window:
                pending = (sum(x * c for x, c, _ in recent),
                           sum(x * s for x, _, s in recent))


def sliding_cycles(stimuli, window, refs, use_raw):
    """Track the two ring-buffer recurrences without using the direct sums."""
    if use_raw and window % len(refs):
        raise ValueError("Raw history requires the departing and entering references to match")
    memory = [None] * window
    address = phase = count = 0
    in_phase = quadrature = 0
    pending = None
    for _, resetting, valid, sample in stimuli:
        if resetting:
            address = phase = count = 0
            in_phase = quadrature = 0
            pending = None
            yield None
            continue
        yield pending
        pending = None
        if valid:
            cosine, sine = refs[phase]
            if use_raw:
                old = memory[address] if count == window else 0
                change = sample - old
                if not -(1 << 20) <= change < 1 << 20:
                    raise OverflowError("sample difference does not fit 21 signed bits")
                in_phase += change * cosine
                quadrature += change * sine
                memory[address] = sample
            else:
                old_i, old_q = memory[address] if count == window else (0, 0)
                i, q = sample * cosine, sample * sine
                in_phase += i - old_i
                quadrature += q - old_q
                memory[address] = i, q
            address = (address + 1) % window
            phase = (phase + 1) % len(refs)
            count = min(count + 1, window)
            if count == window:
                pending = in_phase, quadrature
