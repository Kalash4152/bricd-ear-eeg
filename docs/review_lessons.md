# Lessons from the Stage 1–3 review

Recorded on 27 November 2026 after the independent Linux Python 3.10 rerun and the pre-Stage-4 corrections.

| Mistake in the earlier work | What the evidence established | What to check in later stages |
|---|---|---|
| I carried the 4.00 µV ideal white-sample bound into a budget for front-end-filtered amplifier noise. | The waveform gave 6.62 µV and the corrected PSD and independent covariance predicted 6.23 µV. The same approximate sample RMS implies different noise at the probe when the bandwidth changes. | State where each noise PSD is defined, use the filter and alias sum appropriate to that point, check normalization independently, and compare the prediction against windowed measurements before quoting the error. |
| I treated exact front-end phase calibration as settled. | A ±5% cutoff shift left −2.03°/+1.83° path phase error after nominal calibration. | Keep magnitude and wrapped phase in every calibration check. Perturb assumptions and carry systematic bias separately from random variance. |
| I used a 0.15 V assumed offset as the headroom example before modeling the ADC or checking the data. | Recorded development means are +40.35 and +106.15 mV. The ideal converter now quantizes and flags rail crossings. | Use raw recorded extrema for conditional headroom. State the ADC assumptions and score clipped, quantized and unclipped behavior separately. |
| I had not verified the EEG reference and sleep-stage metadata or accounted for drift before spectrum work. | Both scorers classified the five selected windows as Wake. Released samples and acquisition sources support spatial average referencing with remaining channel DC. | Verify metadata against source data. Detrend before calculating spectra, preserve raw offset evidence, and keep held-out data separate. |
| I overstated byte-for-byte reproducibility. | The earlier byte match was local to Python 3.13. Python 3.10 differed at floating-point precision while passing the acceptance checks. | Compare numeric results within declared tolerances. Check identity, units, stage labels and exact archival bytes separately. |
| I described a passing numerical check of coincident-frequency subtraction without making the EEG damage prominent. | The test correctly predicted near-total destruction of a true EEG tone at the probe frequency. | Report what the patient-signal metric actually did. Verification of an expected failure mode is evidence of a limitation. |

The corrected preflight is recorded in [STATUS.md](../STATUS.md) and [Stage 4 preflight](stage4_preflight.md). Stage conclusions use predictions, simulations and recorded-data evidence as individually labeled in the claim ledger.
