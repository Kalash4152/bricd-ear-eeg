# Report figures and source evidence

The four PDF plots are vector artwork with embedded fonts. The 250 dpi PNGs simplify review. The natural figure width is 160 mm and the panel heights range from 35 to 43 mm.

| Panel | Evidence plotted | Source |
|---|---|---|
| [Frequency scan](frequency_scan.pdf) | Equal-weight development PSD predictions at every integer frequency and boxcar replay at the coherent frequencies. The 25 Hz benchmark and the 90 Hz nominally calibrated choice are labeled. Open markers and dashed vertical lines mark excluded mains. | [`eesm19_frequency_scan.csv`](../../results/eesm19_frequency_scan.csv), `participant=development_equal_power` |
| [Noise versus window](noise_window.pdf) | 25 Hz complex RMS with a boxcar at 100, 200 and 400 samples. Curves connect analytical predictions and symbols show simulations. White and colored EEG are separate cases. | [`stage6_white_scaling.csv`](../../results/stage6_white_scaling.csv) and [`stage6_colored_psd.csv`](../../results/stage6_colored_psd.csv), `probe_hz=25` |
| [EEG loss](eeg_loss.pdf) | Original EEG tone amplitude retained after 100-sample trailing I/Q subtraction. The curve uses the complex two-sideband transfer, and symbols show independent sine fits at ±1 Hz and coincidence. | [`stage7_tone_transfer.csv`](../../results/stage7_tone_transfer.csv), `eeg_input_phase_deg=0`, and [`cleanup_transfer`](../../src/stage7_cleanup.py) |
| [Tracking](tracking_tradeoff.pdf) | Mean complex step-event RMSE versus mean time to half response, with one standard error per axis. The Kalman point uses a different white-noise bandwidth. | [`stage6_motion_summary.csv`](../../results/stage6_motion_summary.csv), `probe_hz=90`, `window_samples=100`, `scenario=colored_combined` |

From the repository root, build the PDFs with Python and ReportLab 4.4.9. The PNG option also requires Poppler's `pdftoppm` on `PATH`.

```powershell
python -m pip install reportlab==4.4.9
python -m src.stage9_figures --png
```

Use `--output-dir` to regenerate the figures without changing the repository copies. The PDF build uses ReportLab's deterministic mode. The numerical stage verifiers regenerate the underlying evidence separately.

## Pre-Stage 9 figure audit

On 27 November 2026 IST, the bundled Python 3.12.14, ReportLab 4.4.9 and Poppler 26.11.0 regenerated each PDF and PNG in the ignored local audit directory. All eight matched the report copies by SHA-256. `pdfinfo` reported one page per PDF at the intended 160 mm width. The saved PNGs were inspected for legibility and clipping. The [hash comparison](../../results/local/pre-stage9-figures/sha256_comparison.csv) stays with the local audit copies.

```powershell
python -m src.stage9_figures --png --output-dir results/local/pre-stage9-figures
```

The audit checked 86 PSD frequencies, 18 coherent candidates and 50/60 Hz exclusions from the saved scan. The labeled 2.428% and 1.203% values use nominal front-end calibration. It checked noise at 100, 200 and 400 samples against the ideal white-noise equation and saved colored-noise values. A direct 100-tap kernel agreed with all six plotted EEG tone fits. The tracker plot uses the four 90 Hz, 100-sample, colored-motion summary rows, each based on 100 paired runs. The marked Kalman point uses 0.884 Hz white-noise bandwidth. The fixed filters use 2.50 Hz.
