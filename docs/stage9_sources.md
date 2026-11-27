# Stage 9 source verification

Checked 27 November 2026 IST. The original assignment defines the deliverable. The implementation blueprint and the two pasted review frameworks informed the checks.

## BRICD BioCAS 2026

L. Atapattu, S. Madugalle, I. Nethmal, E. Jayathilaka, A. Herath, K. Wickremasinghe, S. L. Kappel, N. Udayanga, and C. U. S. Edussooriya, “A Dry-Contact Ear-EEG System With Continuous Electrode-Skin Impedance Mismatch Monitoring for Motion Artifact Cancellation Using DRL Stimulus,” author manuscript accepted for IEEE BioCAS 2026, arXiv:2609.02777v1. The conference program lists paper 8082 in session B4L-A on 9 October 2026. An IEEE proceedings DOI was not verified. [Author version and status](https://arxiv.org/abs/2609.02777v1) · [Conference program](https://epapers2.org/biocas2026/ESR/session_view.php?session_id=4)

Section II-A says the authors chose a 1 kHz driven-right-leg sinusoid to avoid their 0.5–40 Hz EEG band of interest. A 900–1200 Hz bandpass separates the carrier response before analog I/Q demodulation. Section II-B describes the in-phase output as a relative electrode–skin impedance-mismatch reference for motion cancellation. This is evidence for frequency separation in their montage. The two-terminal path calculation in the assignment answers a different measurement question. [Manuscript, Sections II-A and II-B](https://arxiv.org/html/2609.02777v1)

The illustrative study circuit 50 kΩ + (400 kΩ ∥ 10 nF) gives ear-contact magnitudes of 381.96 kΩ at 25 Hz, 187.61 kΩ at 90 Hz, and 53.07 kΩ at 1 kHz. Including the fixed 20 kΩ return gives 399.70, 200.54, and 72.40 kΩ, respectively. These are analytical circuit predictions. The 1 kHz example evaluates the circuit equation outside the 500 samples/s study sweep. [Circuit and assumptions](measurement.md) · [Baseline settings](../configs/baseline.json)

## BRICD ICM 2026

I. Nethmal, L. Atapattu, E. Jayathilaka, S. Madugalle, A. Herath, K. Wickremasinghe, S. L. Kappel, N. Udayanga, and C. U. S. Edussooriya, “An Open-Source CMOS ASIC for I/Q Based Electrode-Skin Impedance Mismatch Extraction,” accepted for IEEE International Conference on Microelectronics (ICM), 2026, as listed by BRICD. The conference site confirms 7–10 December 2026 in Kuching. Its linked EDAS technical program returned HTTP 403. The available design repository documents circuit blocks, including the fully differential I/Q multipliers. The ASIC manuscript, proceedings DOI and measured chip performance could not be verified. The 1 kHz choice is supported by the BioCAS manuscript. [BRICD publication and acceptance listing](https://www.thebricd.org/#publications) · [ICM program and venue](https://www.ieee-icm.org/program.html) · [Author's ASIC repository](https://github.com/LohanAtapattu/Unic_Cass_IHP)

## Ear-contact impedance measurements

S. L. Kappel and P. Kidmose, “Study of Impedance Spectra for Dry and Wet EarEEG Electrodes,” IEEE EMBC, pp. 3161–3164, 2015, doi: `10.1109/EMBC.2015.7319063`. Their abstract describes a ten-subject study and a 0.1 Hz–2 kHz measurement sweep. The ear-canal figures below are group means with standard deviations.

| Contact | Low-frequency mean (SD) | High-frequency mean (SD) |
|---|---:|---:|
| Dry | 1.2 (1.4) MΩ | 230 (220) kΩ |
| Wet | 34 (37) kΩ | 5.1 (4.4) kΩ |

These low- and high-frequency summaries show frequency dependence and large dispersion. The accessible abstract leaves the summary frequencies and observed extrema unspecified. IEEE Xplore required browser verification, so the full spectra and their low- and high-frequency definitions remain unverified. The paper gives order-of-magnitude context for the study's assumed R/C parameters. [Author abstract indexed by PubMed](https://pubmed.ncbi.nlm.nih.gov/26736963/) · [Aarhus University publication record](https://pure.au.dk/portal/en/publications/study-of-impedance-spectra-for-dry-and-wet-eareeg-electrodes/)

## Pre-freeze report checks

Reviewed 27 November 2026 IST. TI ADS1299-x Table 4 specifies 0.20 µV RMS at gain 24 and 500 samples/s. Its 131 Hz figure is the −3 dB bandwidth. The modeled sinc³ noise bandwidth, 137.500 Hz, gives a one-sided flat equivalent of 17.056 nV/√Hz. Xu et al. measured 0.8 µV RMS from 0.5 to 100 Hz with chopping, equivalent to 80.201 nV/√Hz under an assumed flat spectrum. These checks anchor sensitivity scenarios for independent electronics. The 1,975 nV/√Hz case remains a simulation stress. [TI datasheet, Table 4 and Eq. 7](https://www.ti.com/lit/ds/symlink/ads1299.pdf) · [Xu et al., measured-noise discussion and Fig. 16](https://research.tudelft.nl/files/47383137/1304850_TBCAS2170985.pdf) · [Sensitivity calculation](stage9_noise_sensitivity.md)

The Epson SG-210STF 48 MHz Y part specifies ±50 ppm across the stated operating range. The report's 50 ppm relative offset corresponds to 1.25 mHz at 25 Hz and 0.09° in 0.2 s. In the separate +0.1 Hz probe-drift simulation, 24.266 µV is the magnitude of one complex phasor error. The fixed-hum comparison uses RMS over phase. A common probe/reference/ADC clock controls differential drift; the digital position of external mains still depends on the actual sample rate. [Epson specification, §3](https://download.epsondevice.com/td/pdf/td_spxo_spso_mhz/SG-210STF_X1G0041710369_en.pdf) · [Clock results](../results/stage5_clock.csv)

Independently extracted the pooled 75–95 Hz nominal predictions, the tested nominal-cutoff-error and switched-ratio ranks, the 75 Hz switched ADC errors, the held-out boxcar and Butterworth rows, and the conditional current and converter results from the saved tables. The 75/90/15 Hz choices correspond to the switched development model, the nominal calibration screen, and nominal correction under cutoff uncertainty. At 500 samples/s, 180 masked EEG samples and 279 samples without a fresh path estimate per 1,000-sample switch cycle reproduce the quoted 18% and 27.9%. Those percentages describe sample availability in the modeled timing schedule. Held-out replay and RTL cover 25 and 90 Hz. [Ranking](../results/stage9_calibration_rank.csv) · [Switch simulation](../results/stage9_calibration_switch.csv) · [Held-out summary](../results/stage8_replay_summary.csv) · [Conditional ADC headroom](../results/stage5_current_ceilings.csv) · [Converter stress](../results/stage5_converter.csv)
