"""Match four trackers and evaluate paired synthetic contact-impedance scenarios."""

import argparse
import cmath
import csv
import math
import random
import statistics
from collections import defaultdict
from pathlib import Path

from src.acquisition import adc_samples, front_end_response
from src.adc import IdealADC
from src.eesm19_frequency import SETTINGS as FREQUENCY_SETTINGS, recorded_participants
from src.error_budget import eeg_cells
from src.impedance import DEFAULT_CONFIG, ROOT, load_config, phase_degrees
from src.noise import amplifier_density_v_per_sqrt_hz, input_noise_powers, white_input_sample_sd
from src.recording_checks import write_table
from src.spectrum import fft
from src.stage6_signals import motion_signals
from src.trackers import (
    METHODS, butterworth_coefficients, fixed_impulse, kalman_gains, matched_cutoff_hz, references, track,
)


SETTINGS = ROOT / "configs" / "stage6_tracking.json"


def rmse(values):
    return math.sqrt(statistics.fmean(abs(value)**2 for value in values))


def mean_se(values):
    return statistics.stdev(values) / math.sqrt(len(values)) if len(values) > 1 else None


def calibrated_response(config, frequency):
    return front_end_response(frequency, config["oversample_hz"], config["front_end_cutoff_hz"])


def smoother_response(method, offset_hz, rate, window):
    omega = math.tau * math.remainder(offset_hz, rate) / rate
    z = cmath.exp(-1j * omega)
    if method == "boxcar":
        return cmath.exp(-1j * omega * (window-1)/2) * (
            math.sin(window*omega/2) / (window*math.sin(omega/2)) if omega else 1
        )
    if method == "one_pole":
        a = (window-1)/(window+1)
        return (1-a)/(1-a*z)
    numerator, (a1, a2) = butterworth_coefficients(rate, matched_cutoff_hz(rate, window))
    b0, b1, b2 = numerator
    return (b0+b1*z+b2*z*z)/(1+a1*z+a2*z*z)


def effective_kalman_enbw(rate, frequency, window, ratio):
    """White-output covariance equivalent per coordinate, averaged over probe phase."""
    covariance_x = covariance_xy = covariance_y = 0.0
    dc_x = dc_y = 0.0
    total = 0
    count = 30 * window
    gains = kalman_gains(rate, frequency, window, ratio, count)
    for index, (gx, gy, h, k) in enumerate(gains):
        a, b, c, d = 1-gx*h, -gx*k, -gy*h, 1-gy*k
        xx = a*a*covariance_x + 2*a*b*covariance_xy + b*b*covariance_y + gx*gx
        xy = a*c*covariance_x + (a*d+b*c)*covariance_xy + b*d*covariance_y + gx*gy
        yy = c*c*covariance_x + 2*c*d*covariance_xy + d*d*covariance_y + gy*gy
        covariance_x, covariance_xy, covariance_y = xx, xy, yy
        dc_x, dc_y = a*dc_x + b*dc_y + gx, c*dc_x + d*dc_y + gy
        if index >= count-window:
            # The initial N-sample mean has unit-input variance 1/N and is
            # independent of the late white innovations to settling precision.
            total += xx + yy + (dc_x**2+dc_y**2)/window
    return rate * total / (8 * window)


