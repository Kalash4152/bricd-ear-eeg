# Sensitivity to assumed electronics noise

This comparison recalculates the stationary complex RMS error for the 100-sample causal boxcar at native 500 samples/s. The original 1,975 nV/√Hz one-sided input-referred density is a high simulation stress. It was chosen to reproduce roughly 20 µV RMS after the modeled front end, without a measurement of the electronics or electrode. Two published EEG electronics benchmarks anchor lower sensitivity cases.

| Source | Published conditions | Flat-equivalent one-sided density used here |
|---|---|---:|
| Texas Instruments ADS1299-x | 0.20 µV RMS input-referred at 500 samples/s and gain 24, typical at 25 °C. The noise tables use a 5 V analog supply and 4.5 V reference. | 17.056 nV/√Hz |
| Xu et al. active dry EEG electrode | Measured input-referred noise of 0.8 µV RMS over 0.5–100 Hz. | 80.201 nV/√Hz |

ADS1299 Table 4 gives integrated device noise and a 131 Hz −3 dB bandwidth. Convert RMS to its white equivalent using the third-order sinc filter's one-sided noise bandwidth, 137.500 Hz, from the normalized impulse energy of three 2,048-sample boxcars at 1.024 MHz. This uses Section 9.3.2.1.1 Equation 7 and the CONFIG1 rate setting. For Xu, divide integrated RMS by the square root of the 99.5 Hz reported span. Both values use a white-equivalent model. The published integrated values leave the 25 and 90 Hz spectral densities unspecified. [TI ADS1299-x datasheet, SBAS499C](https://www.ti.com/lit/ds/symlink/ads1299.pdf) · [Xu et al., active electrode EEG paper](https://doi.org/10.1109/TBCAS.2011.2170985)

The analysis changes only the modeled noise density. The reported electronics are examples with their own circuitry, operating conditions and filters. Their densities are used as independent hypothetical input sources in the BRICD model's 100 Hz Butterworth surrogate. No electrode-loaded hardware noise, input current noise, electrode/tissue thermal noise, contact fluctuations or instrumentation transfer function was measured for BRICD. The ADS1299 includes its own converter and decimator. The representative scenario does not use those parts in the BRICD chain. The optional flicker stress adds the Stage 5 PSD factor `1 + 25/max(f,1)` using hertz.

## Synthetic source attribution

The table gives predicted ADC-domain RMS in µV. Each relative total divides by the local ADC-domain probe peak, 399.700 µV at 25 Hz or 167.689 µV at 90 Hz. This ratio equals input-calibrated error divided by the input-equivalent probe peak. The 15 µV RMS, 1–95 Hz synthetic EEG and random-phase 49.8 Hz hum at 100 µV peak stay fixed. All time-domain source levels represent assumptions. The corrected noise calculation integrates the two signed lock-in images and the sampled front-end response. Totals add independent model powers.

| Profile | Probe | Amplifier | Synthetic EEG | Hum | Total RMS | Total relative RMS | Largest source |
|---|---:|---:|---:|---:|---:|---:|---|
| TI white equivalent | 25 Hz | 0.054 | 4.563 | 0.852 | 4.643 | 1.162% | EEG |
| TI white equivalent | 90 Hz | 0.045 | 1.969 | 0.526 | 2.039 | 1.216% | EEG |
| Xu white equivalent | 25 Hz | 0.253 | 4.563 | 0.852 | 4.649 | 1.163% | EEG |
| Xu white equivalent | 90 Hz | 0.211 | 1.969 | 0.526 | 2.049 | 1.222% | EEG |
| 1,975 nV/√Hz white stress | 25 Hz | 6.230 | 4.563 | 0.852 | 7.769 | 1.944% | Amplifier |
| 1,975 nV/√Hz white stress | 90 Hz | 5.199 | 1.969 | 0.526 | 5.584 | 3.330% | Amplifier |
| Same stress with 25 Hz flicker corner | 25 Hz | 8.951 | 4.563 | 0.852 | 10.083 | 2.523% | Amplifier |
| Same stress with 25 Hz flicker corner | 90 Hz | 5.907 | 1.969 | 0.526 | 6.249 | 3.727% | Amplifier |

The white stress explains 64.3% of synthetic stationary power at 25 Hz and 86.7% at 90 Hz. That dominance changes under the published noise anchors. In the nominal synthetic EEG and hum conditions, white density would need to reach 1,447 nV/√Hz at 25 Hz or 748 nV/√Hz at 90 Hz for amplifier and EEG to contribute equally. At the modeled hum frequency, the hum would need a 536 µV or 374 µV input peak at 25 Hz or 90 Hz to match the synthetic EEG term. The crossover is specific to the 49.8 Hz line and coherent window. This calculation excludes clipping, motion, calibration bias and subtraction loss. Those effects use separate outcomes.

## Development-recording ranking

The delivered EEG PSD contains the original recording's physiological signal and acquisition disturbances. Use it directly as the aggregate measured background. The extra-amplifier and extra-hum columns describe hypothetical independent additions to that background. They cannot separate the sources already present. The rank preserves the Stage 4 whole-cycle, mains and EEG-preservation screen. Only the development tables are read.

| Scenario applied to delivered PSD | Best eligible candidate | Predicted error at best | Predicted error at 25 Hz | Predicted error at 90 Hz |
|---|---:|---:|---:|---:|
| Delivered background only | 90 Hz | 1.2029% | 2.4278% | 1.2029% |
| Add TI white equivalent | 90 Hz | 1.2032% | 2.4278% | 1.2032% |
| Add Xu white equivalent | 90 Hz | 1.2095% | 2.4286% | 1.2095% |
| Add 1,975 nV/√Hz white stress | 40 Hz | 2.4839% | 2.8851% | 3.3256% |
| Add same stress with 25 Hz flicker corner | 40 Hz | 2.9038% | 3.3029% | 3.7224% |

An additional independent 100 µV peak 49.8 Hz line leaves the lower-noise minima at 90 Hz and shifts the two high-noise minima to 35 Hz. The two development participants contribute six 10-second empirical results. Those relative RMS values range from 1.904% to 3.146% at 25 Hz and 0.913% to 1.429% at 90 Hz. The block range is descriptive. It does not establish population uncertainty or the tolerance of a real front end. The prescribed synthetic EEG and modeled hum by themselves rank 95 Hz first under either lower-noise anchor, so the calibrated 90 Hz result relies on the delivered EEG evidence.

Reproduce the 90 scenario rows with `python -m src.stage9_noise_sensitivity` after regenerating the Stage 4 scan and fold tables. The code reconstructs the eligible grid from the individual development rows, independently checks the prior stress-white rank values and emits the source, total and rank columns. [Result table](../results/stage9_noise_sensitivity.csv) · [Original development decision](stage4_decision.md)
