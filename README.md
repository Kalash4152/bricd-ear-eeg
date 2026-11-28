# BRICD ear-EEG impedance study

This workspace contains a synthetic ear-contact model and independently checked I/Q estimates. Start with [STATUS.md](STATUS.md) for the completed runs, remaining dependencies and the next stage. [Measurement model](docs/measurement.md) and the [claim ledger](docs/claims.md) connect the equations to the results.

The [project handoff instructions](AGENTS.md) explain how to record and resume checkpoints in this folder.

## Find the report and supporting work

| What | Where |
|---|---|
| Latest review report | [Revised five-page draft](report/BRICD_Overleaf_Draft.pdf), [independent review decisions](docs/stage9_red_team_response.md), [LaTeX source and build instructions](report/README.md), [figure index](report/figures/README.md) |
| Updates and handoff | [Status and commands](STATUS.md), [claim ledger](docs/claims.md), [frozen evidence](docs/stage9_evidence.md), [release preparation](docs/stage9_release.md), [report audit and viva](docs/stage10_review.md) |
| Methods and decisions | [Measurement model](docs/measurement.md), [Stage 4 decision](docs/stage4_decision.md), [Stage 5 drawbacks](docs/stage5.md), [Stage 6 tracking](docs/stage6.md), [Stage 7 cleanup](docs/stage7.md), [Stage 8 held-out replay](docs/stage8_replay.md) |
| Generated outputs | [Result tables and verification records](results/), [figures and source tables](figures/README.md), [local synthesis log and RTL vectors](results/local/) |
| Reproduction inputs | [Python](src/), [settings](configs/), [tests](tests/), [RTL and tool commands](rtl/README.md), [recorded EEG staging](docs/eesm19.md) |
| Original materials | `Submission_Task.pdf`, `docs/local/`, `PLAN.md`, `COURSE_MAP.md`, `course/`, `course.zip` |

The named review PDF, build previews, RTL vectors, synthesis log and staged EEG are local files in the project folder. The report and RTL instructions describe how to regenerate the outputs from source.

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