def bandwidth_rows(config, settings):
    rate = config["sample_hz"]
    rows = []
    for frequency in settings["probe_frequencies_hz"]:
        for window in settings["comparison_windows"]:
            target = rate/(2*window)
            for method in METHODS[:-1]:
                cutoff = matched_cutoff_hz(rate, window) if method == "butterworth" else None
                impulse = fixed_impulse(method, rate, window, cutoff)
                # Independent frequency integration via discrete Parseval grid.
                grid = [smoother_response(method, index*rate/4096, rate, window) for index in range(4096)]
                integrated = rate/2 * statistics.fmean(abs(value)**2 for value in grid)
                observed = rate/2 * math.fsum(value**2 for value in impulse) / math.fsum(impulse)**2
                if max(abs(observed/target-1), abs(integrated/target-1)) > 0.01:
                    raise RuntimeError("Fixed-filter noise bandwidth misses 1% target")
                rows.append({
                    "evidence": "analytical_with_independent_frequency_integration",
                    "probe_hz": frequency, "window_samples": window, "nominal_duration_s": window/rate,
                    "method": method, "one_pole_a": (window-1)/(window+1) if method == "one_pole" else None,
                    "butterworth_cutoff_hz": cutoff, "target_one_sided_enbw_hz": target,
                    "impulse_one_sided_enbw_hz": observed, "integrated_one_sided_enbw_hz": integrated,
                    "group_delay_ms_dc": 1000*math.fsum(n*h for n,h in enumerate(impulse))/math.fsum(impulse)/rate,
                    "mirror_image_frequency_hz": abs(math.remainder(2*frequency, rate)),
                    "steady_mirror_ripple_pct_of_probe": 100*abs(smoother_response(method, -2*frequency, rate, window)),
                    "startup_first_output_sample": window-1 if method == "boxcar" else 4*window-1,
                })
    return rows


def event_metrics(estimate_adc, truth, response, config, settings, start_s, paired_control_adc=None):
    rate = config["sample_hz"]
    end_index = round((settings["step_time_s"]+settings["settle_test_duration_s"])*rate)
    start = round(start_s*rate)
    event_center = round(settings["step_time_s"]*rate)
    half_span = round(settings["event_half_width_s"]*rate)
    event_start, event_stop = event_center-half_span, event_center+half_span
    peak = abs(truth[0])
    current = config["probe_current_peak_a"]
    if start >= event_start or end_index >= len(truth):
        raise ValueError("Stage 6 scoring intervals must fall inside each warmed record")
    calibrated = [item / response if item is not None else None for item in estimate_adc]
    stationary = [calibrated[i] - truth[i] for i in range(start, event_start)]
    event = [calibrated[i]-truth[i] for i in range(event_start, event_stop)]
    magnitudes = [100*(abs(calibrated[i])/abs(truth[i])-1) for i in range(event_start, event_stop)]
    phases = [phase_degrees(calibrated[i]/truth[i]) for i in range(event_start, event_stop)]
    span = truth[end_index]-truth[event_center-1]
    rise_10 = rise_50 = rise_90 = settling = None
    if paired_control_adc is not None and span:
        paired = [(estimate_adc[index]-paired_control_adc[index])/response for index in range(event_center,end_index+1)]
        progress = [(difference/span).real for difference in paired]
        crossings = [
            next((index*1000/rate for index, fraction in enumerate(progress) if fraction >= level), None)
            for level in (0.1, 0.5, 0.9)
        ]
        rise_10, rise_50, rise_90 = crossings
        outside = [i for i,difference in enumerate(paired,event_center) if abs(difference-span)>0.05*abs(span)]
        earliest_settled = outside[-1]+1 if outside else event_center
        if earliest_settled <= end_index-round(.25*rate):
            settling = (earliest_settled-event_center)*1000/rate
    tail = sum(calibrated[-config["average_samples"]:]) / config["average_samples"] - truth[-1]
    return {
        "stationary_rmse_uv": rmse(stationary)*1e6, "event_rmse_uv": rmse(event)*1e6,
        "event_rmse_kohm": rmse(event)/(1000*current), "event_relative_rmse_pct": 100*rmse(event)/peak,
        "event_magnitude_rmse_pct": rmse(magnitudes), "event_wrapped_phase_rmse_deg": rmse(phases),
        "event_max_error_uv": max(map(abs,event))*1e6,
        "time_to_10_ms": rise_10, "time_to_50_ms": rise_50, "time_to_90_ms": rise_90,
        "rise_10_to_90_ms": rise_90-rise_10 if rise_90 is not None and rise_10 is not None else None,
        "settles_within_five_pct_ms": settling,
        "final_mean_error_real_ohm": tail.real/current,
        "final_mean_error_imag_ohm": tail.imag/current,
        "stationary_windows_samples": len(stationary), "event_samples": len(event),
    }


def score_start(rate, window):
    return max(2, (4 * window - 1)/rate)


