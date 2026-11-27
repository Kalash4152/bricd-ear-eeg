"""Render the paired Monte Carlo error-delay trade-offs from saved summary rows."""

from src.stage5_figures import label, stroke, svg
from src.trackers import METHODS


COLORS = {"boxcar": "#116792", "one_pole": "#b04438", "butterworth": "#59781b", "kalman": "#7350a0"}
LABELS = {"boxcar": "Boxcar", "one_pole": "One-pole", "butterworth": "Butterworth", "kalman": "Kalman"}


def tradeoff_figure(rows, path):
    """Use common scales within each probe and per-record 95% Gaussian MC intervals."""
    source = [row for row in rows if row["evidence"] == "paired_synthetic_simulation"]
    frequencies = sorted({row["probe_hz"] for row in source})
    scenarios = ("white_step", "colored_combined")
    titles = {"white_step": "Independent ADC white noise",
              "colored_combined": "Filtered amplifier, 1/f EEG, hum and movement"}
    elements = [label(40, 30, "Tracking error and step delay", 22)]
    for column, (method, color) in enumerate(COLORS.items()):
        x = 42 + 170 * column
        elements.append(stroke(x, 53, x+18, 53, color, 3))
        elements.append(label(x+23, 58, LABELS[method], 13))
    for row_index, f in enumerate(frequencies):
        at_probe = [row for row in source if row["probe_hz"] == f]
        maximum = max(row["mean_event_rmse_kohm"] for row in at_probe)
        step = 5 if maximum < 25 else 10
        y_max = (int(maximum/step)+1)*step
        for column, scenario in enumerate(scenarios):
            left, top, width, height = 80 + 480*column, 112 + 285*row_index, 402, 204
            x_scale = lambda value: left + value*width/750
            y_scale = lambda value: top + height*(1-value/y_max)
            elements.append(label(left, top-12, f"{f:g} Hz · {titles[scenario]}", 15))
            for y_value in range(0, y_max+1, step):
                y = y_scale(y_value)
                elements.extend((stroke(left, y, left+width, y, "#dce5eb"),
                                 label(left-8, y+4, str(y_value), 11, "end")))
            for x_value in range(0, 751, 150):
                x = x_scale(x_value)
                elements.extend((stroke(x, top+height, x, top+height+4, "#4a5960"),
                                 label(x, top+height+18, str(x_value), 11, "middle")))
            elements.extend((stroke(left, top, left, top+height, "#4a5960"),
                             label(left+width/2, top+height+39, "Time to 50% of paired step (ms)", 12, "middle"),
                             label(left-3, top+height+38, "kΩ", 12, "end")))
            for method in METHODS:
                group = sorted((row for row in at_probe if row["scenario"]==scenario and row["method"]==method),
                               key=lambda row:row["window_samples"])
                xy = [(x_scale(row["mean_time_to_50_ms"]),y_scale(row["mean_event_rmse_kohm"])) for row in group]
                coordinates = " ".join(f"{x:.2f},{y:.2f}" for x,y in xy)
                color = COLORS[method]
                elements.append(f'<polyline points="{coordinates}" fill="none" stroke="{color}" stroke-width="1.6"/>')
                for row,(x,y) in zip(group,xy):
                    x_error = 1.96*row["se_time_to_50_ms"]*width/750
                    y_error = 1.96*row["se_event_rmse_kohm"]*height/y_max
                    elements.extend((stroke(x-x_error,y,x+x_error,y,color,1.4),
                                     stroke(x,y-y_error,x,y+y_error,color,1.4)))
                    size = {100: 3.0, 200: 4.3, 400: 5.5}[row["window_samples"]]
                    elements.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{size:.2f}" fill="{color}"/>')
    height = 130+285*len(frequencies)
    elements.append(label(40, height-14,
                          "Vertical scale is complex impedance RMSE over ±1 s. Larger markers indicate longer windows.", 12))
    svg(path, 1010, height, "Synthetic complex impedance error versus paired step delay", elements)
