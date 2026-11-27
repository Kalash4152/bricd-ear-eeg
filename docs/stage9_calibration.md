# Switched ratiometric calibration

## Measurement and cancellation

Place a calibrated 200 kΩ shunt continuously in series with the injected-current loop, outside the two-contact voltage-sense poles. A high-impedance analog multiplexer selects differential voltage across either the electrode path or the shunt for the same analog filter and ADC. Drive the probe and the demodulator from a shared timebase. With true shunt resistance `Rtrue` and slot phasors `Vx = Gx Ix Zpath` and `Vr = Gr Ir Rtrue`, the estimator is `Zhat = Rnom Vx/Vr`. Its multiplicative response is `(Rnom/Rtrue)(Gx/Gr)(Ix/Ir)`. Common complex gain and excitation cancel. The ear-only estimate still uses the known assumed return. Sensing the shunt separately leaves the shunt out of the estimated path and contributes 0.20 mV peak of source compliance at 1 nA.

## Tests and reproduction

`python -m src.stage9_calibration` uses [baseline settings](../configs/baseline.json), [switch settings](../configs/stage9_calibration.json), and the complete coherent [Stage 4 development screen](../results/stage4_decision.csv). `--output-dir <scratch>` directs all four outputs to scratch. The CLI requires one row per coherent candidate and checks the saved error and eligibility fields. The screen used detrended native 30 s ELA Wake recordings from sub-001 and sub-002 at 500 samples/s and a predeclared protected-band limit of 0.5 dB. It used a separate mains exclusion. Native PSD is an aggregate recorded background with unknown acquisition transfer, so its ADC-domain error power is held fixed across modeled cutoff values. Within each cutoff scenario, the actual modeled probe phasor changes.

| Evidence | Input, method and location |
|---|---|
| Switched waveform simulation | 25, 75 and 90 Hz. Path offset 106.154 mV, reference offset 0 V, 8 kHz waveform, continuous fourth-order Butterworth state, 500 samples/s and ideal 19-bit ADC. Guard 80 ms after each switch. Compare analog and reconstructed ADC voltages and cross-check each I/Q ratio against a separate cosine/sine/DC fit. [Waveform summary](../results/stage9_calibration_switch.csv) |
| Prediction with recorded background | At each 95, 100 and 105 Hz common cutoff, compare nominal gain correction, ideal ratio, and a 16-corner sensitivity. Slot-dependent cutoff changes by ±0.1%, gain ±0.1%, phase ±0.05°, and shunt tolerance ±0.1%. The gain/phase budget also represents bounded excitation or switch differences. Add independent first-order phasor noise power and squared complex bias. [Sweep](../results/stage9_calibration_sweep.csv) · [Rank](../results/stage9_calibration_rank.csv) |
| Paired phasor simulation | 20,000 pairs per frequency/cutoff, seed 27121026. Use identical path disturbance for the nominal and ratio methods and an independent reference disturbance for the quotient. Compare mean square to the bias-plus-variance calculation. This check assumes a shared response and per-quotient noise. [Monte Carlo](../results/stage9_calibration_monte_carlo.csv) |

Reference input noise is modeled as an illustrative 50 nV/√Hz white electronics term plus the shunt's Johnson noise PSD `4 k T R` at 300 K (about 57.6 nV/√Hz for 200 kΩ). Propagate both through the actual reference-slot filter and lock-in. The ideal independent converter term is `4 Δ²/(12N)` in the budget. The switched waveform resolves the deterministic rounded codes separately. Across the selected common-response cases, the reference phasor amplitude exceeds its modeled complex RMS noise by over 800×. A real estimator needs a reference validity check. A reused reference error will be shared by successive path estimates.

At 75 Hz the switched waveform with ideal 19-bit conversion gave worst tested relative complex error 0.180% and absolute phase error 0.0714°. The nominal correction on those same ADC samples reached 14.696%. The stationary development model gives the minimum of the worst tested total RMS at 15 Hz (3.760%) with nominal correction under cutoff uncertainty, and 75 Hz (1.353%) with the bounded switched ratio. At 25 and 90 Hz the bounded ratio values are 2.449% and 1.425%. The nominal-cutoff/random-only minimum from Stage 4 remains 90 Hz. The frozen Stage 8 held-out replay evaluates 25 and 90 Hz under the nominal response. The new 75 Hz ranking has development evidence only.