def tune(config, settings, signals):
    """Sweep normalized Q/R using only the Stage 4 development waveform loader."""
    rate = config["sample_hz"]
    participants, _ = recorded_participants(load_config(FREQUENCY_SETTINGS), rate, config["average_samples"])
    adc = IdealADC(**config["adc"])
    sets, selected = [], {}
    for frequency in settings["probe_frequencies_hz"]:
        response = calibrated_response(config, frequency)
        step, truth = signals[frequency]["impedance_step_only"]
        base, _ = signals[frequency]["steady"]
        # Native samples already include the release acquisition. Only the injected
        # probe has passed the hypothetical analog front-end at this point.
        observed = []
        for participant in participants:
            offset = [background*1e-6+config["synthetic"]["offset_v"] for background in participant["samples"]]
            waveform = [adc.convert(value+dc)[1] for value,dc in zip(step,offset)]
            control = [adc.convert(value+dc)[1] for value,dc in zip(base,offset)]
            observed.append((participant["participant"],participant["segment_id"],waveform,control))
        for window in settings["comparison_windows"]:
            contenders = []
            target_enbw = rate/(2*window)
            for ratio_100 in settings["kalman_ratios_for_100_samples"]:
                ratio = ratio_100*(100/window)**2
                enbw = effective_kalman_enbw(rate, frequency, window, ratio)
                per_subject = []
                for participant, segment_id, samples, control in observed:
                    estimates = track(samples, rate, frequency, "kalman", window, ratio)
                    paired = track(control,rate,frequency,"kalman",window,ratio)
                    score = event_metrics(estimates,truth,response,config,settings,score_start(rate,window),paired)
                    per_subject.append({
                        "evidence": "recorded_development_with_simulated_probe_and_adc",
                        "probe_hz": frequency, "window_samples": window, "participant": participant,
                        "segment_id": segment_id, "kalman_q_over_r": ratio, "one_sided_white_enbw_hz": enbw,
                        "maximum_allowed_white_enbw_hz": settings["maximum_kalman_white_enbw_ratio"]*target_enbw,
                        "stationary_rmse_uv": score["stationary_rmse_uv"],
                        "step_event_rmse_uv": score["event_rmse_uv"],
                        "time_to_50_ms": score["time_to_50_ms"],
                    })
                pooled = rmse(row["step_event_rmse_uv"] for row in per_subject)
                eligible = enbw <= settings["maximum_kalman_white_enbw_ratio"]*target_enbw
                contenders.append((pooled, eligible, ratio, enbw, per_subject))
            best = min((case for case in contenders if case[1]), default=None)
            if best is None:
                raise RuntimeError("Kalman Q/R sweep found no noise-eligible ratio")
            for pooled, eligible, ratio, enbw, per_subject in contenders:
                frozen = ratio == best[2]
                for row in per_subject:
                    row.update(eligible=eligible, chosen=frozen, pooled_equal_subject_event_rms_uv=pooled)
                    sets.append(row)
                if frozen:
                    selected[(frequency,window)] = {
                        "evidence": "frozen_development_selection",
                        "probe_hz": frequency, "window_samples": window, "kalman_q_over_r": ratio,
                        "one_sided_white_enbw_hz": enbw, "stage5_frontend_cutoff_hz": config["front_end_cutoff_hz"],
                        "pooled_equal_subject_event_rms_uv": pooled,
                        "development_participants": " ".join(row["participant"] for row in per_subject),
                        "selection_rule": "minimum equal-subject event RMS subject to white ENBW cap",
                    }
    return sets, list(selected.values())


