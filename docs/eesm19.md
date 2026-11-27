# EESM19 source and participant split

Stage 1.5 acquired five native 30-second segments from Ear-EEG Sleep Monitoring 2019, OpenNeuro `ds005185` version `1.0.2`, DOI `10.18112/openneuro.ds005185.v1.0.2`. The release's BIDS description specifies CC0. The study describes the TMSi Mobita as the shared amplifier for ear electrodes and partial PSG. [OpenNeuro snapshot](https://openneuro.org/datasets/ds005185/versions/1.0.2) · [Data descriptor](https://doi.org/10.1038/s41597-025-04579-8)

## Recorded-data availability

Every segment uses `ses-001`, `task-sleep`, `acq-PSG`, native ear channel `ELA`. The `.set` headers gave a native 500 Hz sample rate and a 25-channel recording for all five files. The fixed interval is `[600, 630)` seconds from each recording's start, with native zero-based sample indices `[300000, 315000)`. All 15,000 values per segment were finite, with no gaps in the extracted index range. This check covers the selected values and indices. Absolute acquisition timestamps and continuity outside the selected windows were not assessed.

| Participant | Split | Native sample range | Nonfinite samples | Scorer 1 / scorer 2 |
|---|---|---|---:|---|
| `sub-001` | Development | `300000–314999` | 0 | Wake / Wake |
| `sub-002` | Development | `300000–314999` | 0 | Wake / Wake |
| `sub-003` | Held out | `300000–314999` | 0 | Wake / Wake |
| `sub-004` | Held out | `300000–314999` | 0 | Wake / Wake |
| `sub-005` | Held out | `300000–314999` | 0 | Wake / Wake |

The fixed participant IDs and window are in `configs/eesm19.json`. The channel was selected by availability, using the first ear channel in the source table that was finite across all specified windows. Each `[600, 630)` interval overlaps two adjacent epochs for each scorer. The scoring TSVs express onsets in recording seconds and the release uses the first scorer's EDF clock as the PSG recording start. Both scorers label all overlapping epochs `1` (Wake), with full coverage in all five windows. `results/eesm19_stage_labels.csv` records the exact annotation onsets, coverage and source hashes. These are wake intervals from overnight sessions. Eye state, activity and alertness within the windows were not scored by this check. [Data descriptor, Data Records](https://doi.org/10.1038/s41597-025-04579-8) · [Release README](https://github.com/OpenNeuroDatasets/ds005185/blob/1.0.2/README) · [Stage code metadata](https://github.com/OpenNeuroDatasets/ds005185/blob/1.0.2/task-sleep_events.json)

`results/eesm19_segments.csv` contains complete segment IDs, checksums, object versions, and the exact byte range retrieved from each `.fdt` file. Raw sample CSVs, scoring TSVs and bounded development `.fdt` ranges are in Git-ignored `data/eesm19/`. Held-out participants were checked for availability and annotation coverage. Waveform statistics in this checkpoint use development participants only. Frequency-domain scores, injected-probe replay and EEG distortion are later-stage results.

## Reference and DC offset

The release's BIDS table labels `ELA` as EEG in µV with spatial average reference. The shared TMSi Mobita acquires each unipolar input against the spatial average of its connected unipolar inputs. The study describes the neck electrode as ground. The release README describes setting rejected channels to NaN as the only EEG preprocessing. Thus the acquisition reference can include ear, scalp and other connected leads on that amplifier. It differs from an ear-to-return measurement and does not remove a channel's temporal DC offset. [BIDS channel table](https://github.com/OpenNeuroDatasets/ds005185/blob/1.0.2/acq-PSG_channels.tsv) · [Study setup, §2.1](https://doi.org/10.3389/fncom.2021.565244) · [TMSi measurement principles](https://www.tmsi.artinis.com/blog/measurement-principles) · [Release README](https://github.com/OpenNeuroDatasets/ds005185/blob/1.0.2/README)

The native development `.fdt` bytes matched the staging manifest's range SHA-256, and the first float32 sample in every frame matched the staged `ELA` value exactly. The across-channel mean had a temporal SD of 0.000395 µV for `sub-001` across 25 finite channels and 0.000584 µV for `sub-002` across 23 finite channels. This is consistent with the recorded spatial average reference. The sample check cannot reconstruct the instantaneous set of connected amplifier inputs. [Native frame QC table](../results/eesm19_reference_qc.csv)

| Development participant | Raw ELA mean (µV) | Raw ELA population SD (µV) | Fitted drift (µV/s) | Detrended population SD (µV) |
|---|---:|---:|---:|---:|
| `sub-001` | 40,346.546 | 68.554 | −2.354 | 65.453 |
| `sub-002` | 106,154.290 | 183.874 | +14.222 | 136.527 |

For future offline replay, apply `linear_detrend()` from `src/eesm19_qc.py` once to each unmodified 30-second background before adding the simulated probe. It subtracts the least-squares line `a + b(n − (N−1)/2)`, using all 15,000 finite native samples. Use that same detrended series as the reference for waveform recovery. Window-wise detrending is noncausal and removes DC and linear drift, with possible effects on the lowest-frequency content; retain the raw recording for offset and headroom analyses. The two development windows had residual mean and fitted slope below `1e-9` µV and `1e-9` µV/s, respectively. The detrended SD includes any residual EEG, movement and interference that reach the channel. [Development QC table](../results/eesm19_development_qc.csv)

## Existing processing

The sleep PSG files supplied no accessible recording-specific filter sidecar. Treat hardware bandwidth, notch status and filter transfer functions as unspecified for these windows. The descriptor's sleep analysis uses a separate post-release cleaning pipeline. The future frequency comparison can measure the staged spectra and should qualify any claims about absolute mains amplitudes or unfiltered physiology. Staging preserved the native sample rate, reference, offsets and gaps. [Data descriptor, Technical Validation](https://doi.org/10.1038/s41597-025-04579-8) · [Release README](https://github.com/OpenNeuroDatasets/ds005185/blob/1.0.2/README)

## Reproduce acquisition

With access to the official OpenNeuro S3 host, run from the workspace root:

```powershell
python -m src.stage_eesm19
python -m src.eesm19_qc --fetch
```

The first command verifies the dataset DOI, reads bounded MATLAB `.set` header ranges, and loads the selected native samples from the companion float32 `.fdt` streams. The recorded-data manifest contains the SHA-256 of each returned range and each staged sample CSV. Each frame transfer is bounded to 1,500,000 bytes. The second command retrieves both official scorers for each subject, their stage-code metadata and the two development frame ranges. Run `python -m src.eesm19_qc` offline once those inputs are present to regenerate the stage and QC tables. The segments cover one channel, session and fixed wake interval per participant. Coverage of other activities, sleep stages, tasks and sessions remains open.
