# Stage 7 synthetic cleanup and drifting hum

The 25 and 90 Hz runs use the 500 Hz ADC model and the nominal 100 Hz front end. All comparisons on this page are analytical or simulated. The two development recordings and three held-out proposed evaluation recordings were left unopened for these tests. Stage 7.5 and Stage 8 have separate recorded-data evidence.

## 7.1 Subtraction transfer and folded images

Let `H(f) = Σ h[m] exp(−j 2π f m/fs)` with real coefficients and let `ω₀ = 2π f₀/fs`. The complex estimate is `2H[x[n] exp(−jω₀n)]`, where `H[·]` denotes convolution. Reconstructing its real voltage gives `H[x exp(−jω₀n)] exp(+jω₀n) + H[x exp(+jω₀n)] exp(−jω₀n)`. The output left after subtracting that reconstruction has complex response:

```
G(f) = 1 − H(f−f₀) − H(f+f₀)
```

The second term in the subtraction is the opposite frequency translation. Using only a real cosine mixer and its reconstruction also makes image lines. For a unit complex input at `f`, the cosine branch contributes an image `H(f±f₀)/2` at `f±2f₀`. The sine branch contributes its negative at that same image. The branches add at the original frequency. For a real input the method applies to both signed input tones, folds every frequency to `[−fs/2, fs/2)`, and sums all complex coefficients that share a bin before calculating an amplitude. That includes an image coincident with the original line, DC (50 Hz tone/25 Hz probe) and Nyquist (70 Hz tone/90 Hz probe). A 126 Hz tone with a 90 Hz probe generates a cosine-arm line at −194 Hz and the opposite sine-arm line. Their cancellation was checked in the samples. [Folded arm and output fits](../results/stage7_tone_images.csv)

The exact 25 and 90 Hz probes with no simulated EEG cancelled to below `1e−8` µV peak after warm-up. With an EEG tone present, the combined I/Q output retains essentially zero EEG amplitude at either coincident frequency. It retains 59.380% at 26 Hz for a 25 Hz probe, with +68.05° phase change. At 90 Hz the ±1 Hz cases retain 58.915% and 59.034%. The contiguous −3 dB widths around 25 and 90 Hz are 2.4540 and 2.4542 Hz for I/Q subtraction. Sample-based fitted crossings agree with the analytical crossings within 0.00003 Hz. The separately designed causal biquad measures 1.9992 and 2.0043 Hz by the same criterion. A passing broad EEG band result can therefore coexist with substantial narrowband loss. [Complex tone fits](../results/stage7_tone_transfer.csv) · [Notch widths](../results/stage7_notch_width.csv)

## 7.2 Motion residue and timing

The simulated parallel resistance changes from 400 to 600 kΩ at 10 s by a step or a linear 0.5 s ramp. The 8 kHz recurrence solves the sinusoidal-drive capacitor equation exactly within each held-resistance interval and uses midpoint resistance for the ramp. The capacitor state is continuous. The fourth-order front end and ADC sampling follow the existing model. These cleanup cases retain floating-point sample voltages to isolate the digital algorithms from ADC quantization.

The trailing 100-sample estimate is tagged at its last sample. Its weight center lies 49.5 samples or 99 ms earlier. To reconstruct at integer `n`, the offline centered version averages the complex estimates tagged `n+49` and `n+50`. The effective centers straddle `n` by half a sample and the offline method needs 100 ms of future samples. The time integral is `Σ residual²/fs` over one second before motion through one second after motion finishes. Recovery is the first point after motion from which every available forward 20 ms residual RMS block is at most 1 µV. It is a retrospective score in both comparisons.

| Probe and event | Causal / centered peak residue (µV) | Causal / centered energy (µV²s) | Causal / centered recovery (ms) |
|---|---:|---:|---:|
| 25 Hz step | 110.52 / 53.93 | 479.46 / 115.31 | 198 / 98 |
| 25 Hz ramp | 26.08 / 6.42 | 132.95 / 1.87 | 150 / 52 |
| 90 Hz step | 24.38 / 17.10 | 13.10 / 4.34 | 184 / 84 |
| 90 Hz ramp | 4.41 / 1.15 | 3.246 / 0.045 | 56 / 0 |

The centered step produced 53.93 µV of peak pre-event residue at 25 Hz and 8.80 µV at 90 Hz. The offline improvement therefore incurs a timing cost and can alter samples that precede the physical event. For 25 Hz the centered step still distorts the mixed synthetic EEG by about 9.32 µV RMS. [Motion and EEG scores](../results/stage7_motion_cleanup.csv)

## 7.3 Cleanup comparators and raw retention

