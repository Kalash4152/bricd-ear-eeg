# Review of the downloaded Overleaf report

28 November 2026. The review used the original one-page assignment, the final Overleaf download, the verified local proof, and the saved numerical results. The verified PDF is saved under the requested filename. [Kalash_Bheda_Submission.pdf](../report/Kalash_Bheda_Submission.pdf)

| Page | Requirement | Evidence in the downloaded PDF |
|---|---|---|
| 1 | Signal model and assumptions | The input-voltage equation includes the probe, EEG, motion, hum, offset and amplifier noise. The equivalent circuit and fixed return are explicit. The 20 kΩ example explains why a two-terminal measurement cannot locate a contact change. |
| 2 | Derive I and Q and recover magnitude and phase | Both mixing identities, the sign of Q, the factor of two and the phase convention are shown. The noiseless circuit prediction, I/Q estimate and sine fit agree in every printed cell. |
| 3 | Suitability, bandwidth, integration and SNR | The coherent window spans 100 samples at 500 Hz (200 ms). Its equivalent bandwidth is 2.5 Hz and its delay is 99 ms. The 17.0 dB gain uses the white-noise assumption. The page checks colored noise separately and reports the adverse held-out beta-band results. |
| 4 | Quantified drawbacks | The report treats differential clock drift, mains leakage, front-end tolerance, current and ADC limits, and loss of EEG at the carrier. At 25 Hz the two cutoff errors give −2.029° and +1.830° of phase error. The current and clipping examples are conditional model results. |
| 5 | Going Beyond | The shared-chain voltage ratio estimates path impedance. The table pairs pre-ADC errors with those from one undithered 19-bit ADC run at 75 Hz. At the design cutoff both pre-ADC errors are negligible. The page states the 360 ms EEG gap and 558 ms without a fresh estimate per two seconds, then specifies the paired 75 and 80 Hz bench test. |

**Numerical review.** Rounded values were checked directly against the clean 25 Hz table, noise and Rician results, filter bandwidth, held-out summary and adverse participant rows, front-end tolerance, RTL counts, and Stage 9 calibration tables. The separate waveform, recorded-background replay and development prediction are distinguished. The ideal-ADC waveform result of 0.180% is conditional on the tested model. The 1.353% prediction uses a different experiment. [Full precision tables](../results/) · [Claim ledger](claims.md)

**Layout and editing.** The export has five A4 pages including four numbered plots, a circuit schematic, three equation references and nine citations. Compared the extracted text by page and visually checked the five rendered pages against the final local proof. The PDF engines extract some math glyphs and ligatures differently. The rendered equations, signs, headings, tables and figures agree. The five sections answer the four assignment questions and Going Beyond.

**Authorship.** The brief explicitly permits AI assistance and expects the applicant to justify each step in a viva. The project used AI assistance. Proofreading establishes the quality of the wording, not unaided authorship.

**Artifact identity.** The final Overleaf download reports pdfTeX 1.40.29 and names Kalash Bheda as author. Its repository copy matches byte for byte, with SHA-256 `05ee9b132b1e3c7cc8466d94a989ef821af345d527762bf303cdd4688f77edb4`. The earlier export is recorded in the Stage 10 checkpoint history.
