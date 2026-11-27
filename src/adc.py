"""Ideal bipolar, uniform mid-rise ADC with explicit overrange flags."""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class IdealADC:
    """Signed codes cover symmetric input rails, with reconstruction at bin centers."""

    full_scale_peak_v: float
    bits: int

    def __post_init__(self):
        if not math.isfinite(self.full_scale_peak_v) or self.full_scale_peak_v <= 0:
            raise ValueError("Full-scale peak voltage must be finite and positive")
        if type(self.bits) is not int or not 1 <= self.bits <= 53:
            raise ValueError("Ideal converter resolution must be an integer between 1 and 53 bits")

    @property
    def step_v(self):
        return math.ldexp(self.full_scale_peak_v, 1 - self.bits)

    def convert(self, voltage_v):
        """Return signed code, reconstructed volts, and overrange direction (-1, 0, +1)."""
        if not math.isfinite(voltage_v):
            raise ValueError("ADC input must be finite")
        lower_code = -(1 << (self.bits - 1))
        upper_code = -lower_code - 1
        rail = self.full_scale_peak_v
        step = self.step_v
        if voltage_v < -rail:
            code, overrange = lower_code, -1
        elif voltage_v > rail:
            code, overrange = upper_code, 1
        else:
            code, overrange = max(lower_code, min(upper_code, math.floor(voltage_v / step))), 0
        return code, (code + 0.5) * step, overrange