def white_checks(config, settings):
    rate = config["sample_hz"]
    sd = config["synthetic"]["ideal_white_sample_sd_v"]
    count = settings["white_windows_per_size"]
    rows = []
    for window in settings["comparison_windows"]:
        rng = random.Random(config["seed"] + settings["seed_offset"] + window)
        reference = {f: references(rate, f, window) for f in settings["probe_frequencies_hz"]}
        scores = {f: [] for f in reference}
        for _ in range(count):
            samples = [rng.gauss(0, sd) for _ in range(window)]
            for f, kernel in reference.items():
                scores[f].append(2/window * sum(value*ref for value, ref in zip(samples, kernel)))
        for f, coordinates in scores.items():
            components = ([value.real for value in coordinates], [value.imag for value in coordinates])
            expected = 2 * sd**2/window
            powers = [statistics.variance(component) for component in components]
            tolerance = settings["white_variance_relative_tolerance"]
            if any(abs(power/expected-1) > tolerance for power in powers):
                raise RuntimeError(f"White-noise coordinate variance failed at {f:g} Hz, N={window}")
            error_rms = rmse(coordinates)
            rows.append({
                "evidence": "simulation_with_analytical_white_bound",
                "probe_hz": f, "window_samples": window, "windows": count, "input_white_sd_uv": sd*1e6,
                "expected_coordinate_variance_uv2": expected*1e12,
                "real_variance_uv2": powers[0]*1e12, "imag_variance_uv2": powers[1]*1e12,
                "real_variance_standard_error_uv2": powers[0]*1e12*math.sqrt(2/(count-1)),
                "imag_variance_standard_error_uv2": powers[1]*1e12*math.sqrt(2/(count-1)),
                "coordinate_correlation": statistics.correlation(*components),
                "observed_complex_rms_uv": error_rms*1e6,
                "analytical_complex_rms_uv": math.sqrt(2*expected)*1e6,
                "doubling_gain_db": None,
                "observed_minus_expected_one_step_gain_db": None,
                "seed": config["seed"] + settings["seed_offset"] + window,
            })
    previous = {}
    for row in rows:
        f = row["probe_hz"]
        before = previous.get(f)
        if before is not None and before["window_samples"]*2 == row["window_samples"]:
            gain = 20 * math.log10(before["observed_complex_rms_uv"]/row["observed_complex_rms_uv"])
            delta = gain - 10*math.log10(2)
            if abs(delta) > settings["white_gain_tolerance_db"]:
                raise RuntimeError("White-noise scaling failed the paired window-doubling tolerance")
            row.update(doubling_gain_db=gain, observed_minus_expected_one_step_gain_db=delta)
        previous[f] = row
    return rows


