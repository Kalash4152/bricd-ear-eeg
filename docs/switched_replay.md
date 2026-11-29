# Switched calibration replay and quantization sweep

29 November 2026. The assignment calls for a sub-100 Hz probe during EEG recording. The new replay measures what happens to retained EEG and to displayed impedance when the proposed reference switch interrupts acquisition. It uses the frozen held-out EESM19 Wake backgrounds from [Stage 8](stage8_replay.md) and the [Stage 9 switch settings](../configs/stage9_calibration.json).

## Reproduce the results

From the project root, stage the five segment files using the [EESM19 instructions](../README.md) and run:

```powershell
python -m src.switched_replay
python -m unittest discover -s tests
python -m src.verify_stage 8
```

The script writes [48 original replay rows](../results/switched_gap_replay.csv), [24 late-refill rows](../results/switched_late_refill.csv) and [six phase-sweep summaries](../results/switched_adc_phase_sweep.csv). It uses the [baseline](../configs/baseline.json), [held-out replay](../configs/stage8_replay.json) and [calibration schedule](../configs/stage9_calibration.json) settings. Pass `--output-dir` to regenerate into a scratch folder. The unchanged Stage 8 tables check that exposing the original oversampled contact waveform preserves the earlier replay.

## EEG inputs and spectral methods

All records are EESM19 `ds005185` v1.0.2, session `ses-001`, task `sleep`, acquisition `PSG`, native `ELA` at 500 samples/s. The replay window is [600, 630) s, or native indices [300000, 315000). Both scorers labeled each overlapping epoch Wake. Approximate onsets in seconds follow. The [stage-label CSV](../results/eesm19_stage_labels.csv) gives full precision and the [segment manifest](../results/eesm19_segments.csv) gives hashes.

| Participant | Use | Wake epoch onsets, s |
|---|---|---|
| sub-001 | Development | 573, 603 |
| sub-002 | Development | 587, 617 |
| sub-003 | Held out | 592, 622 |
| sub-004 | Held out | 591, 621 |
| sub-005 | Held out | 597, 627 |

The original frequency screen linearly detrends the full 30-second record. It averages three non-overlapping rectangular 5,000-sample periodograms, zero-padded to 8,192 points, using a two-sided power density. The 1 Hz scan projects that density through the shifted boxcar response. The actual time-domain replay uses the 5 Hz coherent grid at 500 samples/s with a 100-sample boxcar.

## Switched gap replay

- The model uses a 1 nA peak probe at 75 or 80 Hz, an ideal 19-bit ADC with ±0.20 V rails and an 8 kHz fourth-order Butterworth front end at 95 or 100 Hz actual cutoff. The synthetic contact and reference are multiplexed before filtering and decimation. Detrended native EEG is already acquired, so it is added at ADC input on the retained path samples. A fixed modeled path DC offset is applied at the mux. The replay omits extra analog noise and uncontrolled switching effects such as charge injection.
- In each two-second cycle the switch departs at 0.8 s. An 80 ms guard, 200 ms reference slot and 80 ms return guard interrupt path recording. The first fresh path estimate arrives after a contiguous 100-sample window. During the interruption the display holds its previous result. After the EEG resumes but before the window refills, probe subtraction uses the last valid path voltage estimate. Each path estimate thereafter uses the latest complete reference slot.
- The simulated contact steps at −100, +180, +440 or +650 ms relative to the switch departure in the cycle beginning at 10 s. It later ramps back. The four timings cover a continuous path window before the gap, the reference slot, refill and fresh tracking after the gap. The quoted 378 ms measures time from the +180 ms step to the first fresh result. A fresh result can still average older samples when the step takes place in the path slot.
- The EEG comparison uses complete 1.64 s retained runs after warm-up. Cleaned and original EEG use exactly the same indices and Hann tapers, normalized by mean-square taper weight. The original alpha (8–12 Hz) and beta (13–30 Hz) powers provide the denominators. The CSV reports ratios of pooled powers and the largest absolute change on an individual retained run. No spectrum bridges a masked interval.

The schedule retains **82%** of EEG and has no fresh impedance estimate for **27.9%** of each cycle. Pooled alpha/beta changes were within **0.15 dB**, with a largest individual retained-run change of **0.2354 dB**. Those comparisons cover the kept samples. An EEG event can still fall in the 360 ms mask. For the step at the midpoint of the reference slot, displayed error over the first 600 ms was **9.96–12.12% RMS**, relative to the time-varying full path. The first 200 ms of fresh outputs after the first refill completion at or after the step gave **0.232–2.888% RMS** across the 48 original cases.

The separate late-refill sweep repeats the same participant, probe and cutoff combinations at +540 and +556 ms, respectively 18 and 2 ms before the first fresh estimate. The first-200-ms path RMS ranges were 6.095–7.503% and 6.879–8.490%. The maximum was sub-005 at 75 Hz with a 95 Hz cutoff. Most of the samples in the first fresh window precede these late steps. Both sweeps use simulated impedance changes on recorded EEG.

## Quantization and reference noise

The ADC sweep uses the frozen 75 Hz waveform, offsets and guards from Table 3 and rotates both input phasors by the same 2,000 equally spaced launch phases at each cutoff. Before converter rounding, the linear filter output is the sum of a DC response and two quadrature responses. The launch phase is removed from nominal correction and cancels in the switched ratio. Phase zero matches all six previously printed ADC cells. The switched complex error ranges from 0.0062% to 0.2026% across the grid. At nominal cutoff its maximum absolute phase error is 0.0843°. The reviewer reported 0.23% and 0.134° from their own sweep. Their inputs and code were unavailable, so the report uses the reproducible results above.

If the reference shunt is exact, the noise-free error factor is `(Gx Ix)/(Gr Ir)`. A 1° phase difference yields `100 × 2 sin(0.5°) = 1.7453%` complex error. The modeled 200 kΩ shunt at 300 K and 50 nV/√Hz reference electronics contribute about 0.12% complex RMS through the denominator at 75 Hz. This is an analytical small-noise contribution. The converter sweep uses deterministic rounding and the replay excludes that additional reference noise.
