# BRICD ear-EEG impedance study

A coherent lock-in estimates the impedance seen between two ear-EEG measurement terminals while EEG is recorded. This repository contains the circuit model, Python simulations, recorded-background replays, fixed-point RTL and the complete result tables for the five-page report. Inferring the ear contact alone requires a known return impedance.

**[Read the five-page Overleaf report](report/Kalash_Bheda_Submission.pdf)** · [Download the Overleaf project](report/BRICD_Overleaf_Draft.zip) · [Inspect the evidence behind each claim](docs/claims.md)

The supplied Overleaf export passed the [five-page assignment and numerical audit](docs/stage10_export_review.md). Its source is preserved at [bricd-owner-review-v1](https://github.com/Kalash4152/bricd-ear-eeg/tree/bricd-owner-review-v1). The [corrected local proof](report/BRICD_Overleaf_Draft.pdf) and current project ZIP distinguish analog calibration from the single undithered ADC run on page 5. A fresh Overleaf export of that revision is pending.

| Evidence | What the study found |
|---|---|
| Noise-free 25 Hz simulation | I/Q and an independent sine fit both recover 381.957275 kΩ at −28.148387° for the ear and 399.703226 kΩ at −26.795775° for the complete path. |
| Prediction using recorded EEG | Two Wake recordings favor 90 Hz with nominal calibration. With modeled cutoff uncertainty, fixed correction favors 15 Hz and switched calibration favors 75 Hz. The switched prediction at 75 Hz is 1.353% RMS versus 1.374% at 80 Hz. |
| Switched-reference waveform simulation | Before quantization, switching gives less than 0.00003% relative complex path error at all three cutoffs. At a 95 Hz cutoff and a 75 Hz probe, one undithered 19-bit ADC realization gives 14.696% nominal and 0.039% switched error. Its 100 Hz residuals depend on code alignment. Switching masks 360 ms of EEG in each two-second cycle. |
| Digital verification | Icarus matched 46,676 valid I/Q outputs at 25 and 90 Hz across ten configurations. Three held-out EEG recordings were used for synthetic-probe replay. Hardware impedance accuracy and switched EEG preservation remain open experiments. |

## Quick start

From the repository root, run the two offline checks with Python 3.10 or 3.13. They run the 27 unit tests and compare regenerated baseline results with the saved tables and archive hashes.

```powershell
python -m unittest discover -s tests -v
python -m src.verify_results --check-archive
```

## Update GitHub from Windows

In the owner's live folder, run the following command in PowerShell or Command Prompt. Git for Windows and Python must be on PATH. Git Credential Manager handles GitHub sign-in if needed.

```powershell
.\update-github.cmd
```

If the report inputs change, the command rebuilds the local PDF and Overleaf ZIP with Tectonic and Poppler (pdfinfo), checks the five-page limit and updates the report checksums. The command runs the unit tests, commits changed tracked project files and new supported project files, and pushes main to this repository. It also retries an outstanding push when there are no new edits. It reports an error if GitHub has changes that need merging. New file types can be included deliberately with `git add` before running the command. Raw EEG, private coursework, correspondence, personal study material and scratch outputs stay local.

## Find the report and supporting work

| What | Where |
|---|---|
| Latest review report | [Revised five-page draft](report/BRICD_Overleaf_Draft.pdf), [independent review decisions](docs/stage9_red_team_response.md), [LaTeX source and build instructions](report/README.md), [figure index](report/figures/README.md) |
| Updates and handoff | [Status and commands](STATUS.md), [claim ledger](docs/claims.md), [frozen evidence](docs/stage9_evidence.md), [release preparation](docs/stage9_release.md), [report audit and viva](docs/stage10_review.md) |
| Methods and decisions | [Measurement model](docs/measurement.md), [Stage 4 decision](docs/stage4_decision.md), [Stage 5 drawbacks](docs/stage5.md), [Stage 6 tracking](docs/stage6.md), [Stage 7 cleanup](docs/stage7.md), [Stage 8 held-out replay](docs/stage8_replay.md) |
| Generated outputs | [Result tables](results/), [archived verification logs](results/verification/), [figures and source tables](figures/README.md) and [FPGA mapping results](results/stage8_rtl_fpga_mapping.csv) |
| Reproduction inputs | [Python](src/), [settings](configs/), [tests](tests/), [RTL and tool commands](rtl/README.md), [recorded EEG staging](docs/eesm19.md) |
| Data provenance | [EESM19 source, acquisition instructions and participant split](docs/eesm19.md) |

The repository includes the review PDFs and importable LaTeX sources. Some historical checkpoints link to machine-local logs and private source material. The methods, numerical tables, figure inputs and reproduction commands are versioned.

## Reproduce Stages 2–3

Run from the workspace root with Python 3.13.17. These runs use only the Python standard library. The fixed settings and random seed are in `configs/baseline.json`.

```powershell
python --version
python -m src.clean_probe
python -m src.rice_check
python -m src.recording_checks
python -m src.alias_stress
python -m src.noise_check
python -m unittest discover -s tests -v
```

| Evidence | Output |
|---|---|
| Clean 25 Hz, including expected impedance and independent sine fit | `results/clean_25hz.csv` |
| Calculated Rician moments and seeded Gaussian-coordinate simulation | `results/rice_predictions.csv`, `results/rice_simulation.csv` |
| 30 s component-level simulation, with filter bypass and filtered columns | `results/synthetic_30s.csv.gz`, `results/synthetic_record_metadata.csv` |
| Predicted front-end response and measured phase recovery from simulation | `results/front_end_response.csv`, `results/phase_sweep.csv` |
| Predicted and simulated 25 Hz leakage from undersampled interference | `results/alias_stress.csv` |
| Synthetic 10 Hz probe with separate and coincident rhythms | `results/ten_hz_replay.csv` |
| Ideal white bound and preflight PSD/covariance/waveform comparison | `results/noise_model_check.csv` |

The 8 kHz grid represents a fourth-order 100 Hz Butterworth front end using a prewarped bilinear transform, followed by 16:1 decimation. The 30 s CSV records the analog component sum, a bipolar quantized ADC code and its reconstructed voltage, and signed overrange. The phase and coexistence checks isolate the settled, linear front-end response. Filtered amplifier noise in the waveform is correlated. The independent Gaussian coordinates in the Rician check use the ideal white-noise bound. The direct comparator fits a sinusoid and a DC intercept. EEG retention is relative to the probe-off waveform after the front-end filter.

Verify the saved runs with `python -m src.verify_results`. It compares regenerated CSV and gzip CSV values within documented relative and unit-specific tolerances, while comparing settings, row order, labels and discrete codes exactly. `python -m src.verify_results --check-archive` additionally verifies the saved artifacts against their archival SHA-256 hashes. Source fingerprints are in `results/manifest.json`.

[Stage 4 preflight](docs/stage4_preflight.md) records the corrected stationary-noise predictions, cutoff sensitivity and conditional ADC headroom. Run `python -m src.drawback_preflight` for the cutoff and converter checks, or add `--skip-recorded` if the local EEG data are unavailable.

## Reproduce Stage 4

Run `python -m src.error_budget` for the seeded synthetic attribution. With the local EESM19 slices and scorer metadata staged, run `python -m src.eesm19_frequency`, then `python -m src.stage4_decision`. Run `python -m src.verify_stage 4` for numerical regeneration in scratch. The [frequency and improvement decision](docs/stage4_decision.md) links the input evidence, limits, and retained 25 Hz baseline. The [review lessons](docs/review_lessons.md) record the corrections carried forward from Stages 1–3.

## Reproduce Stage 5

Run `python -m src.stage5_interference` for the clock, hum/harmonic, and amplifier flicker checks. Run `python -m src.stage5_converter` for the current sensitivity and converter tests, or add `--skip-recorded` for the synthetic subset. Run `python -m src.verify_stage 5` for the scratch reproduction of the full stage. [Stage 5 methods and results](docs/stage5.md) link the standards, simulations and recorded-background checks.

## Reproduce Stages 6–8

```powershell
python -m src.stage6_tracking
python -m src.stage7_cleanup
python -m src.stage7_hum
python -m src.stage8_replay
python -m rtl.verify
```

Stages 6 and 8.1 need the staged local EEG. Use the tracked selection freeze before evaluation. Stage 7 synthetic checks and Icarus RTL verification are independent of the recordings. Use `python -m src.verify_stage 6`, `7`, or `8` to rerun the corresponding saved tables in scratch. An optional local Vivado script reproduces the separately labeled Artix-7 synthesis example. [Tracking](docs/stage6.md) · [Cleanup and hum](docs/stage7.md) · [Frozen recorded replay](docs/stage8_replay.md) · [RTL](rtl/README.md)

[The Stage 1 dataset record](docs/eesm19.md) explains how `python -m src.stage_eesm19` retrieves and checks the five native EEG windows. Raw EEG and original assignment materials remain local and are Git-ignored. [Report build instructions](report/README.md) and [the Stage 8 RTL record](rtl/README.md) document the tools used.

## Reproduce the Stage 9 analysis

Run `python -m src.stage9_calibration` and `python -m src.stage9_noise_sensitivity` against the saved Stage 4 inputs. Both support `--output-dir` for scratch regeneration. The [frozen evidence index](docs/stage9_evidence.md) maps the report figures and scenarios to their configuration, seeds and result rows. The [Stage 10 scratch reproduction log](docs/stage10_reproduction.md) records environment and checks.
