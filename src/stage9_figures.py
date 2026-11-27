"""Build compact, evidence-linked vector plots for the BRICD report."""

import argparse
import csv
import shutil
import subprocess
from pathlib import Path

from .impedance import ROOT, load_config
from .stage7_cleanup import cleanup_transfer

try:
    import reportlab
    from reportlab.lib.colors import HexColor
    from reportlab.lib.units import mm
    from reportlab.pdfbase.pdfmetrics import registerFont
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen.canvas import Canvas
except ModuleNotFoundError as error:
    raise SystemExit("ReportLab is required for figures: python -m pip install reportlab==4.4.9") from error


INK = "#233243"
MUTED = "#576670"
GRID = "#D2DADF"
BLUE = "#1A5780"
TEAL = "#006E64"
AMBER = "#A85229"
PURPLE = "#765197"
PALE = "#EEF5F7"


def rows(name):
    with (ROOT / "results" / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def label(canvas, x, y, copy, *, size=7.1, color=INK, align="left", bold=False):
    canvas.setFillColor(HexColor(color))
    canvas.setFont("Vera-Bold" if bold else "Vera", size)
    draw = {"left": canvas.drawString, "center": canvas.drawCentredString, "right": canvas.drawRightString}[align]
    draw(x * mm, y * mm, copy)


def line(canvas, x0, y0, x1, y1, color=GRID, width=0.42, dash=()):
    canvas.saveState()
    canvas.setStrokeColor(HexColor(color))
    canvas.setLineWidth(width)
    canvas.setDash(list(dash))
    canvas.line(x0 * mm, y0 * mm, x1 * mm, y1 * mm)
    canvas.restoreState()


def dot(canvas, x, y, color, *, filled=True, square=False, radius=0.9):
    canvas.setStrokeColor(HexColor(color))
    canvas.setFillColor(HexColor(color if filled else "#FFFFFF"))
    canvas.setLineWidth(0.75)
    if square:
        canvas.rect((x - radius) * mm, (y - radius) * mm, 2 * radius * mm, 2 * radius * mm, stroke=1, fill=1)
    else:
        canvas.circle(x * mm, y * mm, radius * mm, stroke=1, fill=1)


class Plot:
    def __init__(self, canvas, bounds, xlim, ylim, xticks, yticks):
        self.canvas = canvas
        self.left, self.bottom, self.right, self.top = bounds
        self.xlim, self.ylim = xlim, ylim
        for x in xticks:
            anchor = self.x(x)
            label(canvas, anchor, self.bottom - 3.6, str(x), align="center", color=MUTED)
        for y in yticks:
            anchor = self.y(y)
            line(canvas, self.left, anchor, self.right, anchor)
            label(canvas, self.left - 2.0, anchor - 0.9, f"{y:g}", align="right", color=MUTED)
        line(canvas, self.left, self.bottom, self.left, self.top, INK)
        line(canvas, self.left, self.bottom, self.right, self.bottom, INK)

    def x(self, value):
        low, high = self.xlim
        return self.left + (self.right - self.left) * (value - low) / (high - low)

    def y(self, value):
        low, high = self.ylim
        return self.bottom + (self.top - self.bottom) * (value - low) / (high - low)

    def series(self, points, color, *, dash=()):
        canvas = self.canvas
        canvas.saveState()
        canvas.setStrokeColor(HexColor(color))
        canvas.setLineWidth(1.12)
        canvas.setDash(list(dash))
        path = canvas.beginPath()
        for index, (x, y) in enumerate(points):
            draw = path.lineTo if index else path.moveTo
            draw(self.x(x) * mm, self.y(y) * mm)
        canvas.drawPath(path)
        canvas.restoreState()


def key(canvas, x, y, text, color, *, marker=False, dash=(), fill=True, square=False):
    if marker:
        dot(canvas, x + 2, y + 0.7, color, filled=fill, square=square)
    else:
        line(canvas, x, y + 0.7, x + 4, y + 0.7, color, 1.1, dash)
    label(canvas, x + 6, y, text, size=6.9)


def frequency_scan(canvas):
    data = [row for row in rows("eesm19_frequency_scan.csv") if row["participant"] == "development_equal_power"]
    points = [(int(row["probe_hz"]), float(row["predicted_relative_rms_pct"])) for row in data]
    coherent_points = [point for point, row in zip(points, data, strict=True) if row["coherent"] == "True"]
    plot = Plot(canvas, (16, 9, 155, 31), (10, 95), (0, 7), range(10, 91, 10), (0, 2, 4, 6))
    label(canvas, 16, 39.2, "Relative path RMS error (%)", bold=True)
    label(canvas, 155, 39.2, "Two Wake development recordings | known nominal front-end response", align="right", color=MUTED)
    for frequency in (50, 60):
        x = plot.x(frequency)
        line(canvas, x, plot.bottom, x, plot.top, AMBER, 0.6, (2.0, 2.0))
    plot.series(points, "#A2B4BE", dash=(1.9, 1.3))
    plot.series(coherent_points, BLUE)
    for row in data:
        if row["coherent"] == "True":
            x, y = plot.x(int(row["probe_hz"])), plot.y(float(row["empirical_relative_rms_pct"]))
            dot(canvas, x, y, BLUE, filled=row["excluded_mains"] != "True", radius=0.65)
    for frequency, offset_x, offset_y, anchor in ((25, 2, 3.0, "left"), (90, -2, 3.2, "right")):
        value = dict(points)[frequency]
        x, y = plot.x(frequency), plot.y(value)
        dot(canvas, x, y, TEAL, filled=False, square=True)
        label(canvas, x + offset_x, y + offset_y, f"{frequency} Hz / {value:.3f}%", color=TEAL, bold=True, align=anchor)
    key(canvas, 16, 34.2, "PSD projection, 1 Hz grid", "#A2B4BE", dash=(1.9, 1.3))
    key(canvas, 59, 34.2, "Coherent prediction", BLUE)
    key(canvas, 97, 34.2, "Coherent replay", BLUE, marker=True)
    key(canvas, 130, 34.2, "Mains excluded", AMBER, dash=(2, 2))
    label(canvas, 85.5, 1, "Probe frequency (Hz)", align="center")


def noise_window(canvas):
    white = {int(row["window_samples"]): row for row in rows("stage6_white_scaling.csv") if row["probe_hz"] == "25"}
    colored = {int(row["window_samples"]): row for row in rows("stage6_colored_psd.csv") if row["probe_hz"] == "25"}
    plot = Plot(canvas, (16, 9, 106, 32), (82, 418), (1.7, 5.0), (100, 200, 400), (2, 3, 4, 5))
    label(canvas, 16, 37.0, "Complex RMS error (µV)", bold=True)
    for data, expected, observed, color, square in (
        (white, "analytical_complex_rms_uv", "observed_complex_rms_uv", BLUE, False),
        (colored, "expected_stage4_psd_complex_rms_uv", "observed_complex_rms_uv", TEAL, True),
    ):
        plot.series([(window, float(row[expected])) for window, row in sorted(data.items())], color)
        for window, row in data.items():
            dot(canvas, plot.x(window), plot.y(float(row[observed])), color, square=square, filled=False)
    label(canvas, 114, 30.1, "25 Hz with boxcar", bold=True)
    key(canvas, 114, 25.5, "White-noise theory", BLUE)
    key(canvas, 114, 21.0, "White simulation", BLUE, marker=True, fill=False)
    key(canvas, 114, 16.5, "Colored EEG PSD", TEAL)
    key(canvas, 114, 12.0, "Colored simulation", TEAL, marker=True, square=True, fill=False)
    label(canvas, 61, 1, "Averaging window N (samples)", align="center")


def eeg_loss(canvas):
    baseline = load_config()
    data = rows("stage7_tone_transfer.csv")
    for probe, left, right in ((25, 16, 77), (90, 93, 154)):
        plot = Plot(canvas, (left, 9, right, 31), (-3.1, 3.1), (0, 135), (-3, -2, -1, 0, 1, 2, 3), (0, 50, 100))
        label(canvas, left, 33, f"{probe} Hz probe", bold=True)
        plot.series([(offset / 20, 100 * abs(cleanup_transfer(probe + offset / 20, probe,
                         baseline["sample_hz"], baseline["average_samples"]))) for offset in range(-60, 61)], BLUE)
        line(canvas, plot.x(0), plot.bottom, plot.x(0), plot.top, MUTED, 0.52, (2, 1.5))
        for row in data:
            if int(row["probe_hz"]) != probe or row["eeg_input_phase_deg"] != "0":
                continue
            offset = float(row["eeg_tone_hz"]) - probe
            if abs(offset) <= 3:
                dot(canvas, plot.x(offset), plot.y(float(row["observed_retained_amplitude_pct"])), TEAL, filled=False)
    label(canvas, 16, 38.4, "Genuine EEG tone amplitude retained (%)", bold=True)
    key(canvas, 108, 38.4, "Theory", BLUE)
    key(canvas, 128, 38.4, "Synthetic tone fit", TEAL, marker=True, fill=False)
    label(canvas, 85, 1, "EEG tone offset from probe (Hz)", align="center")


def tracking_tradeoff(canvas):
    data = {row["method"]: row for row in rows("stage6_motion_summary.csv")
            if (row["probe_hz"], row["window_samples"], row["scenario"]) == ("90", "100", "colored_combined")}
    plot = Plot(canvas, (17, 8.2, 121, 27), (60, 225), (7.0, 10.0), (75, 100, 125, 150, 175, 200, 225), (7, 8, 9, 10))
    label(canvas, 17, 32.1, "Complex step-event RMSE (kΩ)", bold=True)
    styles = {"boxcar": (TEAL, "Boxcar", -2.1, -4.1, "right"),
              "one_pole": (BLUE, "One-pole", 2.2, 0.4, "left"),
              "butterworth": (BLUE, "Butterworth", 2.2, 2.0, "left"),
              "kalman": (PURPLE, "Kalman", -2.0, 1.6, "right")}
    for method, (color, name, dx, dy, alignment) in styles.items():
        row = data[method]
        time, error = float(row["mean_time_to_50_ms"]), float(row["mean_event_rmse_kohm"])
        x_se, y_se = float(row["se_time_to_50_ms"]), float(row["se_event_rmse_kohm"])
        x, y = plot.x(time), plot.y(error)
        line(canvas, plot.x(time - x_se), y, plot.x(time + x_se), y, color, 0.85)
        line(canvas, x, plot.y(error - y_se), x, plot.y(error + y_se), color, 0.85)
        for bound in (error - y_se, error + y_se):
            line(canvas, x - 1, plot.y(bound), x + 1, plot.y(bound), color, 0.75)
        dot(canvas, x, y, color, filled=method != "kalman", square=method == "boxcar", radius=0.66)
        label(canvas, x + dx, y + dy, name, color=color, bold=method == "boxcar", align=alignment, size=7.0)
    label(canvas, 126, 25.6, "90 Hz, N = 100", bold=True)
    label(canvas, 126, 21.1, "100 paired runs · ±1 SE", size=6.8)
    label(canvas, 126, 16.7, "White-noise bandwidth", size=6.8, bold=True)
    label(canvas, 126, 12.2, "Fixed filters 2.50 Hz", size=6.8)
    label(canvas, 126, 8.0, "Kalman 0.884 Hz", size=6.8, color=PURPLE)
    label(canvas, 69, 0.9, "Time to 50% (ms)", align="center")


PLOTS = (("frequency_scan", 43, frequency_scan), ("noise_window", 40, noise_window),
         ("eeg_loss", 42, eeg_loss), ("tracking_tradeoff", 35, tracking_tradeoff))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "report" / "figures")
    parser.add_argument("--png", action="store_true", help="Also render PNGs at 250 dpi with pdftoppm")
    args = parser.parse_args()
    renderer = shutil.which("pdftoppm") if args.png else None
    if args.png and not renderer:
        parser.error("--png requires pdftoppm on PATH")
    font_dir = Path(reportlab.__file__).parent / "fonts"
    registerFont(TTFont("Vera", str(font_dir / "Vera.ttf")))
    registerFont(TTFont("Vera-Bold", str(font_dir / "VeraBd.ttf")))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, height, draw in PLOTS:
        pdf = args.output_dir / f"{name}.pdf"
        canvas = Canvas(str(pdf), pagesize=(160 * mm, height * mm), invariant=True)
        canvas.setTitle(name.replace("_", " ").title())
        draw(canvas)
        canvas.showPage()
        canvas.save()
        if renderer:
            subprocess.run([renderer, "-r", "250", "-png", "-singlefile", str(pdf), str(pdf.with_suffix(""))], check=True)
        print(pdf)


if __name__ == "__main__":
    main()
