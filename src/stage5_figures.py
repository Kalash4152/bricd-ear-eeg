"""Generate Stage 5 clock and flicker SVG plots from the saved CSV tables."""

import csv
from html import escape
import math


BLUE = "#16709c"
ORANGE = "#a94d12"


def read_table(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def label(x, y, value, size=13, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}">'
            f'{escape(value)}</text>')


def stroke(x1, y1, x2, y2, color, width=1):
    return (f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}"'
            f' stroke="{color}" stroke-width="{width}"/>')


def svg(path, width, height, title, elements):
    header = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"'
              f' viewBox="0 0 {width} {height}" role="img"><title>{escape(title)}</title>'
              f'<rect width="100%" height="100%" fill="white"/>'
              '<g fill="#18252c" font-family="Arial, sans-serif">')
    path.write_text("\n".join([header, *elements, "</g></svg>", ""]), encoding="utf-8")


def panel(elements, box, x_ticks, y_ticks, title, xlabel, series):
    left, top, width, height = box
    x0, x1 = x_ticks[0], x_ticks[-1]
    y0, y1 = y_ticks[0], y_ticks[-1]

    def x_axis(value):
        return left + width * (value - x0) / (x1 - x0)

    def y_axis(value):
        return top + height * (y1 - value) / (y1 - y0)

    for y in y_ticks:
        level = y_axis(y)
        elements.append(stroke(left, level, left + width, level, "#dce4e8"))
        elements.append(label(left - 8, level + 4, f"{y:g}", anchor="end"))
    elements.append(stroke(left, top, left, top + height, "#60717a"))
    elements.append(stroke(left, top + height, left + width, top + height, "#60717a"))
    for x in x_ticks:
        position = x_axis(x)
        elements.append(stroke(position, top + height, position, top + height + 4, "#60717a"))
        elements.append(label(position, top + height + 21, f"{x:g}", anchor="middle"))
    elements.append(label(left, top - 12, title, 13))
    elements.append(label(left + width / 2, top + height + 40, xlabel, 12, "middle"))

    for color, mode, points in series:
        coords = [(x_axis(x), y_axis(y)) for x, y in points]
        if mode in ("line", "both"):
            coordinates = " ".join(f"{x:.2f},{y:.2f}" for x, y in coords)
            elements.append(f'<polyline points="{coordinates}" fill="none" stroke="{color}" stroke-width="2"/>')
        if mode in ("dots", "both"):
            for x, y in coords:
                elements.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3" fill="{color}"/>')


def clock_figure(rows, path):
    title = "Lock-in error from separate probe and ADC clock offsets"
    frequency = float(rows[0]["reference_hz"])
    window_seconds = (float(rows[0]["window_samples"]) /
                      float(next(row["physical_adc_hz"] for row in rows if row["perturbed_clock"] == "probe")))
    elements = [label(34, 31, title, 20),
                label(34, 53, f"{frequency:g} Hz reference, nominal calibration and a {window_seconds:g} s window.")]
    max_offset = max(abs(float(row["perturbed_clock_delta_hz"])) for row in rows)
    x_ticks = [max_offset * i / 2 for i in range(-2, 3)]
    for left, clock in ((61, "probe"), (502, "ADC")):
        clock_rows = [row for row in rows if row["perturbed_clock"] == clock]

        def points(hum, value):
            return sorted({(float(row["perturbed_clock_delta_hz"]), float(row[value]))
                           for row in clock_rows if float(row["physical_hum_hz"]) == hum})

        probe = points(50, "probe_only_complex_error_uv")
        probe_step = 10 ** math.floor(math.log10(max(value for _, value in probe))) / 2
        probe_step *= math.ceil(max(y for _, y in probe) / (probe_step * 4))
        clock_label = "Probe" if clock == "probe" else "ADC"
        axis_title = "Probe frequency error (Hz)" if clock == "probe" else "ADC sample-rate error (Hz)"
        panel(elements, (left, 96, 365, 144), x_ticks, [probe_step * i for i in range(5)],
              f"{clock_label} drift: complex probe error (µV)", axis_title, [(BLUE, "both", probe)])
        mains = [(color, "both", points(hum, "simulated_interference_only_rms_uv"))
                 for color, hum in ((BLUE, 49.8), (ORANGE, 50))]
        panel(elements, (left, 330, 365, 144), x_ticks, [0, 0.3, 0.6, 0.9, 1.2],
              f"{clock_label} drift: interference-only RMS (µV)", axis_title, mains)
    elements.extend([stroke(63, 544, 86, 544, BLUE, 2), label(94, 548, "49.8 Hz input hum"),
                     stroke(230, 544, 253, 544, ORANGE, 2), label(260, 548, "50 Hz input hum"),
                     label(494, 548, "Each hum tone has 100 µV peak input.")])
    svg(path, 900, 570, title, elements)


def flicker_figure(rows, path):
    title = "Predicted and simulated amplifier voltage error"
    window = rows[0]["window_samples"]
    elements = [label(33, 33, title, 20),
                label(33, 55, f"Noise-only {window}-sample lock-in after the front end. Lines show PSD predictions and dots show simulation.")]
    series = []
    for color, condition in ((BLUE, "white_only"), (ORANGE, "white_plus_flicker")):
        filtered = [row for row in rows if row["condition"] == condition]
        for mode, source in (("line", "predicted"), ("dots", "simulated")):
            points = [(float(row["probe_hz"]), float(row[f"{source}_adc_domain_complex_rms_uv"]))
                      for row in filtered]
            series.append((color, mode, points))
    panel(elements, (60, 104, 705, 260), [10, 25, 40, 55, 70, 85, 95], [0, 3, 6, 9, 12, 15],
          "Complex lock-in error (µV RMS)", "Probe frequency (Hz)", series)
    elements.extend([stroke(62, 428, 85, 428, BLUE, 2), label(93, 432, "White only"),
                     stroke(220, 428, 243, 428, ORANGE, 2), label(251, 432, "White plus flicker, 25 Hz corner")])
    svg(path, 800, 454, title, elements)


def generate(results_dir, figure_dir):
    figure_dir.mkdir(parents=True, exist_ok=True)
    clock_figure(read_table(results_dir / "stage5_clock.csv"), figure_dir / "stage5_clock.svg")
    flicker_figure(read_table(results_dir / "stage5_flicker.csv"), figure_dir / "stage5_flicker.svg")