## Implementation consequences

A 2 s cycle spends 200 ms sensing the reference plus two 80 ms guards, so 18% of the EEG channel is masked. It takes another 99 samples before extending the first new 100-sample path estimate past re-entry. Thus 27.9% of the interval has no fresh impedance result. Use explicit validity flags for those gaps. A first circuit test should measure both excitation phasors, ADC settling and sensor loading across a known complex test load. The model covers ideal filtering and conversion with a representative offset step. Real switch charge injection, input impedance and parasitic shunt phase, current source output impedance, electrode polarization, and incremental hardware power remain unmeasured. A parallel reference channel would preserve sample coverage, while its relative complex transfer would require calibration.

## Pre–Stage 9 verification, 27 November 2026 at 21:16 IST

Ran the targeted checks from the repository root on CPython 3.10.20. The calibration run used `configs/baseline.json`, `configs/stage9_calibration.json` and the saved Stage 4 coherent screen. The paired Monte Carlo used 20,000 trials per probe/cutoff and seed 27121026. The analytical noise sweep used the baseline setup and the saved Stage 4 development scan and disjoint-block results.

```powershell
uv run --python 3.10 python -X utf8 -m src.stage9_calibration --output-dir results/local/pre-stage9-reproduction/calibration
uv run --python 3.10 python -X utf8 -m src.stage9_noise_sensitivity --output-dir results/local/pre-stage9-reproduction/noise
Get-Content -Raw -LiteralPath 'results/local/pre-stage9-reproduction/compare.py' | uv run --python 3.10 python -X utf8 -
uv run --python 3.10 python -m unittest discover -s tests -v
```

The scratch comparison used `src.verify_stage.compare` for matching headers, shapes, metadata and numeric tolerances. The five tables also matched the saved copies byte for byte on Python 3.10.20. Scratch outputs and the comparison driver are under the ignored `results/local/pre-stage9-reproduction/` directory. The unit suite passed all 27 tests.

| Table | Rows |
|---|---:|
| [Calibration sweep](../results/stage9_calibration_sweep.csv) | 54 |
| [Switched waveforms](../results/stage9_calibration_switch.csv) | 18 |
| [Phasor Monte Carlo](../results/stage9_calibration_monte_carlo.csv) | 18 |
| [Calibration ranking](../results/stage9_calibration_rank.csv) | 15 |
| [Noise-sensitivity sweep](../results/stage9_noise_sensitivity.csv) | 90 |

An independent Butterworth polynomial and reference-noise calculation reproduced all nine 25/75/90 Hz and 95/100/105 Hz combinations, including the perturbed reference noise in all 16 corners per point. The worst bounded ratio errors were 2.449115%, 1.353354% and 1.424647% at 25, 75 and 90 Hz. The greatest Monte Carlo power discrepancy was 1.7043 standard errors. The five noise profiles returned the expected development frequency minima, 90 Hz without an extra amplifier or with either literature anchor, and 40 Hz under either 1,975 nV/√Hz stress. This verification is part of the pre-freeze checklist. The Stage 9.1 freeze remains pending.

At 21:18 IST, repeated both modules under CPython 3.13.17 for a cross-version check:

```powershell
uv run --python 3.13.17 python -X utf8 -m src.stage9_calibration --output-dir results/local/pre-stage9-reproduction/calibration-py313
uv run --python 3.13.17 python -X utf8 -m src.stage9_noise_sensitivity --output-dir results/local/pre-stage9-reproduction/noise-py313
```

`src.verify_stage.compare` passed all 195 rows across versions. Four tables were byte-identical. In the Monte Carlo table, two power standard-error scores differed by at most `2.22e-16`. The [local comparison log](../results/local/pre-stage9-reproduction/python-version-comparison.txt) records the results.
