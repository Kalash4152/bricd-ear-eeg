# Stage 4 preflight corrections

## Amplifier noise and normalization

`configs/baseline.json` specifies a **one-sided, input-referred voltage noise density of 1,975 nV/√Hz**. This is a simulation assumption at the input of the 100 Hz front end, chosen to preserve an approximately 20 µV post-filter RMS level. A hardware noise-density measurement is still needed to replace it. For an 8 kHz real synthesis grid, a flat one-sided density `e_n` corresponds to a Gaussian sample standard deviation `e_n√(8000/2)`. At 25 Hz the filtered PSD is about 2.44 times the ideal flat PSD implied by 20 µV of white noise at 500 samples/s.

For a real stationary disturbance, the two-sided ADC PSD includes the sum of filtered input PSD images at `f + k f_s`. The variance of the complex lock-in output is `4 ∫ S_ADC(f)|H_N(f−f₀)|² df` over `[-f_s/2, f_s/2)`. The two-sided PSD is half the one-sided PSD on each signed frequency before folding. The code evaluates the mathematically equivalent integral on the original input band using the window response periodic in `f_s`. The path-calibrated relative error uses the ADC-domain noise divided by the nominal front-end gain at the probe and the 399.703226 µV input probe peak. For replay measured at native 500 Hz, use the recorded ADC-domain spectrum directly after detrending and do not apply the simulated front-end transfer again.

| Source or reference | Evidence | Complex RMS (µV) | Relative RMS |
|---|---|---:|---:|
| Independent 20 µV RMS white samples at the ADC | Idealized analytical bound and PSD scale check | 4.0000 | 1.001% |
| Input amplifier noise through the modeled front end | PSD integration and independent impulse-response covariance | 6.2300 | 1.559% |
| Saved 30 s synthetic amplifier-noise component | 144 disjoint coherent windows, starting at sample 600 | 6.6186 | 1.656% |
| Illustrative 1/f EEG, 15 µV RMS over 1–95 Hz before the front end | PSD integration | 4.5634 | 1.142% |
| Illustrative 49.8 Hz hum, 100 µV peak input | Two random-phase PSD lines | 0.8521 | 0.213% |

The hum's worst-phase error is 1.0823 µV (0.271%). The amplifier integral agrees with the independent covariance calculation to well below the `10⁻⁸` relative power check, including a repeat with half the integration spacing. The 144-window amplifier observation is 1.53 empirical standard errors above the predicted **power**. The old waveform yielded 6.6168 µV on those same windows. The new estimate preserves the original scenario without using a fitted, record-dependent normalization. The Rician check continues to use the ideal white case only.

In the Stage 4 budget, integrate each stationary random source's own PSD using its injection point. For a random-phase sinusoid, integrate its pair of spectral lines. Evaluate clipping, deterministic quantization, motion lag and EEG removal directly on samples or by their separate transfer mechanisms. Sum powers only for independent zero-mean errors and check the combined run directly. The numbers above are priors for the Stage 4 tests, with no combined-error or recorded-spectrum result yet.

## Drawbacks to carry into Stage 4

| Drawback | Evidence at 25 Hz | How to use it |
|---|---|---|
| Component tolerance in the front-end filter | Simulated −5% and +5% cutoff shifts leave path phase errors of −2.029° and +1.830° after nominal calibration. Inferred ear phase errors are −2.121° and +1.916°. Path magnitude errors are −0.000386% and +0.000246%. | Model this as systematic complex error. The tolerance scenarios exceed the 0.1° verification threshold even with negligible path magnitude error. |
| ADC input headroom | The two released ELA development windows have means of +40.347 mV and +106.154 mV. Their positive peaks are +40.565 mV and +106.461 mV. In a unity-gain ±200 mV model, the windows retain 159.036 mV and 93.139 mV after adding the worst-phase nominal probe. | Use measured sample extrema for these conditional margins. The released values do not measure the analog ADC rails. Larger offsets in the converter sweep are hypothetical rail stresses. |
| Finite quantization and clipping | The baseline ADC is mid-rise, 19 ideal bits, ±200 mV, with 0.76294 µV per LSB. The ±199.9 mV stress with an isolated probe clips 40% of samples; ±205 mV saturates the record. | Run the signal sum through the quantizer once, preserve signed overrange flags, measure coherent distortion in the window, and avoid assigning a phase to a fully saturated estimate. |
| Coincident EEG removal | In the synthetic 10 Hz check, subtraction removed a genuine 20 µV peak brain component at the probe frequency for all six phases. It also caused 20 kΩ complex path error (4.385%). A separate 40 Hz component was preserved. | Call this a failure of preservation at coincidence. The numerical check verifies the predicted failure mode. |

Reproduce with `python -m src.recording_checks`, `python -m src.noise_check`, and `python -m src.drawback_preflight`. See `results/noise_model_check.csv`, `results/front_end_tolerance.csv`, `results/adc_preflight.csv`, `results/adc_headroom.csv`, and `docs/eesm19.md` for assumptions, metadata and provenance.
