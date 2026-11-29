# Review of the downloaded Overleaf report

29 November 2026. The review used the original one-page assignment, the revised Overleaf download, the verified local proof, and the saved numerical results. The verified PDF is saved under the requested filename. [Kalash_Bheda_Submission.pdf](../report/Kalash_Bheda_Submission.pdf)

| Page | Requirement | Evidence in the downloaded PDF |
|---|---|---|
| 1 | Signal model and assumptions | The input-voltage equation includes the probe, EEG, motion, hum, offset and amplifier noise. The equivalent circuit and fixed return are explicit. The 20 kΩ example explains why a two-terminal measurement cannot locate a contact change. The page identifies recording segments, PSD settings and the coherent replay grid. |
| 2 | Derive I and Q and recover magnitude and phase | Both mixing identities, the sign of Q, the factor of two and the phase convention are shown. The noiseless circuit prediction, I/Q estimate and sine fit agree in every printed cell. |
| 3 | Suitability, bandwidth, integration and SNR | The coherent window spans 100 samples at 500 Hz (200 ms). Its equivalent bandwidth is 2.5 Hz and its delay is 99 ms. The 17.0 dB gain uses the white-noise assumption. The boxcar passes 93.5% of the translated component from a tone 1 Hz away. |
| 4 | Quantified drawbacks | The report treats differential clock drift, mains leakage, front-end tolerance, current and ADC limits, and loss of EEG at the carrier. At 25 Hz the two cutoff errors give −2.029° and +1.830° of phase error. The current and clipping examples are conditional model results. |
| 5 | Going Beyond | The shared-chain voltage ratio estimates path impedance. The table pairs pre-ADC errors with one undithered ADC run at 75 Hz. The phase sweep and reference-noise analysis quantify sensitivity. The 48 original switched replays measure retained EEG band change and error across four step timings. The 24 supplemental late-refill cases reached 8.49% RMS in the first 200 ms of fresh outputs. The proposed bench test covers 75 and 80 Hz. |

**Numerical review.** Rounded values were checked directly against the clean 25 Hz table, noise and Rician results, filter bandwidth, held-out summary and adverse participant rows, front-end tolerance, RTL counts, and Stage 9 calibration tables. The separate waveform, recorded-background replay and development prediction are distinguished. The ideal-ADC waveform result of 0.180% is conditional on the tested model. The 1.353% prediction uses a different experiment. [Full precision tables](../results/) · [Claim ledger](claims.md)

**Layout and editing.** The export has five A4 pages including four numbered plots, a circuit schematic, three equation references and nine citations. Compared the extracted text by page and visually checked the five rendered pages against the final local proof. The PDF engines extract some math glyphs and ligatures differently. The rendered equations, signs, headings, tables and figures agree. The five sections answer the four assignment questions and Going Beyond.

**Authorship.** The brief explicitly permits AI assistance and expects the applicant to justify each step in a viva. The project used AI assistance. Proofreading establishes the quality of the wording, not unaided authorship.

**Artifact identity.** The owner’s final Overleaf download reports pdfTeX 1.40.29 and names Kalash Bheda as author. Its title page is dated 30 November 2026. Its live-folder copy matches byte for byte, with SHA-256 `85d44ad8a0324b21eac99955fc0dc53fefe6aae8dddaacdba0076568feb45885`. The earlier export is recorded in the Stage 10 checkpoint history.