def simulate_records(config, settings, signals, frozen):
    rate, grid = config["sample_hz"], config["oversample_hz"]
    stride = grid // rate
    cutoff = config["front_end_cutoff_hz"]
    synth = config["synthetic"]
    windows = settings["comparison_windows"]
    adc = IdealADC(**config["adc"])
    cutoff_by_probe = {f: calibrated_response(config, f) for f in signals}
    count = round(settings["record_duration_s"]*rate)
    noise_sd = white_input_sample_sd(amplifier_density_v_per_sqrt_hz(config), grid)
    white_sd = synth["ideal_white_sample_sd_v"]
    rng = random.Random(config["seed"]+settings["seed_offset"])
    eeg_size, cells = eeg_cells(config, count)
    eeg_coeff = [(index, eeg_size*math.sqrt(power)/2, calibrated_response(config, f))
                 for index,f,power in cells]
    hum_hz = synth["hum_hz"]
    hum_carrier = [cmath.exp(1j*math.tau*hum_hz*index/rate)*calibrated_response(config,hum_hz)
                   for index in range(count)]
    ratio = {(row["probe_hz"],row["window_samples"]):row["kalman_q_over_r"] for row in frozen}
    result = []
    color_power = defaultdict(list)

    def add_result(record_id, frequency, window, scenario, waveform, truth, clips, control_waveform=None):
        response = cutoff_by_probe[frequency]
        for method in METHODS:
            chosen = ratio[frequency,window] if method == "kalman" else None
            scored = track(waveform, rate, frequency, method, window, chosen)
            paired = track(control_waveform,rate,frequency,method,window,chosen) if control_waveform is not None else None
            metrics = event_metrics(scored,truth,response,config,settings,score_start(rate,window),paired)
            side_cases = settings["tap_time_s"], settings["muscle_start_s"]
            for special, center in zip(("tap", "muscle"), side_cases):
                radius = round(settings["event_half_width_s"]*rate)
                target = round(center*rate)
                errors = [p/response - v for p,v in zip(scored[target-radius:target+radius], truth[target-radius:target+radius])]
                metrics[f"{special}_window_rmse_uv"] = 1e6*rmse(errors)
            result.append({
                "evidence": "paired_synthetic_simulation" if record_id else "deterministic_simulation",
                "probe_hz": frequency, "window_samples": window, "method": method,
                "kalman_q_over_r": chosen, "scenario": scenario, "record": record_id,
                "seed": config["seed"]+settings["seed_offset"], "adc_clipped_sample_count": clips,
                **metrics,
            })

    def digitize(values, noise):
        converted = [adc.convert(value+disturbance+synth["offset_v"]) for value,disturbance in zip(values,noise)]
        return [sample[1] for sample in converted], sum(sample[2]!=0 for sample in converted)

    for f, source in signals.items():
        _, return_truth = source["return_only"]
        expected = settings["return_resistance_increase_ohm"]
        recovered_return = (return_truth[-1]-return_truth[0]) / config["probe_current_peak_a"]
        if abs(recovered_return-expected)>1e-8:
            raise RuntimeError("Configured return change does not equal physical path change")
        zeros = [0.0]*count
        clean_waveforms = {name: digitize(waveform,zeros) for name,(waveform,_) in source.items()}
        for scenario, (_,truth) in source.items():
            if scenario == "steady":
                continue
            noisy,clipping = clean_waveforms[scenario]
            measure = scenario in ("impedance_step_only","impedance_ramp_only","combined_step_and_movement","return_only")
            control = clean_waveforms["movement_only" if scenario=="combined_step_and_movement" else "steady"][0] if measure else None
            for window in windows:
                add_result(0,f,window,scenario,noisy,truth,clipping,control)
            if scenario == "return_only":
                # Independently average calibrated physical path estimates after the change.
                for window in windows:
                    for method in METHODS:
                        chosen = ratio[f,window] if method=="kalman" else None
                        series = track(noisy,rate,f,method,window,chosen)
                        mean_change = (sum(series[-window:])-sum(series[round(8*rate):round(8*rate)+window]))/window
                        false_ear = mean_change/cutoff_by_probe[f]/config["probe_current_peak_a"]
                        if abs(false_ear-expected)>1000:
                            raise RuntimeError("Digitized return-only result failed the +/-1 kOhm attribution check")
                        row = next(r for r in reversed(result) if r["probe_hz"]==f and r["window_samples"]==window
                                   and r["scenario"]=="return_only" and r["method"]==method)
                        row.update(return_only_false_ear_real_ohm=false_ear.real,
                                   return_only_false_ear_imag_ohm=false_ear.imag)

    scenarios = ("white_step","colored_combined")
    for record_id in range(1,settings["record_count_per_noisy_scenario"]+1):
        white = [rng.gauss(0,white_sd) for _ in range(count)]
        amp = adc_samples([rng.gauss(0,noise_sd) for _ in range(count*stride)],grid,rate,cutoff)
        bins = [0j]*eeg_size
        for index,scale,gain in eeg_coeff:
            bins[index] = complex(rng.gauss(0,scale),rng.gauss(0,scale))*gain
            bins[-index] = bins[index].conjugate()
        eeg = [value.real for value in fft(bins,inverse=True)[:count]]
        hum_phase = cmath.rect(synth["hum_peak_v"],rng.uniform(0,math.tau))
        colored = [a+b+(phase*hum_phase).real for a,b,phase in zip(amp,eeg,hum_carrier)]
        for f, source in signals.items():
            for window in windows:
                eeg_output = track(eeg,rate,f,"boxcar",window)
                scores = eeg_output[2*window-1::window]
                color_power[f,window].append(statistics.fmean(abs(estimate)**2 for estimate in scores))
            for scenario, physical, noise, base in zip(
                scenarios,("impedance_step_only","combined_step_and_movement"),(white,colored),("steady","movement_only")
            ):
                waveform,truth = source[physical]
                observed,clipping = digitize(waveform,noise)
                paired,_ = digitize(source[base][0],noise)
                for window in windows:
                    add_result(record_id,f,window,scenario,observed,truth,clipping,paired)

    for row in result:
        row.setdefault("return_only_false_ear_real_ohm",None)
        row.setdefault("return_only_false_ear_imag_ohm",None)
    return result,color_power


