# Stage 5 drawback experiments

The 25 Hz benchmark continues to use 1 nA peak, 500 samples/s and a coherent 100-sample window. Hardware values in this stage describe the model and its documented scenarios.

## 5.1 Clock mismatch

The digital reference remains fixed at 25 Hz on the nominal 500 samples/s grid. Physical samples use `t[n] = n/f_ADC,true`. Consider independent probe and ADC clock errors of 0, ±10, ±100 and ±1,000 ppm of their respective clocks and direct offsets ±0.1 and ±0.5 Hz. The fixed physical hum is 49.8 or 50 Hz. The analytical model uses the frequency inferred by a nominal-rate timestamp, `f_inferred = f_physical × f_ADC,nom / f_ADC,true`. It sums both image terms of the finite window. The simulator independently uses physical sample times and fixed digital phases.

With probe drift of +0.1 Hz, phase advances 7.200° across the nominal 0.2 s window, or 7.128° from first sample to last. The window's measured phasor has +3.484° wrapped bias relative to its phase at the first sample, with 24.266 µV complex error after nominal calibration. A +0.1 Hz **ADC-rate** error instead moves exact physical 50 Hz to 49.990002 Hz on the digital axis. The resulting leakage from a 100 µV peak hum is 0.0424 µV RMS, and the probe-only error is 1.265 µV. Under probe-only drift the 50 Hz hum stays at the coherent null. These clock cases isolate each error without quantization or clipping. [Clock table](../results/stage5_clock.csv) · [Clock plots](../figures/stage5_clock.svg)

## 5.2 Source harmonics and mains

A 1% second harmonic of the injected 1 nA peak current produces 2.977 µV peak across the path at 50 Hz, and 2.972 µV peak at the ADC. With a nominal 100 µV peak input mains fundamental at the same frequency, the physical 50 Hz ADC line spans 96.83–102.78 µV peak over possible relative phases. The coherent 25 Hz window still rejects that exact 50 Hz line to numerical precision. Raw contamination therefore remains visible independently of demodulated bias.

The 50 and 60 Hz families include ±0.2 Hz fundamental drift, with the second and third components at `k × (f_mains + Δf)` and relative peak levels 1, 0.2, 0.1. The probe-current second and third harmonics use respective 1% and 0.3% stress amplitudes. Each case uses 256 independent phase draws and compares the two-sided, finite-window line prediction with the calibrated I/Q simulation. Every individual raw line was also filtered at 8 kHz, sampled after one second, and checked in magnitude and phase by an independent fit. All-line calibrated RMS with ±0.2 Hz drift was 0.846–0.858 µV for 50 Hz and 0.609–0.620 µV for 60 Hz. These levels and independent phases define the synthetic scenario. [Harmonics table](../results/stage5_harmonics.csv)

## 5.3 Amplifier flicker

The assumed input-amplifier PSD is the one-sided white density squared multiplied by `1 + f_c/max(f, 1 Hz)`, with `f_c = 25 Hz`. This makes the input PSD multiplier 3.5 (+5.44 dB) at 10 Hz and 2.0 (+3.01 dB) at 25 Hz. Those multipliers describe one frequency. Lock-in error instead integrates the complete filtered and aliased PSD over the window response, including energy outside that bin. Independent Gaussian white and flicker terms are synthesized at 8 kHz and filtered before decimation. Biological background is kept separate.

| Probe | White + flicker prediction | White + flicker simulation |
|---|---:|---:|
| 10 Hz | 12.092 µV RMS | 12.032 µV RMS |
| 25 Hz | 8.951 µV RMS | 8.826 µV RMS |
| 95 Hz | 5.460 µV RMS | 5.578 µV RMS |

The values are complex voltage error at the ADC before optional conversion. There are 32 independent records with 18 disjoint windows per record. Across the seven frequencies and two conditions, the maximum error-power discrepancy was 1.74 standard errors of the record means. The 25 Hz comparison independently recovers the white-only 6.230 µV RMS prediction before flicker is added. [Flicker table](../results/stage5_flicker.csv) · [Flicker plot](../figures/stage5_flicker.svg)

## 5.4 Current ceiling

