# Stage 1–8 quality review and report corrections

27 November 2026, IST. The original [assignment checklist](assignment_checklist.md) governs the five-page report. The stage blueprint governs the evidence sequence. The two supplied review frameworks informed the independent perspectives and release check below.

## Review question

What changes and evidence are needed for the completed Stages 1–8 to support a five-page report with reproducible plots and one justified Going Beyond proposal, within available source and validation limits?

| Perspective | Finding and decision |
|---|---|
| First principles, independent numerical reviewer | Rank calibrated complex error with a separate EEG-preservation constraint. Electronics stress had dominated the synthetic budget. Published noise equivalents change the attribution. The reviewer independently reproduced the 25/75/90 calibration gain and noise calculations, sampled the mismatch interior, and identified an incomplete-grid risk and a fixed corner-noise approximation. The final CLI checks the coherent grid and recalculates reference noise at each cutoff/resistance corner. |
| Outsider, independent sources reviewer | Clarify the difference between known injected path and independently measured human contact impedance. Present one proposal at the start of Page 5. Cite the 1 kHz BioCAS design, the accepted ICM listing and the Kappel/Kidmose impedance observations within their published scope. |
| Alternative design, independent figure reviewer | Tracking did not earn an unconditional replacement. A switched shared-chain ratio directly tests the dominant calibration error. A separate current-sense channel needs a complex transfer calibration. The figure set traces simulated and recorded-background points separately and flags unmatched Kalman bandwidth. |
| Contrarian, author review | Re-rank with cutoff uncertainty before crediting 90 Hz. Bare nominal correction leads to 15 Hz under the worst tested scenarios. The switched model leads to 75 Hz by a small margin over 80 Hz. Holding delivered PSD fixed avoids guessing the source acquisition filter. A separate reviewer reshaped the background by the hypothesized filter ratio and still obtained 75 Hz. Neither calculation establishes a population optimum. |
| Execution, author review | Reproduce the saved stages in scratch, verify numerically across Python versions, audit the four plot sources, and put review artifacts and commands in the live folder. Keep owner submission separate from private Overleaf preparation. |

## Fresh checks

Use CPython 3.10.20 (`uv python find 3.10`) in the repository root unless specified. The checks below were performed during this review, independently of the owner's earlier rechecks.

| Stage | Input and command | Observed result and scope |
|---|---|---|
| 1 | Compared `Submission_Task.pdf` with the same member of `course.zip`, checked the segment manifest, development hashes and sample indices, and ran `python -m src.eesm19_qc` | Brief matched. Five native ELA windows each had 15,000 samples at 500 samples/s in disjoint development and held-out participant groups. Both scorers assigned Wake to all five. Development means were 40.347 and 106.154 mV and detrended SDs were 65.453 and 136.527 µV. Local verification confirmed the spatial average reference evidence collected in [the data note](eesm19.md). Native hardware filters remain unspecified. |
| 2 | `python -m src.verify_results --check-archive` | Regenerated the clean I/Q and independent regression comparisons and the Rician prediction and simulation, along with other baseline artifacts. Ear 381.957275 kΩ at −28.148387° and path 399.703226 kΩ at −26.795775°. Numeric comparisons use tolerance. Archive SHA checks were separate. |
| 3 | `python -m src.verify_results --check-archive` | Reproduced the corrected band-limited noise check, front-end/alias and phase sweep, 30 s acquisition, 10 Hz coincidence, tolerance and headroom. Independent 10 Hz EEG at the probe was lost by subtraction, a limitation. Across Stages 2–3, ten artifacts and 15,120 numeric rows passed. |
| 4 | `python -m src.verify_stage 4` | Eight numerical tables and SVG structure passed. Verified colored source budget and the development screen. The existing 90 Hz result is conditional on nominal calibration. Current report adds the cutoff-aware ranking rather than changing the frozen experiments. |
| 5 | `python -m src.verify_stage 5` | Six tables and two SVG structures passed. The new report leads with a 50 ppm differential clock example, keeps 0.1 Hz as a stress, and derives a case-specific current budget from measured offset scale and simulated residual EEG. |
| 6 | `python -m src.verify_stage 6` | Eight numerical tables and SVG structure passed, including 4,944 scored tracking rows. Boxcar retained at 25 and 90 Hz. Figure distinguishes tuned Kalman at 0.884 Hz white ENBW from the matched fixed 2.5 Hz filters at 90 Hz. |
| 7 | `python -m src.verify_stage 7` | Seven numerical tables passed, including image, notch, motion and hum comparisons. EEG loss at coincidence remains irreversible in the simulated single channel. |
| 8 | `python -m src.verify_stage 8` | Reproduced 90 matched held-out rows, 30 pooled rows and three RTL tables. Icarus freshly matched 46,676 valid integer I/Q pairs across ten configurations. Hardware power, timing closure and human contact validation remain open. |

