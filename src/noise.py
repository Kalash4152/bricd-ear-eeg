"""Stationary noise predictions with one-sided input and two-sided ADC PSDs."""

import math


def amplifier_density_v_per_sqrt_hz(config):
    return config["synthetic"]["amplifier_input_noise_density_nv_per_sqrt_hz"] * 1e-9


def white_input_sample_sd(density_v_per_sqrt_hz, input_rate_hz):
    """A flat one-sided PSD filling DC to the synthesis-grid Nyquist band."""
    return density_v_per_sqrt_hz * math.sqrt(input_rate_hz / 2)


def boxcar_amplitude(offset_hz, sample_hz, window_samples):
    """Signed amplitude of the zero-phase window, with the true delay omitted."""
    cycles = math.remainder(offset_hz, sample_hz) / sample_hz
    if abs(cycles) < 1e-15:
        return 1.0
    return math.sin(math.pi * window_samples * cycles) / (window_samples * math.sin(math.pi * cycles))


def low_pass_power(frequency_hz, input_rate_hz, cutoff_hz):
    """Squared magnitude derived from the fourth-order bilinear Butterworth prototype."""
    ratio = math.tan(math.pi * frequency_hz / input_rate_hz) / math.tan(math.pi * cutoff_hz / input_rate_hz)
    return 1 / (1 + ratio**8)


def midpoint_integral(function, edges, max_step_hz):
    """Integrate smooth pieces separately, including at source band edges."""
    areas = []
    for low, high in zip(edges, edges[1:]):
        intervals = math.ceil((high - low) / max_step_hz)
        step = (high - low) / intervals
        areas.append(step * math.fsum(function(low + (i + 0.5) * step) for i in range(intervals)))
    return math.fsum(areas)


def complex_noise_power(two_sided_adc_psd, sample_hz, probe_hz, window_samples, edges, max_step_hz=0.1):
    """Return 4∫ S_adc(f)|H(f-f0)|² df over one ADC Nyquist interval."""
    def integrand(frequency):
        return two_sided_adc_psd(frequency) * boxcar_amplitude(
            frequency - probe_hz, sample_hz, window_samples
        )**2

    return 4 * midpoint_integral(integrand, edges, max_step_hz)


def input_noise_powers(one_sided_input_psd, config, probe_hz, edges, max_step_hz=0.1):
    """Return ADC sample and lock-in noise powers for a real pre-front-end source.

    Integrating both signed-frequency window weights over the positive input
    band exactly folds the decimation images into the periodic ADC response.
    Each signed side has half the one-sided input PSD.
    """
    sample_hz = config["sample_hz"]
    window_samples = config["average_samples"]
    input_rate_hz = config["oversample_hz"]
    cutoff_hz = config["front_end_cutoff_hz"]

    def output_psd(frequency):
        return one_sided_input_psd(frequency) * low_pass_power(frequency, input_rate_hz, cutoff_hz)

    def weighted_psd(frequency):
        positive = boxcar_amplitude(frequency - probe_hz, sample_hz, window_samples)
        negative = boxcar_amplitude(-frequency - probe_hz, sample_hz, window_samples)
        return 2 * output_psd(frequency) * (positive**2 + negative**2)

    return (
        midpoint_integral(output_psd, edges, max_step_hz),
        midpoint_integral(weighted_psd, edges, max_step_hz),
    )


def line_noise_rms_and_worst(peak_input_v, tone_hz, config, probe_hz):
    """Integrate two PSD impulses for a random-phase tone, then bound coherent phase."""
    sample_hz = config["sample_hz"]
    window_samples = config["average_samples"]
    peak_output = peak_input_v * math.sqrt(low_pass_power(tone_hz, config["oversample_hz"], config["front_end_cutoff_hz"]))
    lower = boxcar_amplitude(tone_hz - probe_hz, sample_hz, window_samples)
    upper = boxcar_amplitude(-tone_hz - probe_hz, sample_hz, window_samples)
    return peak_output * math.hypot(lower, upper), peak_output * (abs(lower) + abs(upper))
