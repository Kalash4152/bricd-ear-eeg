"""Render the Stage 4 frequency-scan evidence as a portable SVG."""

import math


def draw_scan(path, rows, settings):
    width, height = 1000, 682
    left, right = 86, 966
    top, top_bottom, lower_top, bottom = 109, 320, 411, 623
    blue, green, purple, brown = "#125681", "#1b6c50", "#6a3e8e", "#a7522e"
    pool = [row for row in rows if row["participant"] == "development_equal_power"]
    grid = [row for row in pool if row["coherent"]]
    subjects = list(dict.fromkeys(row["participant"] for row in rows if row["participant"].startswith("sub-")))
    changes = [row[f"{band}_change_db"] for row in rows if row["coherent"]
               for band in ("alpha", "beta") if row["participant"] in subjects]
    maximum = max(row["predicted_relative_rms_pct"] for row in pool)
    maximum = max(maximum, max(row["empirical_relative_rms_pct"] for row in grid))
    top_base = 10 ** math.floor(math.log10(maximum))
    top_step = max(top_base / 2, math.ceil(maximum / top_base / 5) * top_base / 2)
    top_count = math.ceil(maximum / top_step)
    top_limit = top_count * top_step
    lower_bound, upper_bound = min(-1, math.floor(min(changes))), max(1, math.ceil(max(changes)))
    threshold = settings["maximum_absolute_protected_band_change_db"]
    minimum_hz, maximum_hz = settings["minimum_probe_hz"], settings["maximum_probe_hz"]

    def x(hz):
        return left + (right - left) * (hz - minimum_hz) / (maximum_hz - minimum_hz)

    def y_top(value):
        return top_bottom - (top_bottom - top) * value / top_limit

    def y_lower(value):
        return bottom - (bottom - lower_top) * (value - lower_bound) / (upper_bound - lower_bound)

    elements = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
                f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title description">',
                '<title id="title">Probe-frequency scan on recorded development EEG</title>',
                '<desc id="description">Modeled relative impedance error and recorded EEG band power change '
                'for coherent probes on two development recordings. Nominal 50 and 60 Hz mains are excluded.</desc>',
                f'<rect width="{width}" height="{height}" fill="white"/>',
                '<g font-family="Arial, sans-serif" font-size="13" fill="#23333e">']

    def line(x1, y1, x2, y2, color, weight=1, dash=""):
        elements.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
                        f'stroke="{color}" stroke-width="{weight}" stroke-dasharray="{dash}"/>')

    def text(x_pos, y_pos, label, *, size=13, anchor="start", color="#23333e", weight="normal"):
        elements.append(f'<text x="{x_pos:.2f}" y="{y_pos:.2f}" font-size="{size}" '
                        f'text-anchor="{anchor}" fill="{color}" font-weight="{weight}">{label}</text>')

    def series(data, field, y, color, weights=2, dash=""):
        points = " ".join(f"{x(row['probe_hz']):.2f},{y(row[field]):.2f}" for row in data)
        elements.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="{weights}" '
                        f'stroke-dasharray="{dash}" stroke-linejoin="round"/>')

    text(left, 31, "Probe frequency on two EESM19 development recordings", size=23, weight="bold")
    text(left, 53, "Native 500 Hz, 100-sample boxcar; equal-weight participant error power")
    text(left, 84, "Complex path error (% of simulated probe peak)", size=15, weight="bold")
    text(left, 391, "Band power change after causal I/Q subtraction (dB)", size=15, weight="bold")

    elements.append(f'<rect x="{left}" y="{y_lower(threshold):.2f}" width="{right-left}" '
                    f'height="{y_lower(-threshold)-y_lower(threshold):.2f}" fill="#e9f4eb"/>')
    for hz1, hz2, fill in ((8, 12, "#e6f1e8"), (16, 24, "#f1eaf7")):
        x_start, x_end = x(max(minimum_hz, hz1)), x(min(maximum_hz, hz2))
        if x_end > x_start:
            elements.append(f'<rect x="{x_start:.2f}" y="{top}" width="{x_end-x_start:.2f}" '
                            f'height="{top_bottom-top}" fill="{fill}"/>')
    text(x(13), top + 20, "alpha 8–12 Hz", size=11, color=green)
    text(x(16.5), top + 38, "2× alpha 16–24 Hz", size=11, color=purple)

    for index in range(top_count + 1):
        tick = index * top_step
        line(left, y_top(tick), right, y_top(tick), "#dde2e5")
        text(left - 11, y_top(tick) + 4, f"{tick:g}", anchor="end")
    lower_step = max(1, math.ceil((upper_bound - lower_bound) / 7))
    for tick in range(math.ceil(lower_bound / lower_step) * lower_step, upper_bound + 1, lower_step):
        line(left, y_lower(tick), right, y_lower(tick), "#dde2e5")
        text(left - 11, y_lower(tick) + 4, str(tick), anchor="end")
    for hz in range(minimum_hz, maximum_hz + 1, 5):
        for first, last in ((top, top_bottom), (lower_top, bottom)):
            line(x(hz), first, x(hz), last, "#e4e9ec")
        text(x(hz), bottom + 19, str(hz), anchor="middle")
    for hz in settings["excluded_mains_hz"]:
        for first, last in ((top, top_bottom), (lower_top, bottom)):
            line(x(hz), first, x(hz), last, brown, 1.4, "4 4")
        text(x(hz), top - 7, f"{hz} Hz excluded", size=11, anchor="middle", color=brown)
    for first, last in ((top, top_bottom), (lower_top, bottom)):
        line(left, first, left, last, "#253643")
        line(left, last, right, last, "#253643")

    series(pool, "predicted_relative_rms_pct", y_top, blue, weights=2.5)
    for row in grid:
        fill = "white" if row["excluded_mains"] else blue
        elements.append(f'<circle cx="{x(row["probe_hz"]):.2f}" cy="{y_top(row["empirical_relative_rms_pct"]):.2f}" '
                        f'r="3.4" stroke="{blue}" stroke-width="1.3" fill="{fill}"/>')
    for subject, dash in zip(subjects, ("", "6 4"), strict=True):
        coherent_rows = sorted((row for row in rows if row["participant"] == subject and row["coherent"]),
                               key=lambda row: row["probe_hz"])
        series(coherent_rows, "alpha_change_db", y_lower, green, dash=dash)
        series(coherent_rows, "beta_change_db", y_lower, purple, dash=dash)

    line(left, 343, left + 24, 343, blue, 2.5)
    text(left + 32, 347, "PSD prediction (1 Hz step)")
    elements.append(f'<circle cx="{left + 246}" cy="343" r="3.4" fill="{blue}"/>')
    text(left + 257, 347, "Replay on nonoverlapping 0.2 s windows (coherent grid)")
    text(left + 672, 347, "Open markers: mains diagnostics", color=brown)
    line(left + 450, 387, left + 469, 387, green, 2)
    text(left + 475, 391, "Alpha")
    line(left + 525, 387, left + 544, 387, purple, 2)
    text(left + 550, 391, "Beta")
    text(left + 607, 391, f"Solid: {subjects[0]}   Dashed: {subjects[1]}")
    text(right - 7, y_lower(threshold) - 5, f"±{threshold:g} dB screen", size=11, anchor="end", color=green)
    text((left + right) / 2, 667, "Probe frequency (Hz)", size=14, anchor="middle")
    elements.append("</g></svg>")
    path.write_text("\n".join(elements) + "\n", encoding="utf-8")