## Changes tied to the conditional approval

| Finding | Evidence saved |
|---|---|
| C1, missing figures | Four vector plots are embedded and indexed in [the figure source map](../report/figures/README.md). Regeneration in scratch matched all PDF and PNG files byte for byte using the same ReportLab and Poppler versions. Earlier SVG verifiers check structure rather than exact coordinates. |
| C2, omitted calibration error | [Switched-reference methods and results](stage9_calibration.md) combine cutoff bias, delivered-recording noise and slot mismatch. Matched waveform simulation supplies gain and phase against the original nominal-correction baseline. |
| C3, Going Beyond | Page 5 presents the shared-chain shunt ratio, targeted cutoff error, quantified simulation gain and hardware, power, tracking and EEG consequences. |
| I1–I4, engineering framing | [Noise sensitivity](stage9_noise_sensitivity.md), [source audit](stage9_sources.md), an [Epson 50 ppm component specification](https://download.epsondevice.com/td/pdf/td_spxo_spso_mhz/SG-210STF_X1G0041710369_en.pdf), and the tracking plot establish assumptions and their limits. |
| I5, contamination budget | In the Stage 7 [causal step simulation](../results/stage7_motion_cleanup.csv), the probe-only motion residual scales linearly with current. A design example of 10% of 50 µV RMS permits 5 µV RMS residual, giving `1 nA × 5/15.4832 = 0.323 nA` at 25 Hz and `1 nA × 5/2.55953 = 1.954 nA` at 90 Hz. The 25 Hz [converter headroom table](../results/stage5_current_ceilings.csv) gives 222 nA using the largest development-window extremum and a chosen 5 mV reserve. These are illustrative engineering constraints. |
| I6, title and delivery | See [report build and export evidence](../report/README.md) for the final title, page verification and Overleaf status. |

The revised report has engineering evidence for a proposed calibration, including repeatable software tests. The recorded study uses synthetic probes added to real EEG background. A physical switch, repeated 75 Hz held-out evaluation, actual frequency response/noise characterization, and independently measured impedance remain outside these results. The project owner handles final submission.

## Analysis of the second independent report

- The reviewer independently reproduced Stages 2–8 on Python 3.10 and/or 3.13.18 as specified in their report. Their fresh Icarus run matched all 46,676 outputs, and they report a clean Verilator 5.020 lint run. They did not rerun the recording download or Vivado. The local checks above provide separate evidence.
- The held-out values agree with the project's Stage 8 summary. At 90 Hz, Butterworth improved stationary path RMS from 1.80165% to 1.43503% (20.35% lower), whole-trace step-and-ramp RMS from 1.88472% to 1.55558% (17.46% lower), and steady EEG waveform RMS from 1.962 to 1.707 µV. It took 4 ms longer to reach half response. Step-local RMSE was 5.579 versus 5.611 kΩ. At 25 Hz its stationary path RMS improved from 2.569% to 1.969%, while steady EEG waveform error increased from 5.673 to 5.998 µV and the held-out protected-band check failed. These trade-offs support reporting Butterworth's accuracy alongside the frozen boxcar rule and exact coherent nulls. [Summary](../results/stage8_replay_summary.csv) · [Frozen rule](stage6.md)
- The saved nominal-response predictions across 75, 80, 85, 90 and 95 Hz were 1.235%, 1.226%, 1.228%, 1.203% and 1.266%. Their 0.063 percentage-point spread directly supports the plateau wording. The reviewer's separate bootstrap reported 90 Hz leading roughly 77% of resamples and the other four plateau candidates winning the remainder. That distribution is reviewer-supplied and is descriptive of the supplied windows. The report uses the directly reproduced candidate range. The possible high-frequency roll-off is a risk because the native response is unspecified.
- The old 1.25 nA conversion correctly followed the old assumed 500 µV raw probe cap. The revised report replaces the arbitrary cap with an explicit case-specific residual and headroom derivation. The 90 Hz nominal selection, the worst-tested 15 Hz selection with uncorrected cutoff bias, and the 75 Hz switched-model selection answer different questions with the same development screen.
- The Icarus flavor difference is environment provenance. The Stage 8 verifier reports both simulator values and still validates all output counts, mismatches, reference checks and other numerical fields. The original table retains its recorded version.

## Pre–Stage 9 completion

On 27 November 2026 IST, the final [local review PDF](../report/BRICD_Pre_Stage_9_Review.pdf) passed the five-page A4 and figure/caption checks. The claims audit corrected the clock phasor description and limited coherent nulls and RTL coverage to the conditions tested. The 195 new rows, four vector figures and their previews regenerated in scratch. The full suite passed all 27 tests. The [completed checklist](pre_stage9_checklist.md) links the saved runs. The project is at the gate before 9.1.
