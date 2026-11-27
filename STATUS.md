# BRICD ear-EEG status

## Current checkpoint — 27 November 2026, 18:28 IST

- **Scope and state.** Pre-Stage-4 corrections are complete. The 25 Hz amplifier-noise model predicts 6.230020 µV RMS (1.559%). The seeded saved waveform gives 6.618643 µV RMS (1.656%). The 4.000000 µV value applies to ideal independent white ADC samples. Stage 4.1 is the next run.
- **Continuation.** Read `docs/stage4_preflight.md` before Stage 4.1. Apply the corrected PSD predictions, quantify individual and combined error with the ADC modeled, and keep motion, clipping and calibration bias visible. For Stage 4.3–4.5 use the two linearly detrended, scorer-confirmed Wake development windows. Keep the three held-out recordings for evaluation. The source hardware filter response remains unspecified.
- **Sources in this folder.** `Submission_Task.pdf` is the original brief. `docs/local/Ear_EEG_10_Stage_Plan.docx` and `docs/local/Implementation_Blueprint.txt` are byte-for-byte local copies of the supplied planning references. `docs/assignment_checklist.md` is the private brief checklist.
- **Delivery.** The project owner confirmed `Kalash_Bheda_Submission.pdf`. The official cutoff time, time zone and upload route still depend on the invitation.

## Pre-Stage-4 correction evidence — 27 November 2026 (IST)

| Work | Commands run | Verified result |
|---|---|---|
| Noise-model diagnosis | Applied `src.impedance.lock_in_voltage` to the saved original amplifier-noise component at samples 600 through 14999 using 144 disjoint 100-sample windows. | Reproduced the owner's 6.62 µV observation as 6.616811 µV. The old 4 µV budget value assumed independent ADC samples. |
| Corrected noise prediction | `python -m src.recording_checks`, then `python -m src.noise_check` | Set a one-sided 1,975 nV/√Hz input-referred simulation density. The filtered PSD integral and impulse-response covariance both give 6.230020 µV RMS. The saved waveform gives 6.618643 µV RMS, 1.53 empirical standard errors above the predicted power. The illustrative EEG and hum PSD predictions are 4.563408 and 0.852094 µV RMS. See `results/noise_model_check.csv`. |
| Filter-cutoff tolerance and ADC | `python -m src.drawback_preflight` | A ±5% cutoff deviation yields −2.029°/+1.830° path phase error with nominal calibration (−2.121°/+1.916° inferred ear). The modeled ±200 mV, 19-bit ADC has 0.76294 µV per LSB. The new 30 s record saves pre-ADC sum, code, reconstructed voltage and rail flags. Real development-window extrema leave 159.036/93.139 mV of conditional headroom after the probe. The ±199.9 mV hypothetical stress clips 40% of samples. |
| EESM19 reference and Wake audit | `python -m src.eesm19_qc --fetch` and `python -m src.eesm19_qc` | Both scorers assigned Wake with full coverage to all five windows. Study/vendor documentation and exact native dev frames support spatial average referencing. Development means 40.347/106.154 mV and raw SDs 68.554/183.874 µV. Linear detrending reduces the SDs to 65.453/136.527 µV. `docs/eesm19.md` records source hashes, timing, preprocessing and the held-out boundary. |
| Portable checks | `python -m unittest discover -s tests -v` and `python -m src.verify_results --check-archive` | Nine tests passed. Python 3.10.20, 3.12.14 and 3.13.17 reproduced ten artifacts and 15,120 rows within tolerances with exact labels and discrete fields. The saved artifact hashes are checked separately. The earlier same-interpreter byte match was specific to its local rerun. |
| Review report | `tectonic --only-cached --outdir report/.preview report/main.tex`, `pdfinfo report/.preview/main.pdf`, and `pdftoppm -r 110 -png report/.preview/main.pdf report/.preview/review` | Rendered and inspected five pages. The report labels coincident EEG destruction as a limitation and includes the corrected noise model, ADC and component-tolerance results. |

## Stages 1–3 evidence — 27 November 2026 (IST)

### First executed result: noise-off 25 Hz benchmark

From the workspace root, run `python -m src.clean_probe`. The command ran with Python 3.13.17 and wrote `results/clean_25hz.csv`. The input was `configs/baseline.json`, with a 1 nA peak current, 500 samples/s, 100 samples, a fixed 20 kΩ tissue-plus-return term, and additive sources and front-end filtering disabled.

| Quantity | Analytical magnitude (kΩ) | I/Q magnitude (kΩ) | Fit magnitude (kΩ) | Analytical phase (°) | I/Q phase (°) | Fit phase (°) |
|---|---:|---:|---:|---:|---:|---:|
| Ear contact | 381.957275 | 381.957275 | 381.957275 | −28.148387 | −28.148387 | −28.148387 |
| Full measurement path | 399.703226 | 399.703226 | 399.703226 | −26.795775 | −26.795775 | −26.795775 |

Both methods passed the 0.1% magnitude and 0.1° wrapped-phase thresholds. The maximum observed absolute errors were 1.12 × 10⁻¹⁴% and 5.78 × 10⁻¹⁴°, respectively. Both fitted path phasors have negative imaginary parts. The ear estimate subtracts the fixed return from the complex path estimate, before computing magnitude and phase. This result is a simulation against an analytical prediction.

### Workspace and assignment audit

