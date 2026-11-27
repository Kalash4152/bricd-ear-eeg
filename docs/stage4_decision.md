# Stage 4 frequency and improvement decision

Decision recorded on 27 November 2026 IST, using the two fixed development Wake recordings and the synthetic tests. The three held-out waveforms remain reserved for evaluation.

## Select 90 Hz for the calibrated comparison

The screen, recorded before result selection in `STATUS.md`, requires whole probe cycles in the 100-sample window, exclusion of 50 Hz and 60 Hz, and no more than 0.5 dB absolute power change in either alpha `[8,12)` or beta `[13,30)` on either development participant. This is a project threshold for broadband preservation. The ranking minimizes the equal-participant mean predicted relative error power among eligible candidates. The probe denominator includes the modeled frequency-dependent path and nominal front-end gain. The PSD is estimated from the delivered, linearly detrended recordings. [Recorded methods and fold checks](eesm19_frequency.md)

| Frequency | Predicted RMS | Replay RMS | Worst protected-band change | Cleanup waveform RMS |
|---|---:|---:|---:|---:|
| 25 Hz baseline | 2.428% | 2.399% | 0.487 dB | 6.100 µV |
| 80 Hz | 1.226% | 1.171% | 0.093 dB | 1.530 µV |
| 85 Hz | 1.228% | 1.166% | 0.093 dB | 1.409 µV |
| **90 Hz** | **1.203%** | **1.096%** | **0.092 dB** | **1.230 µV** |

Keep 25 Hz for continuity and use **90 Hz as the development-selected frequency with independently known or calibrated gain and phase**. The margin over 80 Hz is 0.023 percentage points. The two participants' best eligible frequencies differ (90 and 85 Hz), so this is a choice for the planned comparison rather than a population optimum. The 90 Hz reference repeats every 50 ADC samples and contains two reference periods in a 100-sample window. [Frequency plot](../figures/eesm19_frequency_scan.svg) · [Independent pooled ranking](../results/stage4_decision.csv)

The ±5% cutoff scenarios leave −10.552°/+9.599° of path phase error and 19.03%/17.95% complex error at 90 Hz with nominal calibration. At 25 Hz those complex errors are 3.54%/3.19%. This systematic error exceeds the random-noise differences between frequencies. A sensitivity analysis also shows that adding a genuinely independent new 1,975 nV/√Hz white amplifier to the released data would change the eligible minimum to 40 Hz (2.484%), versus 3.326% at 90 Hz. The main ranking uses the delivered PSD with its existing front end and amplifier. The extra-amplifier scenario is hypothetical. Without measurements of the new front end and its input-referred noise, the hardware frequency choice remains conditional.

The Stage 4–5 review checked robustness without the held-out waveforms. A Hann taper and separate 10 s detrending still put 90 Hz first in the revised background prediction. Removing the third paired development block instead put 85 Hz first. Keeping the recorded PSD fixed and updating the gain denominator for an independently calibrated 95 Hz cutoff put 75 Hz first. Carry 90 Hz forward as the fixed benchmark under the nominal modeled response.

## Prioritize faster tracking for the calibrated comparison

At 25 Hz, the all-source stationary simulation gives 7.624 µV (1.907%) calibrated complex RMS, with an observed maximum of 21.792 µV over the tested windows. The largest two isolated stationary random terms are amplifier noise (6.194 µV RMS, against the corrected 6.230 µV PSD prediction) and synthetic EEG (4.492 µV). The independent pre-ADC RMS prediction across stationary sources is 7.769 µV. Direct simulation gives 7.623 µV before conversion and the paired ADC increment is 0.0446 µV RMS. [Synthetic methods](error_budget.md) · [Stationary table](../results/stationary_error_budget.csv)

The 400→600 kΩ resistance-step stress reaches half response after 108 ms at both 25 and 90 Hz. Event RMS over ±1 s is 23.30 µV (5.83% of the local probe) at 25 Hz and 4.39 µV (2.19%) at 90 Hz. The latter exceeds the delivered-background 1.203% PSD prediction and 1.096% replay RMS. It is below the hypothetical 3.326% scenario with extra amplifier noise. At 90 Hz the transient error peaks near 11.53% of the local probe. The same resistance step produces 22.86 µV of true complex change at 90 Hz versus 123.24 µV at 25 Hz. Dividing each step size by input-equivalent development PSD error gives sensitivity ratios of about 9.5 and 12.7 for this model. [Motion data](../results/motion_error_budget.csv)

Start Stage 6 by comparing trackers on identical inputs and matched noise bandwidth, retaining delay, complex error, EEG distortion and probe residue as separate outcomes. On the two development records, the 90 Hz cleanup passes the protected-band screen. The synthetic same-bin experiment still destroys genuine EEG at coincidence, and near-probe losses remain visible as a limitation. Under the assumed 0.1 mV peak hum, leakage is below 1 µV RMS at the 25 Hz benchmark. At hypothetical 1 or 10 mV peaks, 25 Hz leakage rises to 8.52 or 85.19 µV RMS. The recordings establish neither the absolute original analog mains voltage nor the prevalence of those stresses, so the larger scenarios motivate a conditional hum comparison. [EEG preservation table](../results/eeg_preservation_check.csv) · [Hum and calibration sensitivities](../results/stage4_decision.csv)