The shared synthetic background contains a 10 Hz alpha tone and six tones at 25, 26, 40, 89, 90 and 91 Hz with specified ADC-domain peak amplitudes and phases. The reported alpha change integrates two-sided power over `[8,12)` from aligned periods. The five-cycle method fits a single-frequency sine/cosine template with DC using only samples from the previous five completed physical cycles. It holds this fit throughout the next cycle. At 90 Hz the cycle boundaries lie between ADC samples, so the fit uses the actual sample times instead of rounding the period to a fixed number of samples. The causal notch is an independently designed 2 Hz target-width biquad. Kohli and Casson compared a moving-average template and a notch on a head phantom, with different timing choices from this test. [Stage 7 settings](../configs/stage7_cleanup.json) · [Kohli and Casson, ISCAS 2017, Table II](https://pure.manchester.ac.uk/ws/files/64300116/paper.pdf)

| 25 Hz steady method | Recovered EEG RMS distortion (µV) | Remaining probe RMS (µV) | 25 Hz amplitude retained | 26 Hz amplitude retained |
|---|---:|---:|---:|---:|
| Raw | 0.00 | 282.63 | 100% | 100% |
| Trailing I/Q | 9.32 | <0.001 | <0.001% | 59.38% |
| Five-cycle template | 9.24 | <0.001 | <0.001% | 71.44% |
| Causal notch | 8.45 | <0.001 | <0.001% | 70.81% |
| Flagged raw | 135.67 | 135.42 | 913.80% | 168.23% |

The flag is raised when the preceding one-cycle probe estimate differs by more than 12 µV from the trailing long-window estimate. Both correction and raw can be stored, and the tested flagged display selects raw when the flag is raised. The flag fires during 22.8% and 14.6% of the steady 25/90 Hz cases, even though the probe is steady. Switching produces modulation and contaminates the paired recovered-EEG estimate. Its large apparent 25 Hz gain is leakage from the probe, not selective EEG amplification. The paired probe and EEG metrics use differences of separate runs, so the nonlinear flag can change decisions between those runs. Keep the raw waveform available for review without treating this flag as a validated selector. [All cleanup scores](../results/stage7_cleanup_methods.csv)

## 7.4 Drifting hum and fit conditioning

The fundamental is either 0.2 Hz below nominal throughout a trial or begins there and drifts at 0.08 Hz/s. Harmonic order `k` multiplies both the accumulated phase and the instantaneous frequency. The 50/100/150 and 60/120/180 Hz families have relative peak amplitudes 1, 0.1 and 0.05 before applying the modeled front-end gains. Signal synthesis uses the analytic phase trajectory with a fixed Butterworth complex response for each harmonic at the trial's middle frequency. This is a narrowband approximation to filtering a slow chirp. The independent 5 µV sample-noise SD is an ideal ADC-domain white stress and does not reuse the filtered amplifier model or a noise-floor measurement. The input includes a known steady probe, DC and simulated background tones. [Hum settings](../configs/stage7_hum.json)

Fit DC and both probe coordinates for every method. The three hum-aware fits add cosine and sine pairs for each of the three harmonics. The fixed fit uses nominal frequencies. The causal fit estimates the fundamental on the preceding one-second window by a Hann projection with local quadratic interpolation, then holds the estimate through the following 100-sample fit. Its first output is at 1,198 ms, with a 99 ms fit-center-to-output age and a 600 ms prior-center-to-fit-center age. The oracle uses the known synthetic phase trajectory and has no deployable frequency estimate. Column-normalized QR gives fit scores and the smallest singular value and condition number come from the scaled Gram matrix. Four seeded independent phase/noise trials contribute eight nonoverlapping fit windows each per condition. A trial's adjacent fits can share past frequency-estimation samples.

At 90 Hz with the 60 Hz-family slow drift and 10 mV input hum peak, the no-model, fixed, prior estimate and oracle fits leave 7,021.54, 170.85, 122.10 and 1.11 µV RMS of ADC-domain hum. The calibrated probe complex RMSEs are 29.69, 29.69, 20.71 and 1.10 µV. Fixed coherent mains regressors can lower hum in the waveform without reducing bias in an orthogonal probe coordinate. The prior-only estimate has a 0.048 Hz center-frequency RMSE in this slow-drift case, consistent with the 600 ms age times the drift rate.

Across the two slow-drift mains families, the prior estimate reduces probe RMSE by 0.08–0.44%, 0.71–1.14% and 21.3–31.7% at 25 Hz across the 0.1, 1 and 10 mV cases. At 90 Hz those reductions are 4.3–7.1%, 14.1–32.7% and 27.2–30.2%. At a fixed −0.2 Hz offset the gain is larger at 1 mV, with 29.5–30.5% reduction at 25 Hz and 82–86% at 90 Hz. The crossover depends on drift and amplitude. These chosen stress levels have no measured prevalence in the recorded data. At exact probe/harmonic coincidence the design rank drops from nine to seven for all six tested lines. For a probe 0.05 Hz from the 100 Hz harmonic, rank returns but the scaled condition number is 110.89 and the smallest singular value is 0.01276. [Hum fit results](../results/stage7_hum_fit.csv) · [Coincidence and near-coincidence](../results/stage7_hum_rank.csv)

Run from the repository root.

```powershell
python -m src.stage7_cleanup
python -m src.stage7_hum
python -m unittest discover -s tests -v
```
