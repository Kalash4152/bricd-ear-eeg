# Recorded EEG frequency comparison

Stage 4.3–4.4 uses the scorer-confirmed Wake segments `[600, 630)` seconds from EESM19 1.0.2 participants `sub-001` and `sub-002`, channel `ELA`, at the native 500 Hz rate. Each input matches its SHA-256 in the staging manifest. Linear detrending was applied once per 30-second recording before PSD estimation or probe injection. The three held-out waveforms remain reserved for evaluation. [Recorded data and preprocessing](eesm19.md)

## Spectrum and check against disjoint windows

- Estimate the signed ADC-domain density `S_ADC(f_k) = |X[k]|²/(500 M)` for each rectangular 10-second block of `M = 5,000` samples, using an unscaled, zero-padded 8,192-point FFT. The bin spacing is 0.061035 Hz and the block's unpadded frequency spacing is 0.1 Hz. With both frequency sides present, `Σ S_ADC(f_k) Δf` equals block mean square. In the full 30-second mean-detrended records the integral also equals variance, 4,284.095 and 18,639.520 µV². The largest relative Parseval discrepancy was `2.13e−16`. [Signed spectra](../results/eesm19_psd.csv) · [Parseval checks](../results/eesm19_psd_validation.csv)
- Evaluate `4 Σ S_ADC(f_k) |H_N(f_k − f₀)|² Δf` for the actual `N = 100` rectangular lock-in average. Divide its square root by the peak modeled probe at the ADC at the same frequency. The nominal 100 Hz Butterworth response acts on the simulated probe once. The measured PSD already includes the source amplifier and any acquisition processing. The original Mobita filter settings are unspecified and a calibrated transfer from this recording to another front end is unavailable. [Baseline configuration](../configs/baseline.json) · [Source filter limits](eesm19.md)
- Compare the mean PSD prediction from two blocks with empirical estimates from the other 10-second block and repeat for all three blocks. The empirical side uses fifty disjoint 100-sample windows per block. The table gives RMS error around the known injected phasor, separately from centered complex variance and bias. The empirical-to-predicted RMS ratio ranged from 0.682–1.463 across all coherent frequencies and blocks, 0.682–1.415 at 25 Hz and 0.829–1.122 at 90 Hz. Blocks share a whole-record detrend, adjacent EEG windows can be correlated, and folds overlap in their training sets. Those ranges describe this comparison and carry no independent-sample or population confidence interpretation. [Disjoint-block comparisons](../results/eesm19_frequency_folds.csv)

The measured positive-frequency spectra had local maxima near 9.03 and 8.79 Hz in the protected alpha band, near 16.91 and 16.72 Hz in the labeled 16–24 Hz harmonic range, and at 49.99 Hz near nominal mains. The spectral peaks indicate interference risk. Their biological or electrical sources were not independently isolated. [Signed spectra](../results/eesm19_psd.csv)

## Probe error and preservation

The PSD comparison spans 10–95 Hz in 1 Hz steps. Whole-cycle candidates occur every 5 Hz, and nominal 50 Hz also sits on a window zero for any noncoincident coherent probe. Exclude 50 Hz mains and 60 Hz alternate mains from eligibility. The PSD values between coherent candidates describe only background mixing. There is no simple coherent-lock-in replay claim for those frequencies.

For the coherent grid, add the settled simulated probe to the already recorded and detrended background, run the trailing lock-in average, and subtract the reconstructed tone at the same output sample. Scoring starts at input index 99 and uses the aligned original EEG as the reference. The complex average is causal after the full-window detrending, which is offline. The comparison uses the recorded additive background and a nominal synthetic path, with no second ADC or hardware probe. It does not establish the original contact impedance. For every candidate, the difference between correcting the probe-on and probe-off series was below `1e−8` µV peak, as expected for a steady coherent probe. This check does not measure cleanup during contact motion.

The predeclared engineering screen permits an absolute change of at most 0.5 dB in each of alpha `[8,12)` Hz and beta `[13,30)` Hz for each participant. Values are `10 log₁₀(P_output/P_input)` from aligned, equal-length two-sided PSDs and can be positive. The scan includes combined 8–30 and higher 30–95 Hz band changes and waveform RMS distortion. Broadband power can hide narrow losses near a probe or cancellation among spectral changes, so a passing band threshold has limited scope.

| Probe | PSD-predicted relative RMS | Replay relative RMS | Worst absolute alpha/beta change | Cleanup waveform RMS error |
|---|---:|---:|---:|---:|
| 10 Hz | 4.185% | 3.793% | 4.198 dB | 11.11 µV |
| 25 Hz | 2.428% | 2.399% | 0.487 dB | 6.10 µV |
| 80 Hz | 1.226% | 1.171% | 0.093 dB | 1.53 µV |
| 85 Hz | 1.228% | 1.166% | 0.093 dB | 1.41 µV |
| 90 Hz | 1.203% | 1.096% | 0.092 dB | 1.23 µV |
| 95 Hz | 1.266% | 1.161% | 0.092 dB | 1.16 µV |

The summary takes the square root of equal-participant mean error power, with the band screen applied separately to both participants. Of the 18 coherent frequencies, 15 passed the engineering screen after excluding the two mains and 10 Hz. At the nominal front-end calibration, 90 Hz has the lowest PSD-predicted error among eligible candidates, by 0.023 percentage points over 80 Hz. The screen and ranking depend on the two Wake recordings, the circuit and the front-end response. The 25 Hz result remains the common reference for comparison. [Per-participant and pooled scan](../results/eesm19_frequency_scan.csv) · [Frequency plot](../figures/eesm19_frequency_scan.svg)

Reproduce from the workspace root after staging EESM19 and its official scorer metadata.

```powershell
python -m src.eesm19_frequency
python -m unittest discover -s tests -p test_eesm19_frequency.py -v
```