IEC 60601-1 edition 3.2 Table 3 lists AC patient auxiliary current in normal and single-fault conditions. The Type B and BF entries are 100/500 µA RMS. Type CF is 10/50 µA RMS. Clause 8.7.4.8 and Figure 19 measure between one patient connection and the other connections connected together or loaded for normal use. A two-contact ear/return path gives one pair for that measurement. A larger montage requires the other electrode and return configurations to be considered under the relevant clauses, including 8.7.4.9 disconnect/earth cases when applicable. The EEG-specific publication is IEC 80601-2-26:2019+AMD1:2024. Device classification, test circuit and hardware compliance remain design dependencies. [IEC edition and scope](https://webstore.iec.ch/en/publication/67497) · [IEC standard, Table 3 and clauses 8.7.3/8.7.4.8](https://mdcpp.com/doc/materialDownload/IEC%2060601-1%202020.pdf) · [EEG particular standard](https://webstore.iec.ch/en/publication/92074)

Clause 201.8.7.1 of the EEG particular standard adds worst-case input-selector and montage-selector settings. The 400 kΩ model evaluates current-source compliance across the contact path. The prescribed IEC measurement uses the Figure 12 measuring network and true RMS as specified in clause 8.7.4.4. For a sinusoid, multiply RMS current by `√2` to compare against peak simulation settings. At 400 kΩ, 100 µA RMS would require 40 V RMS across the path. The simulation uses the minimum of four conditional limits:

- The applicable class and condition entry, expressed as sinusoidal peak current.
- The ADC's nearer rail after measured background extrema and an illustrative 5 mV reserve, divided by `|Z_path G(f₀)|` for this unity-gain model.
- 50 mV peak of assumed current-source voltage available across the path divided by `|Z_path|`.
- An illustrative 500 µV peak limit for the unsuppressed probe in the raw ADC trace, divided by `|Z_path G(f₀)|`.

For the two Wake development windows the reserved ADC-only limits are 386.38 and 221.51 nA peak, and the assumed source compliance gives 125.09 nA peak. The assumed raw-probe limit gives **1.251 nA peak** and binds all these scenarios. The 0.5/1/2 nA cases deliver 199.85/399.70/799.40 µV peak at the ADC, with zero clipping in the recorded-background replays. The 2 nA case exceeds the assumed raw-probe limit. Changing the 500 µV policy or the hypothetical converter and source changes these conditional results.

| Delivered background plus simulated current | 0.5 nA error | 1 nA error | 2 nA error |
|---|---:|---:|---:|
| `sub-001` | 4.488% | 2.245% | 1.122% |
| `sub-002` | 5.085% | 2.542% | 1.272% |

Here error is complex RMS path error relative to the injected probe. The raw ELA background is already sampled, so only the added probe sees the modeled front end. The replay then uses a hypothetical unity-gain 19-bit converter on the sum. Independent coherent blocks remove fitted tones for this sensitivity check. With the same recordings, higher current reduced fractional impedance error while the recovered AC EEG error stayed near 6.35/7.19 µV RMS. It increases the raw tone and cannot separate an EEG component that projects onto it.

## 5.5 Converter range and clipping

At ±200 mV the bipolar mid-rise ADC has step `Δ = 0.4 V / 2^b`. For nominal 399.70 µV peak, the ideal decorrelated quantization calculation gives `20 log10(A√6/Δ) ≈ 6.02b − 52.23 dB`. It is 56.146 dB at 18 ideal bits and 62.166 dB at 19 bits. No physical converter's noise or effective number of bits was measured.

The converter stress injects the probe and known 10/40 Hz synthetic EEG, sums with each stated input offset, digitizes once, and subtracts the window's estimated probe. AC EEG waveform error removes the mean of the reconstruction error, while the result table also retains total error and paired probe-off ADC error. The two recorded-mean offsets in this table set the DC for the same synthetic waveform. The real-background test is in 5.4.

| DC offset at modeled ADC | Clipped at 19 bits | Path magnitude error | AC EEG reconstruction RMS error |
|---|---:|---:|---:|
| 0 mV | 0% | −0.0015% | 0.218 µV |
| +150 mV (stress) | 0% | −0.0015% | 0.218 µV |
| +199.9 mV (stress) | 40% | −34.356% | 59.239 µV |
| +205 mV (stress) | 100% | −100% | 25.493 µV |
| +40.347 mV (recorded mean) | 0% | +0.0019% | 0.218 µV |
| +106.154 mV (recorded mean) | 0% | +0.0125% | 0.217 µV |

Full saturation produces constant codes and zero recovered tones, so path phase is undefined. Its AC error equals the RMS of the lost EEG. Partial saturation adds distortion and residual probe that can exceed that baseline. At 199.9 mV the fitted 10 Hz and 40 Hz output amplitudes are 56.9% and 53.9% of their references. Nonlinear clipping transfers energy between frequencies, so these ratios describe distorted output bins. The ADC control checks rail counts against the analog input thresholds, enforces the half-LSB bound against the clipped analog value, and cross-checks I/Q against the independent sine fit.

Reproduce 5.1–5.3 with `python -m src.stage5_interference`. Reproduce 5.4–5.5 with `python -m src.stage5_converter` after EESM19 staging, or add `--skip-recorded` to run the independent synthetic checks. Converter tables are `results/stage5_current_ceilings.csv`, `results/stage5_current_sweep.csv`, and `results/stage5_converter.csv`. The two module settings files are `configs/stage5_interference.json` and `configs/stage5_converter.json`. `python -m src.verify_stage 5` reruns the six tables and two plots in scratch.