def color_rows(config, settings, powers):
    synth = config["synthetic"]
    low,high = synth["eeg_1_over_f_band_hz"]
    scale = synth["eeg_1_over_f_input_rms_v"]**2/math.log(high/low)
    rows = []
    for (frequency,window), observations in powers.items():
        _, expected = input_noise_powers(lambda hz:scale/hz,dict(config,average_samples=window),frequency,(low,high),.025)
        power = statistics.fmean(observations)
        se = mean_se(observations)
        difference_se = (power-expected)/se
        if abs(difference_se)>settings["psd_tolerance_standard_errors"]:
            raise RuntimeError(f"Colored prediction disagrees at {frequency:g} Hz N={window}: {difference_se:g} SE")
        rows.append({
            "evidence":"simulation_with_analytical_filtered_eeg_psd",
            "probe_hz":frequency,"window_samples":window,"independent_records":len(observations),
            "expected_stage4_psd_complex_rms_uv":math.sqrt(expected)*1e6,
            "observed_complex_rms_uv":math.sqrt(power)*1e6,
            "power_standard_error_uv2":se*1e12,"power_difference_se":difference_se,
            "seed":config["seed"]+settings["seed_offset"],
        })
    return rows


def summarize(records, frozen, rate):
    groups = defaultdict(list)
    for row in records:
        groups[row["probe_hz"],row["window_samples"],row["scenario"],row["method"]].append(row)
    enbw = {(row["probe_hz"],row["window_samples"]):row["one_sided_white_enbw_hz"] for row in frozen}
    keys = (
        "stationary_rmse_uv","event_rmse_uv","event_rmse_kohm","event_relative_rmse_pct",
        "event_magnitude_rmse_pct","event_wrapped_phase_rmse_deg","event_max_error_uv",
        "time_to_50_ms","rise_10_to_90_ms","settles_within_five_pct_ms","tap_window_rmse_uv","muscle_window_rmse_uv",
        "return_only_false_ear_real_ohm","return_only_false_ear_imag_ohm",
    )
    rows = []
    for (f,window,scenario,method), cohort in groups.items():
        one_sided = enbw[f,window] if method=="kalman" else rate/(2*window)
        summary = {
            "evidence":cohort[0]["evidence"],"probe_hz":f,"window_samples":window,"method":method,
            "kalman_q_over_r":cohort[0]["kalman_q_over_r"],"scenario":scenario,
            "records":len(cohort),"one_sided_white_enbw_hz":one_sided,
            "total_adc_clips":sum(row["adc_clipped_sample_count"] for row in cohort),
        }
        for key in keys:
            values = [row[key] for row in cohort if row[key] is not None]
            summary[f"mean_{key}"] = statistics.fmean(values) if values else None
            summary[f"se_{key}"] = mean_se(values)
            if key in ("time_to_50_ms","settles_within_five_pct_ms"):
                summary[f"records_with_{key}"] = len(values)
        baseline = groups[f,window,scenario,"boxcar"]
        if [row["record"] for row in cohort] != [row["record"] for row in baseline]:
            raise RuntimeError("Synthetic tracker comparison lost pairing")
        for key in ("event_rmse_uv","time_to_50_ms"):
            paired = [a[key]-b[key] for a,b in zip(cohort,baseline) if a[key] is not None and b[key] is not None]
            summary[f"paired_mean_delta_{key}"] = statistics.fmean(paired) if paired else None
            summary[f"paired_se_delta_{key}"] = mean_se(paired)
        rows.append(summary)
    return rows