`Submission_Task.pdf` is the original one-page assignment. Its SHA-256 is `41d94e407c07689b2ee7f9f4445085425e29815cfa8c75cddf7dbdfb5278f97b` and matches the copy in `course.zip`. The rendered brief gives the filename `{full_name}_Submission.pdf`, requires a PDF prepared in Overleaf, limits it to five pages including figures and references, and lists 30 November 2026 as the submission date. The private `docs/assignment_checklist.md` transcribes the four questions and Going Beyond prompt. The attached DOCX and pasted handoff define the engineering stages. `PLAN.md` and `COURSE_MAP.md` were prior research and course notes. At intake the workspace had no Git history, source implementation, simulator outcomes, EEG files, or submission artifact. The handoff's numerical examples were predictions.

### Stage 1 — Submission and evidence setup

| Task | State | Evidence or dependency |
|---|---|---|
| 1.1 Delivery | Partially verified | Original date and format verified. The owner confirmed the entrant name and filename. The original invitation is needed to confirm the cutoff time, time zone and delivery route. |
| 1.2 Report | Complete for review | `report/main.tex` has one page per brief question and Going Beyond. `tectonic --only-cached --outdir report/.preview report/main.tex` compiled the local preview using the downloaded bundle. `pdfinfo` confirmed five pages, and all five Poppler renders were visually checked. The frequency and improvement sections await later-stage evidence. |
| 1.3 Project | Complete | Initialized local Git `main`. Added simulation, hardware, tests, settings, figures and report paths. Pinned Python 3.13.17 and Icarus Verilog 12.0 (devel), build `s20150603-1539-g2693dd32b`. `results/manifest.json` supplies source and saved-output SHA-256 fingerprints. |
| 1.4 Claim ledger | Complete | `docs/claims.md` identifies the method, expected and observed values, units and limits. |
| 1.5 EESM19 | Complete | `python -m src.stage_eesm19` acquired five official 30 s ELA windows at native 500 Hz with 15,000 finite samples each. Two participants are for development and three are held out. `docs/eesm19.md` records the channel, reference, units, unknown filter settings and checksums. The exact IDs and source ranges are in `results/eesm19_segments.csv`. |

### Stage 2 — Model and mathematical checks

- **2.1–2.3** The series-path diagram, fixed-return subtraction, 25 Hz benchmark and I/Q derivation are in `docs/measurement.md`. The fitted sine/cosine/DC regression independently agrees with the clean lock-in result above. The changed-return experiment is scheduled for Stage 6.4.
- **2.4** For independent Gaussian sample noise the coherent estimates have coordinate variance `2σ²/N`. The per-coordinate standard deviation is 2.828427 µV and complex RMS error is 4.000000 µV for 20 µV sample noise and 100 samples. High-SNR phase variance is `2σ²/(NA²)` in radians squared. These are analytical results.
- **2.5** `python -m src.rice_check` saved the analytical predictions before the 200,000-trial-per-level simulation. All six first and second moments passed, with a maximum discrepancy of 2.17 standard errors. At `A/s = 2, 3, 5`, prediction was 13.619%, 5.753%, 2.021% and simulation gave 13.517%, 5.758%, 2.024%. At zero input, predicted mean magnitude was 3.54491 µV and simulated mean was 3.55015 µV. See `results/rice_predictions.csv` and `results/rice_simulation.csv`. This coordinate simulation uses independent Gaussian noise. The filtered amplifier noise in Stage 3 is correlated.

### Stage 3 — Synthetic acquisition and validation

| Task | Command that ran | Observed result |
|---|---|---|
| 3.1 Separate components | `python -m src.recording_checks` | Saved 30 s and 15,000 samples, with impedance truth, current and six separate voltage components before and after the filter. The corrected waveform also includes ADC codes and rail flags. Filtered amplifier noise was 20.40775 µV RMS after one second. |
| 3.2 Front-end model | `python -m src.recording_checks` | Used the 8 kHz-grid, fourth-order 100 Hz Butterworth surrogate followed by 16:1 decimation. Calculated gain at 25 Hz was 0.999992400 and phase was −37.748087°. At 10 Hz the gain was 0.999999995 and phase was −14.985255°. |
| 3.3 Forced alias | `python -m src.alias_stress` | All six cases passed. 475 Hz and 525 Hz aliases went from 100 µV peak each to 0.187847 and 0.124565 µV peak, or 54.52 and 58.09 dB attenuation. The seeded broadband stress went from 30.417409 to 0.020920 µV peak at the probe. |
| 3.4 Complex phase sweep | `python -m src.recording_checks` | All 84 I/Q and independent-fit comparisons passed at 10 and 25 Hz, across bypass, raw filtered and calibrated results. Maximum errors were 2.35 × 10⁻¹²% in magnitude and 1.00 × 10⁻¹²° in wrapped phase. |
| 3.5 Synthetic coexistence | `python -m src.recording_checks` | Seven cases passed. The separated 40 Hz rhythm retained 100% of its probe-off amplitude to shown precision. A coincident 20 µV peak 10 Hz rhythm was removed to numerical precision at each of six phases and produced 20 kΩ complex path error (4.385%). The 10/40 Hz pair is motivated by Xu et al., Extended Data Fig. 6. These are synthetic waveform comparisons. |

At the original Stage 1–3 checkpoint the four simulation commands produced nine byte-identical files in an empty output directory on Python 3.13.17. The owner's Linux Python 3.10 rerun passed with small floating-point differences. The current verifier compares regenerated numbers within tolerances and verifies archivals separately. See `results/manifest.json`.

The Stage 2–3 synthetic checks and the Stage 1 recorded-data intake are ready for review. Source hardware filter settings remain unspecified for the EESM19 windows.

### Next task

After review, start Stage 4.1 by measuring each simulated error source in isolation and then together. The frequency scan in 4.3–4.5 uses development participants, with held-out participants reserved for later evaluation. Use the attribution and the recorded-data comparison before selecting the improvement.
