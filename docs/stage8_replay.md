# Stage 7.5 and Stage 8.1 frozen evaluation protocol

The Stage 4–5 review passed on 27 November 2026 IST. The replay uses the three fixed evaluation participants `sub-003`, `sub-004`, and `sub-005` from EESM19 1.0.2. Both scorers marked the 600–630 s windows as Wake. Inputs use ELA, native 500 samples/s, and the original spatial average reference. The release's hardware filter transfer and notch settings are unspecified. The workflow leaves raw recordings in `data/eesm19/` and verifies the staging checksum before each read. [Intake and reference checks](eesm19.md)

The development-based selection and fixed Kalman ratios were recorded and hashed at 20:18 IST before opening evaluation waveforms. The primary 90 Hz comparison kept a faster challenger only if the Stage 6 stationary complex RMSE was at most 10% above boxcar and the same matched case had lower step-event error. Boxcar stayed the reference because no candidate cleared the screen, with one-pole the fastest challenger. The freeze includes tracker source, comparison settings and development tuning evidence. `python -m src.stage8_replay` validates it before it loads held-out waveforms. All methods process the same samples and scoring starts after an identical 3 s warm-up. Results include boxcar, one-pole, Butterworth, Kalman and a raw-output control. [Frozen settings](../results/tracking_freeze.json)

## Ground truth and scores

- Detach the linear drift and DC from each recorded background using the shared Stage 4 off-line detrend. The aligned, detrended, probe-off waveform is the replay EEG reference. No resampling, rereferencing, additional notch or extra front-end pass touches this background.
- Add a known synthetic probe at 25 Hz and at the nominally calibrated 90 Hz candidate. The probe alone passes through the modeled 8 kHz front end and 500 Hz ADC sampling. There is no second quantizer on the delivered data in these tests. Hardware quantization and rail behavior were stressed in Stage 5 on a separately stated path. The 19-bit ideal sine SQNR corresponds to 62.17 dB at 25 Hz and 54.62 dB at 90 Hz for the modeled amplitude and range.
- Repeat with the stationary baseline circuit, a resistance step at 10 s followed by a ramp back from 16 to 19 s, and an alternate stationary contact (`30 kΩ` series, `250 kΩ` parallel, `15 nF`). Preserve the parallel capacitor voltage through each circuit update. Use instantaneous frozen-parameter impedance as the dynamic score reference. Event error therefore includes the actual RC transient, analog filter and estimator delay.
- The injected front end starts in its zero state. The trackers estimate a constant offset from the first 100 samples. Startup until the common scoring time is excluded, but any probe startup contribution to that offset is retained for later estimates. This can affect IIR and Kalman estimates. A coherent boxcar rejects the constant contribution.
- Keep complex path error, magnitude error and wrapped phase error distinct. For the half-response time, compare the tracker on background-plus-probe against the same tracker on the identical background-only trace. The paired difference isolates the known injected probe response so recorded activity cannot masquerade as a faster threshold crossing in this linear replay. The event-error score still uses the full probe-on estimate.
- Report waveform RMS against the detrended original, probe-only residual RMS and peak, and background-only loss after subtraction. Check that the last two component waveforms reconstruct the total error sample by sample. Calculate the alpha, beta and 30–95 Hz band power changes on the same time interval. The 0.5 dB screen for alpha and beta is a project criterion. It can miss narrow-band loss around the probe.

Every row distinguishes simulated probe from recorded EEG. Summary RMS values pool equal-participant mean squares. This evaluation describes three fixed wake segments and a software probe model. No original contact impedance, amplifier noise density, or in-ear calibration is measured by this replay.

## Recorded-background results

| Stationary boxcar | 25 Hz complex error | 90 Hz complex error | 25 Hz EEG RMSE | 90 Hz EEG RMSE |
|---|---:|---:|---:|---:|
| `sub-003` | 0.734% | 0.582% | 1.778 µV | 0.657 µV |
| `sub-004` | 0.758% | 0.549% | 1.287 µV | 0.556 µV |
| `sub-005` | 4.323% | 3.016% | 9.577 µV | 3.287 µV |
| Equal-participant RMS | 2.569% | 1.802% | 5.673 µV | 1.962 µV |

With the alternate static circuit, boxcar relative RMS increased to 3.954% and 2.662% at 25 and 90 Hz. The additive recorded background was identical in both circuit cases. The alternate circuit reduced the probe phasor amplitude. Per-subject magnitude and wrapped phase are in the replay table. [Participant rows](../results/stage8_replay.csv) · [Pooled metrics](../results/stage8_replay_summary.csv)

### Stage 7.5 trade-off at the 90 Hz evaluation frequency

| Tracker, N=100 | Paired time to half step | Complex step-event RMSE | Whole step/ramp trace EEG RMSE | Probe residue RMS |
|---|---:|---:|---:|---:|
| Boxcar | 104 ms | 5.579 kΩ | 2.071 µV | 0.712 µV |
| One-pole | 58 ms | 9.155 kΩ | 4.693 µV | 1.455 µV |
| Butterworth | 108 ms | 5.611 kΩ | 1.852 µV | 0.762 µV |
| Kalman | 204 ms | 6.632 kΩ | 2.028 µV | 1.076 µV |

The one-pole comparator saved 46 ms on the paired 90 Hz step and increased both error measures. The Butterworth had the lowest trace-wide 90 Hz error in the held-out step/ramp case (1.556% versus 1.885% for boxcar) and less EEG distortion, with 4 ms more half-response delay and slightly higher event error and residual probe. The frozen Kalman tracker took about twice as long to reach half response. Retain boxcar for the tested joint tracking objective. These are observed operating trade-offs, and the results do not justify replacing the frozen choice on a post hoc criterion. All methods including raw control pass the 90 Hz alpha/beta screen in these cases. The raw step/ramp trace still contains 118.66 µV RMS of probe, demonstrating why the band screen alone is insufficient.

Reproduce with the tracked `results/tracking_freeze.json` and `python -m src.stage8_replay` after EESM19 staging. `--write-freeze` is for a new pre-evaluation run after an authorized development-only change. `python -m src.verify_stage 8` reruns the replay and Icarus in scratch.