def candidate_rows(summary, config, settings):
    window = config["average_samples"]
    rate = config["sample_hz"]
    rows = []
    for f in settings["probe_frequencies_hz"]:
        cases = {row["method"]:row for row in summary if row["probe_hz"]==f and row["window_samples"]==window
                 and row["scenario"]=="colored_combined"}
        baseline = cases["boxcar"]
        eligible = []
        challengers = []
        for method,row in cases.items():
            noise_ratio = row["mean_stationary_rmse_uv"]/baseline["mean_stationary_rmse_uv"]
            meets = bool(
                method!="boxcar" and noise_ratio<=1.10
                and row["one_sided_white_enbw_hz"]<=settings["maximum_kalman_white_enbw_ratio"]*rate/(2*window)
                and row["paired_mean_delta_event_rmse_uv"]<0 and row["paired_mean_delta_time_to_50_ms"]<0
                and row["records_with_time_to_50_ms"]==row["records"]
            )
            if method!="boxcar":
                challengers.append(row)
            if meets:
                eligible.append(row)
            rows.append({
                "evidence":"paired_synthetic_pre_evaluation_screen","probe_hz":f,
                "window_samples":window,"method":method,"kalman_q_over_r":row["kalman_q_over_r"],
                "stationary_complex_rmse_ratio_vs_boxcar":noise_ratio,
                "event_rmse_delta_vs_boxcar_uv":row["paired_mean_delta_event_rmse_uv"],
                "time_to_half_delta_vs_boxcar_ms":row["paired_mean_delta_time_to_50_ms"],
                "eligible_for_replacement":meets,
            })
        by_delay = lambda row: row["mean_time_to_50_ms"]
        winner = min(eligible,key=by_delay)["method"] if eligible else "boxcar"
        challenger = min(challengers,key=by_delay)["method"]
        for row in rows:
            if row["probe_hz"]==f:
                row.update(selected_for_held_out=row["method"]==winner,
                           fastest_challenger=row["method"]==challenger)
    return rows


def finish_evaluation(config, settings, signals, frozen, output_dir, figure_dir):
    white = white_checks(config,settings)
    write_table(output_dir/"stage6_white_scaling.csv",white)
    records,powers = simulate_records(config,settings,signals,frozen)
    write_table(output_dir/"stage6_colored_psd.csv",color_rows(config,settings,powers))
    write_table(output_dir/"stage6_motion_records.csv",records)
    summary = summarize(records,frozen,config["sample_hz"])
    write_table(output_dir/"stage6_motion_summary.csv",summary)
    candidates = candidate_rows(summary,config,settings)
    write_table(output_dir/"stage6_decision.csv",candidates)
    from src.stage6_figures import tradeoff_figure
    figure_dir.mkdir(parents=True,exist_ok=True)
    tradeoff_figure(summary,figure_dir/"stage6_tradeoff.svg")
    for row in candidates:
        if row["selected_for_held_out"]:
            print(f"{row['probe_hz']:g} Hz N={row['window_samples']}: selected {row['method']} for held-out")
    print(f"Saved {len(records)} scored tracker runs and {len(summary)} summary rows.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--settings", type=Path, default=SETTINGS)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--figure-dir", type=Path, default=ROOT / "figures")
    parser.add_argument("--tune-only", action="store_true")
    args = parser.parse_args()
    config, settings = load_config(args.config), load_config(args.settings)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    fixed = bandwidth_rows(config, settings)
    write_table(args.output_dir / "stage6_fixed_bandwidth.csv", fixed)
    signals = {frequency: motion_signals(config, settings, frequency)
               for frequency in settings["probe_frequencies_hz"]}
    sweep, frozen = tune(config, settings, signals)
    write_table(args.output_dir / "stage6_kalman_tuning.csv", sweep)
    write_table(args.output_dir / "stage6_kalman_frozen.csv", frozen)
    for row in frozen:
        print(f"{row['probe_hz']:g} Hz N={row['window_samples']}: "
              f"frozen Q/R={row['kalman_q_over_r']:.6g}, ENBW={row['one_sided_white_enbw_hz']:.5f} Hz")
    if not args.tune_only:
        finish_evaluation(config, settings, signals, frozen, args.output_dir, args.figure_dir)


if __name__ == "__main__":
    main()
