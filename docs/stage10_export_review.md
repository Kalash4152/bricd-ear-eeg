# Review of the downloaded Overleaf report

28 November 2026. The review used the original one-page assignment, the supplied Overleaf PDF, the owner-review draft, and the saved numerical results. The verified PDF is saved under the requested filename. [Kalash_Bheda_Submission.pdf](../report/Kalash_Bheda_Submission.pdf)

| Page | Requirement | Evidence in the downloaded PDF |
|---|---|---|
| 1 | Signal model and assumptions | The input-voltage equation includes the probe, EEG, motion, hum, offset and amplifier noise. The equivalent circuit and fixed return are explicit. The 20 kΩ example explains why a two-terminal measurement cannot locate a contact change. |
| 2 | Derive I and Q and recover magnitude and phase | Both mixing identities, the sign of Q, the factor of two and the phase convention are shown. The noiseless circuit prediction, I/Q estimate and sine fit agree in every printed cell. |
| 3 | Suitability, bandwidth, integration and SNR | The coherent window spans 100 samples at 500 Hz (200 ms). Its equivalent bandwidth is 2.5 Hz and its delay is 99 ms. The 17.0 dB gain uses the white-noise assumption. The page checks colored noise separately and reports the adverse held-out beta-band results. |
| 4 | Quantified drawbacks | The report treats differential clock drift, mains leakage, front-end tolerance, current and ADC limits, and loss of EEG at the carrier. At 25 Hz the two cutoff errors give −2.029° and +1.830° of phase error. The current and clipping examples are conditional model results. |
| 5 | Going Beyond | The shared-chain voltage ratio estimates path impedance. At a 75 Hz probe, switching helps at 95 and 105 Hz actual cutoffs and worsens the error at 100 Hz. The page states the 360 ms EEG gap and 558 ms without a fresh estimate per two seconds, and proposes prospective validation. |

**Numerical review.** Rounded values were checked directly against the clean 25 Hz table, noise and Rician results, filter bandwidth, held-out summary and adverse participant rows, front-end tolerance, RTL counts, and Stage 9 calibration tables. The separate waveform, recorded-background replay and development prediction are distinguished. The ideal-ADC waveform result of 0.180% is conditional on the tested model. The 1.353% prediction uses a different experiment. [Full precision tables](../results/) · [Claim ledger](claims.md)

**Layout and editing.** The export has five A4 pages including four numbered plots, a circuit schematic and all nine references. Compared the extracted text by page and visually inspected the five rendered pages against the tagged draft. PDF engine differences affect the text extraction of accents, spacing and math glyphs. The rendered equations, signs, headings, tables and figures agree in substance. Found no spelling error, unresolved citation, clipped content or missing answer. The five-section technical-paper structure follows the assignment. One optional clarity edit on page 5 would replace “Boxcar stayed under the prespecified rule” with “We retained the boxcar because no alternative met all four criteria.” The original export is preserved byte for byte.

**Authorship.** The brief explicitly permits AI assistance and expects the applicant to justify each step in a viva. The project used AI assistance. Proofreading establishes the quality of the wording, not unaided authorship.

**Artifact identity.** The supplied download reports pdfTeX 1.40.29 and names Kalash Bheda as author. SHA-256 is `e7b2b3a407b9055c0c540179d19661a764d99ad4a0c7891b0367b7c7ca3b657b`. Reviewed the downloaded artifact supplied by the owner. Changes to a live Overleaf project after that download require a new export check.
