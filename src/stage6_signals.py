"""Ground-truth trajectories and physical envelope transients for Stage 6."""

import cmath
import math

from src.acquisition import adc_samples
from src.impedance import contact_impedance


def motion_signals(config, settings, frequency_hz):
    """Prepare common ADC-domain source arrays and input-equivalent peak truth."""
    rate, grid = config["sample_hz"], config["oversample_hz"]
    cutoff = config["front_end_cutoff_hz"]
    current = config["probe_current_peak_a"]
    count = round(settings["record_duration_s"] * grid)
    oversample, remainder = divmod(grid, rate)
    if remainder or oversample < 1:
        raise ValueError("Stage 6 needs an integer oversampling ratio")
    step_index = round(settings["step_time_s"] * grid)
    ramp_samples = round(settings["ramp_duration_s"] * grid)
    r0 = config["contact"]["parallel_ohm"]
    r1 = settings["parallel_resistance_step_ohm"]
    initial_return = config["return_ohm"]
    series = config["contact"]["series_ohm"]
    cap = config["contact"]["capacitance_f"]
    omega = math.tau * frequency_hz
    carrier = [cmath.exp(1j * omega * n / grid) for n in range(count)]

    def analog(resistance, return_value):
        # Vc is the continuous state. For a constant R on each grid interval,
        # continue from the previous Vc and relax toward the forced sinusoid.
        samples = []
        truth = []
        previous = current / (1/r0 + 1j*omega*cap)
        previous_decay = math.exp(-1 / (grid*r0*cap))
        capacitor_v = previous.real
        last_r = None
        for index, phase in enumerate(carrier):
            r = resistance(index)
            return_here = return_value(index)
            if index:
                forced_next = (previous * phase).real
                forced_now = (previous * carrier[index-1]).real
                capacitor_v = forced_next + (capacitor_v - forced_now) * previous_decay
            if r != last_r:
                previous = current / (1/r + 1j*omega*cap)
                previous_decay = math.exp(-1 / (grid*r*cap))
                last_r = r
            samples.append(capacitor_v + current * (series + return_here) * phase.real)
            if index % oversample == 0:
                truth.append(current * (
                    contact_impedance(frequency_hz, series, r, cap) + return_here
                ))
        return adc_samples(samples, grid, rate, cutoff), truth

    def steady_resistance(_):
        return r0

    def steady_return(_):
        return initial_return

    drift_start, drift_end = (settings[key] for key in ("drift_start_s", "drift_end_s"))

    def drift_resistance(index):
        t = index / grid
        if not drift_start < t < drift_end:
            return r0
        cycle = (t - drift_start) / (drift_end - drift_start)
        return r0 + settings["drift_peak_to_peak_ohm"] * (1 - math.cos(math.tau * cycle)) / 2

    stable = analog(steady_resistance, steady_return)
    stepped = analog(lambda i: r1 if i >= step_index else r0, steady_return)
    ramped = analog(lambda i: r0 + (r1 - r0) * min(1, max(0, (i - step_index) / ramp_samples)), steady_return)
    drifted = analog(drift_resistance, steady_return)
    return_only = analog(steady_resistance, lambda i: initial_return + settings["return_resistance_increase_ohm"]
                         if i >= step_index else initial_return)

    movement = []
    muscle = []
    for i in range(count):
        t = i / grid
        a = (t - settings["step_time_s"]) / settings["movement_sd_s"]
        b = (t - settings["tap_time_s"]) / settings["tap_sd_s"]
        movement.append(settings["movement_peak_v"] * (math.exp(-0.5*a*a) + math.exp(-0.5*b*b)))
        muscle_time = (t - settings["muscle_start_s"]) / settings["muscle_duration_s"]
        if 0 < muscle_time < 1:
            # Deliberate finite synthetic burst, with part of its spectrum above ADC Nyquist.
            tones = settings["muscle_tones_hz"]
            signal = sum(math.cos(math.tau * hz * t + k) for k, hz in enumerate(tones)) / len(tones)
            muscle.append(settings["muscle_input_peak_v"] * math.sin(math.pi * muscle_time)**2 * signal)
        else:
            muscle.append(0.0)
    movement_adc = adc_samples(movement, grid, rate, cutoff)
    muscle_adc = adc_samples(muscle, grid, rate, cutoff)
    with_motion = [a + b for a, b in zip(movement_adc, muscle_adc)]
    return {
        "steady": stable,
        "movement_only": ([a + b for a, b in zip(stable[0], with_motion)], stable[1]),
        "impedance_step_only": stepped,
        "impedance_ramp_only": ramped,
        "impedance_drift_only": drifted,
        "combined_step_and_movement": ([a + b for a, b in zip(stepped[0], with_motion)], stepped[1]),
        "return_only": return_only,
    }
