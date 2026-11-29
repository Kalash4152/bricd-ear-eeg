# BRICD ear-EEG status

## 29 November 2026, 16:05 IST | Final Overleaf submission and reproducibility handoff

Verified the supplied `BRICD_Overleaf_Draft (4).pdf` against the current source and numerical evidence. Matched the owner's 30 November title-page date in the repository source. `pdfinfo` and `pdftoppm -r 112 -png` confirmed five A4 pages and intact layout. Compared all five pages with the local proof, including the 378 ms wait at the reference midpoint, the four original step timings, the gap-aware EEG comparison and the 8.49% late-refill result. Saved [Kalash_Bheda_Submission.pdf](report/Kalash_Bheda_Submission.pdf) byte for byte from Overleaf, SHA-256 `85d44ad8a0324b21eac99955fc0dc53fefe6aae8dddaacdba0076568feb45885`. Rebuilt the matching [source ZIP](report/BRICD_Overleaf_Draft.zip) using `python -c "from scripts.update_github import refresh_report; refresh_report()"`. Its SHA-256 is `248e63808b8ec96a25f0b7c692d6219b07eb00d0e91ce6a973914f138738043d`.

`python -m src.switched_replay --output-dir results/local/final-switched-replay` reproduced the 48 original rows and six phase-sweep summaries byte for byte. The new 24-row late-refill table records two additional timings, +540 and +556 ms. The maximum of 8.489976% occurred for sub-005, 75 Hz probe, 95 Hz cutoff and +556 ms step. [Reproduction methods and outputs](docs/switched_replay.md). The owner authorized publishing these changes with `.\update-github.cmd`. The PDF links to the repository, whose README leads to the matching script, settings and three result tables.

Rebuilt the private learner’s guide with bundled Python and `-X utf8 results/local/viva-guide/build_guide.py`. Microsoft Word exported the render, and `pdftoppm -r 108 -png` produced the verified 22 pages. Compared the five mapped walkthrough pages, three calibration rows and new replay numbers against the final PDF. Guide SHA-256 is `1cfffd8748b321567ca44aefaa5934f1debbc185ef45ca81d98348605a5a5c1c`. The guide and the local render audit remain in ignored paths. The report is ready for the owner's formal submission.

## 29 November 2026, 15:45 IST | Revised Overleaf export verified

The supplied `BRICD_Overleaf_Draft (3).pdf` matches the revised five-page proof. `pdfinfo` reports Kalash Bheda, pdfTeX 1.40.29 and five A4 pages. Rendered the download using `pdftoppm -r 112 -png` under `report/.preview/grade-review/overleaf`. Checked all five pages, figures, three equation references, nine references and the printed values for the phase sweep and 48 switched replays. Verified the twelve original calibration entries against `results/stage9_calibration_switch.csv`.

Copied the Overleaf download byte for byte to `report/Kalash_Bheda_Submission.pdf`. `Get-FileHash` confirmed SHA-256 `3d6298fcdb358cc5f42b223b446c7333dd23c161276dd90998232a8acca9da21`. The source ZIP is the revised package verified in the preceding checkpoint. The updated submission PDF and supporting reproducibility files are available in the live folder. The public repository still reflects the previous export.

## 29 November 2026, 15:42 IST | Stage 10 review response and new switched replay

Reviewed the 87/100 feedback against the brief and repository. The filename remains `Kalash_Bheda_Submission.pdf` under the brief's `{full_name}_Submission.pdf` rule. Reused the Stage 8 oversampled contact waveform and the Stage 9 reference schedule, and ran `python -m src.switched_replay`. Results are in `results/switched_gap_replay.csv` and `results/switched_adc_phase_sweep.csv`. Forty-eight cases cover 75/80 Hz probes, 95/100 Hz actual cutoffs, four step timings and the three held-out 30 s Wake records. The 82% retained EEG showed at most 0.141 dB pooled alpha/beta change and 0.2354 dB in one retained run. A step in the reference slot waited 378 ms for a fresh result and produced 9.96–12.12% path RMS error over the first 600 ms with held values counted. The first 200 ms of fresh outputs after a gap gave 0.232–2.888% RMS across cases. These are simulated probes and gaps on recorded backgrounds. Physical switch effects and EEG missed during gaps need validation.

The 2,000-phase sweep per cutoff matched all original ADC cells at phase zero. At nominal cutoff it peaked at 0.203% complex error and 0.0843° phase error in the switched ideal-ADC model. Added the slot mismatch equation and an analytical 0.12% RMS term from reference analog noise. [Methods, episode IDs, comparison to the reviewer and results](docs/switched_replay.md).

Revised all five source pages with reproducibility details, near-probe leakage, the Figure 4 amplitude correction, a probe-level SQNR, gap replay and the return ambiguity. Ran `python -m unittest discover -s tests` (27 passed) and `python -m src.verify_stage 8` (both replay tables and all ten RTL configurations passed). `python -c "from scripts.update_github import refresh_report; refresh_report()"` built the [revised ZIP](report/BRICD_Overleaf_Draft.zip). Expanded it under `report/.preview/grade-review/final` and ran `tectonic --only-cached --keep-logs main.tex`, `pdfinfo main.pdf` and `pdftoppm -r 112 -png main.pdf page`. The clean proof has five A4 pages, four plots and nine references. ZIP SHA-256 is `eda246bd38ea383cb805c5574239412a7387f2497920fcd30dbdd8e049b7d662`. Next step is to compile and verify a fresh Overleaf export before replacing the 28 November verified PDF and publishing this revision.

## 28 November 2026, 22:35 IST | Stage 10.4 final GitHub package and learner’s guide

Prepared the verified Overleaf PDF, corrected source ZIP, matching TeX and local proof, both READMEs, the page-by-page review and this checkpoint for publication using `.\update-github.cmd`. Before publishing, verified the PDF and ZIP hashes recorded below and checked that the ZIP's main.tex matches the live source. The submission artifact is the verified Overleaf download. Formal delivery remains with the owner.

Rebuilt the private learner’s guide using bundled Python with `-X utf8 results/local/viva-guide/build_guide.py`. The plain-language walkthrough follows the five submission pages and includes the twelve Table 3 values and bounds, the ADC rounding explanation, the tracker decision, and the paired 75/80 Hz bench proposal. Rendered with Microsoft Word `ExportAsFixedFormat` and `pdftoppm -r 108 -png`. Checked all 22 pages, the five embedded illustrations, the report-page mapping, all calibration rows, both signed clean phases, and the frequency and timing figures. The guide and render audit are in the ignored local paths. Guide SHA-256 is `74e3878cd06fb9074d170f2e9932f7d8b03e4f07972dd3b7c5c6be871c2934db`.

## 28 November 2026, 22:31 IST | Stage 10.4 final Overleaf export verified

The owner supplied the updated Overleaf download, `BRICD_Overleaf_Draft (2).pdf`. `pdfinfo` reports Kalash Bheda, pdfTeX 1.40.29 and five A4 pages. Compared extracted text page by page with the final local proof. Visually checked the rendered layout and equation glyphs with `pdftoppm -r 124 -png` in `report/.preview/final-overleaf-export`. Verified the three equation references, four plots, nine citations, the two signed 25 Hz phases and the twelve calibration values and bounds from `results/stage9_calibration_switch.csv`.

Copied the download to [Kalash_Bheda_Submission.pdf](report/Kalash_Bheda_Submission.pdf). `Get-FileHash` confirmed the copy matches the download byte for byte, SHA-256 `05ee9b132b1e3c7cc8466d94a989ef821af345d527762bf303cdd4688f77edb4`. The final source ZIP matches the LaTeX supplied by the owner. [Page-by-page review](docs/stage10_export_review.md). The checked PDF is ready for the owner's formal submission.

## 28 November 2026, 22:28 IST | Stage 10.4 Overleaf source paste verified

The owner supplied the LaTeX pasted into Overleaf. `Get-FileHash` gave the same SHA-256 for the attachment and `report/BRICD_Overleaf_Draft.tex`: `d18ac5b2c38685b6c3e1b75144390990576c3f488ba3c760b813c922f7e16516`. Python confirmed the 235-line texts match and `main.tex` inside the final ZIP is byte-identical. `pdfinfo report/BRICD_Overleaf_Draft.pdf` reports five A4 pages. No updated Overleaf PDF was supplied or found in Downloads under the expected names. Next step is the Overleaf PDF export check and intake as `Kalash_Bheda_Submission.pdf`.

## 28 November 2026, 21:41 IST | Stage 10.4 final source package

Reviewed the seven-page reference manuscript again for presentation features applicable to the five-page brief. Added a roadmap, numbered equations and tables, first-mention citation ordering, and the reason coherent phase permits a smaller FPGA history buffer. The design comparisons use matched conditions and state why each choice follows. Going Beyond closes with a bench comparison of the 75 and 80 Hz candidates, measuring path error against a known load and EEG loss during switching.

Rebuilt with `python -c "from scripts.update_github import refresh_report; refresh_report()"`. Extracted `report/BRICD_Overleaf_Draft.zip` into `report/.preview/final-submission/delivery` using `Expand-Archive`. Ran `tectonic --only-cached --keep-logs main.tex`, `pdfinfo main.pdf`, and `pdftoppm -r 120 -png main.pdf page` from the extracted directory. Verified all five A4 page images, four plots, the circuit schematic, all three equation references, nine ordered citations, and the twelve calibration table cells against `results/stage9_calibration_switch.csv`. The local proof and clean build have matching extracted text. The ZIP contains the exact live source, four matching vector figures and their font notice. `python -m unittest discover -s tests` passed 27/27 and `python -m src.verify_results --check-archive` passed all ten archived result comparisons.

The [final source ZIP](report/BRICD_Overleaf_Draft.zip) has SHA-256 `dbeef5c1e5c03031ba30a06a340e490452525926975d0ae34259f28a327a05f1`. The [matching local proof](report/BRICD_Overleaf_Draft.pdf) has SHA-256 `e5cdcdc70c02d18b5e1a0cbf4c0cdb1e9a59aa5c81b569c4289d4b5120a7c0c1`. Next step is compilation in Overleaf and verification of the updated download as `Kalash_Bheda_Submission.pdf`. The PDF currently at that path is the earlier verified Overleaf export.

## 28 November 2026, 21:31 IST | Stage 10.4 editorial follow-up

Applied the owner's requested presentation approach across the five pages. The opening introduces the measurement problem. The schematic follows both sensed voltages. The held-out comparison gives the strongest competing tracker result and the cost that determined selection. Page 4 compares the two current ceilings directly. Page 5 proposes a paired 75/80 Hz experiment. The private comparison and page-specific rationale are in `docs/local/NICE_and_BRICD_paper_review.md`.

Repeated the rebuild and 96 dpi render commands below after the prose edits. Checked all five final page images, Figure 2 and 3 legends, page-specific text, the calibration entries against `results/stage9_calibration_switch.csv`, and ZIP source equality. The corrected [local proof](report/BRICD_Overleaf_Draft.pdf) has SHA-256 `3a4c4bdc8e24cd80139e84e798a95722bfe4e061cccddbf4d72633c70145a301`. The import ZIP has SHA-256 `6e650f66fba0f3d2480c992e1393af5e708753372bf9ee6b52a4a0d3b1014fa5`. Opening the existing Overleaf project returned “Local browser access is unavailable for this chat.” Next step is to load the revised source in Overleaf, compile, download, and check the export before replacing the earlier submission PDF.

## 28 November 2026, 21:30 IST | Stages 9.4 and 10.4, calibration correction and manuscript review

The owner chose to keep the GitHub repository public. The GitHub API confirmed public visibility. The existing five-page submission PDF matches the owner-supplied Overleaf download byte for byte (SHA-256 `e7b2b3a407b9055c0c540179d19661a764d99ad4a0c7891b0367b7c7ca3b657b`, producer pdfTeX). The reviewer's xdvipdfmx metadata describes the separate local proof. The original export predates this correction.

Page 5 of the [corrected proof](report/BRICD_Overleaf_Draft.pdf) pairs analog and single-undithered 19-bit ADC results at all three cutoffs. The 100 Hz ADC ordering is waveform-dependent. The Monte Carlo file stores complex RMS and a standardized power difference; it does not tabulate scalar error mean and SD. Page 1 now quantifies the 90 Hz cutoff bias beside the nominal screen, and Figure 3 gives the tracker selection rule. Updated the live TeX, import ZIP, report and project READMEs and claim ledger. The private [comparative writing review](docs/local/NICE_and_BRICD_paper_review.md) covers all seven pages of the supplied FPGA draft and recommends edits to each BRICD page. The peer manuscript and its extracts stay private.

Checks from the project root:

- `python -m unittest discover -s tests` passed 27/27. `python -m src.stage9_calibration --output-dir results/local/review-calibration` reproduced the 15 Hz nominal-uncertainty and 75 Hz switched minima. Compared all rows and columns of the four regenerated CSVs with their saved counterparts using exact labels and numerical tolerances of 1e-12 absolute and relative. Maximum absolute difference was 2.22e-16 in the Monte Carlo power diagnostic. The larger Stage 4–8 reproduction and RTL lint in the latest review were the reviewer's runs.
- `python -c "from scripts.update_github import refresh_report; refresh_report()"` rebuilt the proof and ZIP. The first layout exceeded five pages. Moving the tracker rule to its figure caption brought the revision back to five A4 pages. `pdftoppm -r 96 -png report/BRICD_Overleaf_Draft.pdf report/.preview/review-comparison/bric` rendered all pages. Checked the page headings, the twelve entries including analog upper bounds, the Figure 2 and 3 labels, citations and ZIP main.tex. Page 3 legends are small but legible at 96 dpi.
- `Remove-Item -LiteralPath '.\Claude outputs\qa2.tgz'` removed the requested 5,161,291-byte snapshot. `Test-Path` returned False.

Next step is to compile the corrected main.tex in the existing Overleaf project, verify its download and replace the submission PDF. Until then, use the corrected local proof for editorial review. Formal delivery remains with Kalash.

## This task is now complete.

28 November 2026, 15:27 IST. Engineering, verification, the five-page Overleaf report, GitHub publication and the private viva guide are complete. The verified report and page-by-page audit are available in the repository. Formal delivery to BRICD remains with the owner.

## 28 November 2026, 15:26 IST | Stage 10.3 private viva guide aligned with the verified Overleaf export

Updated docs/local/BRICD_Viva_Study_Guide.docx against the published five-page PDF. Guide pages 2–6 map one-to-one to report pages 1–5, with the correct page 2 schematic and RTL paragraph, held-out page 3 beta failures, and page 5 three-cutoff table. Guide pages 7–10 contain rehearsal questions. Preserved the original fundamentals and ten-stage history as background and updated the handoff status. Personal guide and build inputs remain under ignored local paths.

Bundled Python ran results/local/viva-guide/build_guide.py. The packaged renderer could not locate soffice.exe, so Microsoft Word ExportAsFixedFormat produced the 22-page proof. From the final render directory, pdftoppm -r 108 -png BRICD_Viva_Study_Guide.pdf final produced the checked page images. The three calibration rows, both clean phase signs, frequency and timing anchors, five embedded figures and all rendered pages were checked. Evidence and hashes are in results/local/viva-guide/render-final/audit.txt. Guide SHA-256 is 7c4f84257ea7ba1050a2ffde5bd9c64fb2314cf6b9c03ad5958d4b39fa4ec599. Next practice step is to read the two page 1 spoken answers, cover them, and explain the middle row of the report's calibration table aloud.

## 28 November 2026, 15:23 IST | Stage 10.4 GitHub release of the verified export

This revision includes the [verified PDF](report/Kalash_Bheda_Submission.pdf), [page-by-page review](docs/stage10_export_review.md), and updated project and report READMEs. Get-FileHash confirmed the PDF matches the verified download recorded below. Publication command from the live folder is .\update-github.cmd. The owner's next step is to review the verified copy before formal submission.

## 28 November 2026, 15:22 IST | Stage 10.4 Overleaf export verified for owner review

Saved the user-supplied download byte for byte as [Kalash_Bheda_Submission.pdf](report/Kalash_Bheda_Submission.pdf), SHA-256 `e7b2b3a407b9055c0c540179d19661a764d99ad4a0c7891b0367b7c7ca3b657b`. Checked the original assignment, four questions, Going Beyond, units, phase signs, report language, nine references and all five A4 pages. [Page-by-page audit](docs/stage10_export_review.md). From the root, `pdftoppm -r 135 -png "C:/Users/kalas/Downloads/BRICD_Overleaf_Draft (1).pdf" report/.preview/overleaf-intake/export` rendered the download. Bundled Python running `report/.preview/overleaf-intake/check_export.py` passed the CSV-to-PDF comparisons. The local export and audit are ready for the owner to read. Next step is owner review before submission.

## 28 November 2026, 12:29 IST | Stage 9.5 public repository and Windows update command

The owner authorized public release. Created [Kalash4152/bricd-ear-eeg](https://github.com/Kalash4152/bricd-ear-eeg) through the GitHub API with public visibility. The repository includes the engineering history and tags, source, HDL, configurations, tables, four review PDFs, two Overleaf source packages, verification logs and review decisions. The final Overleaf PDF still requires intake and page verification. The existing private folders and course archive stay local.

From the root, run the Windows command below to test, commit and push project updates. It also rebuilds the draft PDF and ZIP when their inputs change. The archived baseline verifier passed. A scratch run tested report regeneration and an unchanged second run. The local release audit checked 244 historical and staged blobs for restricted paths and common credential patterns and verified the six members of each import ZIP. Evidence is in results/local/github, with report and numerical checks in results/verification. The first Windows update passed all 27 tests and pushed main and both evidence tags. Anonymous GitHub API checks verified their commit IDs. Anonymous downloads of the PDF and ZIP matched the local SHA-256 values in report/README.md. The local audit command is python results/local/github/verify_remote.py. Next task is the separate intake of the current Overleaf export.

~~~
.\update-github.cmd
~~~

## 28 November 2026, 12:22 IST | Stage 10.4 Overleaf download intake

Checked the Windows Downloads folder, Desktop, Documents, OneDrive and local chat attachments. The BRICD PDF in Downloads has the same SHA-256 as the archived pre-review draft. The owner-review PDF has SHA-256 5d2583f503149e44f0ece4d68e192756d2ab4520583fbc6c9a92520c61187ede. Compared normalized text page by page using bundled Python and pypdf. See results/local/stage10/download-candidate-check.txt. Await the current Overleaf export or its exact local path, then compare all five pages, render and save the verified original bytes to report/Kalash_Bheda_Submission.pdf.

## 28 November 2026, 11:46 IST | Stage 9 owner-review freeze and Stage 10 final local proof

- Polished the title block, clarified the signal-model introduction and defined the calibration table metric. [Read the draft](report/BRICD_Overleaf_Draft.pdf). The scientific results are those traced in [the independent review response](docs/stage9_red_team_response.md). Local release tag for this version is `bricd-owner-review-v1`.
- From the root, `python report/.preview/owner-review/package.py` packaged and unpacked the six Overleaf inputs. From its unpacked directory, `tectonic --only-cached --keep-logs --outdir .. main.tex` and `pdftoppm -r 115 -png ../main.pdf ../proof` built and rendered the proof. Bundled Python running `report/.preview/owner-review/check_pdf.py` verified all five A4 pages, citations, table values and input identity. Visually inspected the five pages. `python -X utf8 -m unittest discover -s tests -v` passed all 27 tests. Output is in `results/local/stage10/owner-review-unit.log`. [PDF and import hashes](report/README.md).
- The current local proof is ready to read. Next operation is a private Overleaf compile and verification of the downloaded artifact. Submission and public release remain owner actions.

## 28 November 2026, 11:40 IST | Stage 9 draft revised after independent review, Stage 10 local checks closed

- Read the independent review against the frozen Stage 9 proof and checked the later editable draft separately. [Decisions on all nine findings, commands and logs](docs/stage9_red_team_response.md). The supplied archive and original correspondence notes are saved privately in docs/local/red-team. The earlier viva guide describes the pre-review draft preserved there.
- Saved the [revised five-page PDF](report/BRICD_Overleaf_Draft.pdf) and [Overleaf import ZIP](report/BRICD_Overleaf_Draft.zip). Pages 1–3 clarify the measured path, shared sense circuit and adverse held-out result. Page 5 prints all three 75 Hz cutoff cases, the 1.353% versus 1.374% development comparison, the block variation, and the 360/558 ms gaps. The frozen tag identifies the prior proof.
- Ran `python results/local/red-team/live_evidence.py`, `python -u -X utf8 -m src.verify_stage 8`, and the separate Icarus 75 Hz negative test. All 140 manifest entries, 166 archive members and six frozen import members checked out. Positive RTL verification matched 46,676 pairs across ten configurations. The negative test failed as intended with exit 1. Logs are under results/local/red-team.
- Compiled the extracted revised ZIP with `tectonic --only-cached --keep-logs --outdir .. main.tex` and rendered with `pdftoppm -r 115 -png ../main.pdf ../proof`. Verified five A4 pages, four plots, one schematic and nine references. The final PDF and ZIP hashes are in [report/README.md](report/README.md). Next step is private Overleaf compilation of the revised ZIP and inspection of the actual downloaded PDF. Submission remains an owner action.

## Plain-language viva guide saved — 28 November 2026, 02:14 IST

- Saved the private [BRICD viva study guide](docs/local/BRICD_Viva_Study_Guide.docx). It explains the system from first principles, covers the decisions and reviews in Stages 1–10, walks through the exact five-page `report/BRICD_Overleaf_Draft.pdf`, and includes a one-minute explanation, viva questions and hand calculations. In the guide, the staged history starts on page 5, the draft walkthrough on page 14, and practice on page 20.
- `python -X utf8 results/local/viva-guide/build_guide.py` with the bundled CPython produced the Word file. The bundled rendering script could not find LibreOffice on this Windows host. Microsoft Word 16 `ExportAsFixedFormat` and `pdftoppm -r 110 -png` produced and checked all 22 A4 pages. Layout audit and editable build inputs are under `results/local/viva-guide/`. The verified Word SHA-256 is `92ca67ab02915674d3250d08de92222f02d46e261c1744ab2026b094c324ecb4`.
- The technical results and submission draft remain the references for study. Overleaf export and independent red-team findings remain pending. The next practice step is to read guide pages 1–4 and explain the signal chain aloud before opening the page-by-page walkthrough.

## Overleaf review draft prepared — 28 November 2026, 02:01 IST

- Saved the separate [review draft PDF](report/BRICD_Overleaf_Draft.pdf), [Overleaf import ZIP](report/BRICD_Overleaf_Draft.zip), and editable `report/BRICD_Overleaf_Draft.tex`. The draft uses the frozen `bricd-stage9-review` evidence. It distinguishes nominal 90 Hz (1.203%), cutoff-aware nominal correction at 15 Hz (3.760%), and the switched-reference development result at 75 Hz (1.353%). The separate 75 Hz ideal-ADC waveform result reduces worst complex error from 14.696% to 0.180%. The draft retains the comparison against the held-out Butterworth results.
- Verified the printed values against `results/clean_25hz.csv`, `results/eesm19_frequency_scan.csv`, `results/stage4_decision.csv`, `results/stage9_calibration_rank.csv`, `results/stage9_calibration_switch.csv` and `results/stage8_replay_summary.csv`. The ZIP contains six checked inputs. In `report/.preview/overleaf-draft/unpacked`, `tectonic --only-cached --keep-logs --outdir .. main.tex`, `pdfinfo ../main.pdf` and `pdftoppm -r 135 -png ../main.pdf ../draft` produced the checked local proof. Five A4 pages, four figures, and all nine citations passed the layout audit. The exact artifact hashes and build notes are in [report/README.md](report/README.md).
- The in-app browser was unavailable. The desktop browser stopped because it could not verify the browser URL. The next runnable step is private import of `report/BRICD_Overleaf_Draft.zip` into Overleaf and compile with XeLaTeX. The independent red-team findings and final submission remain pending.

## Independent red-team handoff prepared — 28 November 2026, 00:30 IST

- The review target is local tag `bricd-stage9-review` at `e7117aa15cf1ea84adb674b05f2514f4d48c5251`. The reusable [red-team prompt](docs/red_team_prompt.md) is saved in the live folder. The next step is an independent audit in a scratch copy, preserving the staged release evidence.
- `Get-FileHash -Algorithm SHA256` matched the recorded hashes for the Stage 9 review PDF, Overleaf source ZIP, local tagged archive, and `results/stage9_evidence_manifest.json`. `pdfinfo report/BRICD_Stage_9_Review.pdf` confirmed five A4 pages. The original brief and blueprint are present, together with staged `data/eesm19/` and the baseline, Stage 4–8, calibration, figures, and final-report logs under `results/local/stage10/`.
- Give the independent reviewer access to the live folder for those ignored inputs and logs. The local source archive contains the tagged source and generated tables. The final Overleaf export and official submission channel and cutoff remain pending.

## Stage 9 and local Stage 10 checks complete — 27 November 2026, 21:36 IST

- **9.1–9.4.** The final five-page Stage 9 report and frozen evidence are in [report/BRICD_Stage_9_Review.pdf](report/BRICD_Stage_9_Review.pdf) and [docs/stage9_evidence.md](docs/stage9_evidence.md). The manifest verified 140 paths. The analytical predictions, waveform simulation, recorded-background replay and Icarus evidence keep their separate validation scopes. The report proof has four figures, all nine citations, and PDF SHA-256 `3be0c385d29d6b19cac9871ffdc0d61cc433d291dc5619d1fe7425f42e01a600`.
- **9.5 local preparation.** Local release candidate `bricd-stage9-review` records the report source, code, HDL and evidence. The [release instructions](docs/stage9_release.md) link the source archive and local audit. The Bitstream Vera notice accompanies the figure PDFs. Owner licensing decision, public release and insertion and signed-out checking of a public URL are pending.
- **10.1.** CPython 3.10.20 re-ran the baseline archive, all stages 4–8 and 27 tests from a clean checkout of `95dca16` with five hash-verified staged EEG windows. The 4,944 tracker trials reproduced, all 46,676 valid I/Q pairs matched in Icarus, and the 195 new evidence rows and eight figure files matched the checkout. The archived final TeX and four figures also recompiled with all five rendered page hashes equal to the saved proof. [Commands and outputs](docs/stage10_reproduction.md).
- **10.2–10.3.** All four assignment questions and Going Beyond were audited against the original brief and saved evidence. The [audit and viva notes](docs/stage10_review.md) include seven short practice questions with verified equations or result values.
- **10.4 local check.** Both browser routes timed out while attempting to open the Overleaf dashboard. The [Overleaf ZIP](report/BRICD_Overleaf_Source.zip) contains `main.tex`, four vector figures and the font notice. The final PDF must come from the private Overleaf compile and use `Kalash_Bheda_Submission.pdf`. [Build and export instructions](report/README.md).
- **10.5 owner step.** The official invitation with the channel and exact cutoff remains unavailable in the project files. The brief establishes 30 November 2026. The next step is importing the ZIP privately and checking the exported PDF. Save the final PDF, verified source tag and eventual receipt in the live folder.

## Stage 9 evidence frozen, final local proof checked — 27 November 2026, 21:31 IST

- Stage 9.1 verified 140 paths against checkpoint `95dca16` and the current working files. The manifest and source map include source settings, seeds, development/held-out split, uncertainty, all four plots and the counterexamples. See [evidence index](docs/stage9_evidence.md) and [manifest](results/stage9_evidence_manifest.json).
- Stage 9.2–9.4 compiled the final draft from the unpacked [Overleaf source ZIP](report/BRICD_Overleaf_Source.zip) with `tectonic --only-cached --keep-logs --outdir .. main.tex`. The source folder is `report/.preview/stage9-final/overleaf-source`. `pdfinfo`, Poppler renders and the separate PDF audit passed all five A4 pages, four figures and nine citations. Inspected each page. [Local proof](report/BRICD_Stage_9_Review.pdf) · [Build and audit](report/README.md).
- Stage 10.2–10.3 claim-to-source audit and viva notes are in [docs/stage10_review.md](docs/stage10_review.md). Stage 10.1 is completing a full clean-checkout reproduction, with Stages 2–5 and 7–8, 27 tests, all 195 new rows and all eight plot outputs already passed. See [scratch reproduction](docs/stage10_reproduction.md).
- Both browser connections timed out while opening the private Overleaf dashboard. The ZIP is ready for import and the submitted-format filename remains `Kalash_Bheda_Submission.pdf`. The release candidate plan and owner steps are in [docs/stage9_release.md](docs/stage9_release.md). Next, finish Stage 10.1 and create and verify the local source tag and snapshot.

## Stage 9 and Stage 10 verification started — 27 November 2026, 21:24 IST

- Started Stage 9.1 from local checkpoint `95dca16`. The evidence freeze is recording report figure configurations, source-table filters, seed, participant split, uncertainty and the supported scope of 75/90 Hz. The 25/90 Hz replay and RTL stay frozen. Stage 9.2–9.4 are updating the final five-page source.
- Stage 10.1 is reproducing `95dca16` in a separate checkout with the required local EESM19 files. Commands and outputs will be recorded in `docs/stage10_reproduction.md`. Stage 10.2–10.3 are tracing the report and drafting the viva checks. Next, build and visually inspect the final report, then check private Overleaf access.
- The original brief requires `Kalash_Bheda_Submission.pdf` from Overleaf. No public remote is configured. Public release and final submission remain with the owner under the standing instruction. The supplied sources establish the 30 November calendar date. The official submission invitation, channel and time remain absent.

## Pre–Stage 9 checks complete — 27 November 2026, 21:19 IST

- The [completed checklist](docs/pre_stage9_checklist.md), [claim ledger](docs/claims.md), [source audit](docs/stage9_sources.md) and [report index](report/README.md) are saved in the live BRICD folder. The verified preview is [report/BRICD_Pre_Stage_9_Review.pdf](report/BRICD_Pre_Stage_9_Review.pdf), SHA-256 `3d51355f82b24f458d7cc0fd94e56a52c80f5094687522887c4b6320165aeb39`.
- CPython 3.10.20 regenerated 195 rows across five calibration and noise-sensitivity tables with `uv run --python 3.10 python -X utf8 -m src.stage9_calibration --output-dir results/local/pre-stage9-reproduction/calibration` and `uv run --python 3.10 python -X utf8 -m src.stage9_noise_sensitivity --output-dir results/local/pre-stage9-reproduction/noise`. Both numeric and byte comparisons against the saved tables passed. All 27 tests passed with `uv run --python 3.10 python -m unittest discover -s tests -v`. Independent calculations verified the 1.353% switched-ratio minimum at 75 Hz. The Icarus version compatibility check accepts the provenance-only change while rejecting changed engineering results. [Table checks and inputs](docs/stage9_calibration.md).
- The same two runs on CPython 3.13.17 reproduced all 195 rows within tolerance. Four outputs were byte-identical to the 3.10.20 copies, and the Monte Carlo validation standard-error score differed by at most `2.22e-16`. The scratch copies and comparison log are in `results/local/pre-stage9-reproduction/`.
- `python -m src.stage9_figures --png --output-dir results/local/pre-stage9-figures` under CPython 3.12.14, ReportLab 4.4.9 and Poppler 26.11.0 reproduced all eight figure PDF and PNG hashes. The numerical figure audit and hash ledger are linked from [report/figures/README.md](report/figures/README.md).
- In `report/`, `tectonic --only-cached --keep-logs --outdir .preview main.tex`, `pdfinfo .preview/main.pdf`, and `pdftoppm -r 145 -png .preview/main.pdf .preview/pre-stage9` produced and verified five A4 pages. The separate text and PDF-object check found four figures with their captions and nine resolved citations. Inspected all page renders. The report distinguishes one complex clock-error phasor from RMS, scopes the boxcar nulls to the coherent model, and binds RTL simulation and held-out replay to 25/90 Hz.
- The next task is blueprint 9.1, the evidence freeze, after the owner asks to proceed. Hardware calibration and 75 Hz held-out evidence remain outside this report's claims. The private Overleaf build, official invitation details, public release and final submission remain later steps.

## Pre–Stage 9 review handoff — 27 November 2026, 21:09 IST

- The latest request is to analyze the second independent report and produce the pre–Stage 9 task list. [Pre–Stage 9 checklist](docs/pre_stage9_checklist.md) is the handoff. [Combined review](docs/stage9_quality_review.md) keeps the independent and local evidence separate. The formal Stage 9.1 evidence freeze is pending.
- Stages 1–8 rechecks passed locally on CPython 3.10.20. The revised verifier reports Icarus version as provenance and preserves output checks. `python -m src.verify_stage 8` passed with 46,676 valid pairs, and the full test suite passed 27 cases. The independent reviewer reports the same Icarus output count and clean Verilator 5.020 lint. The fresh local Vivado 2024.1 run completed at 21:06 IST. `Get-FileHash` confirmed that `results/local/vivado-stage9-review.csv` and `results/stage8_rtl_fpga_mapping.csv` share SHA-256 `064d536d5d9ee51e66d16261f972e3cb58331dab71319c39a28774a1dffecb6a`.
- `python -m src.stage9_calibration` regenerated the four calibration outputs after adding 75 Hz to the waveform and Monte Carlo, validating the coherent input grid and updating the corner reference noise. The minima remain 15 Hz with nominal correction and cutoff uncertainty, and 75 Hz with the switched model. The editable report records the 75–95 Hz nominal plateau and the held-out Butterworth gains. The previous five-page review remains the original Stage 8 copy.
- In `report/`, `tectonic --only-cached --keep-logs --outdir .preview main.tex` succeeded for the latest working draft. `pdfinfo .preview/main.pdf` reported six A4 pages. The inspected text shows Figure 1's caption stranded on page 2. Overleaf has yet to be used for this draft. The next runnable step is the targeted scratch regeneration and the layout fix in the task list. No freeze or release was performed while compiling the handoff.
- Removed the exact `Claude outputs/qa_snapshot.tgz` file at the user's request with `Remove-Item -LiteralPath` and confirmed its absence with `Test-Path`.

## Report remediation and Stage 1–8 review in progress — 27 November 2026, 21:02 IST

- Review source is the user's conditional approval and the two supplied review workflows. C1 adds report figures from saved evidence. C2 simulates same-chain ratiometric calibration and tests the error remaining after switching, reference noise, and mismatch. C3 replaces the Going Beyond list with one proposal and its measured-in-simulation trade-offs. Preserve the Stage 4 and Stage 6 decisions as historical experiments.
- Recheck all existing stages before freezing the revision. Reproduction commands are `python -m src.verify_results --check-archive`, `python -m src.verify_stage 4` through `8`, and `python -m unittest discover -s tests -v`. FPGA mapping has a separate Vivado run and scope. Record measured verification independently from report prose and leave publication and final submission with the owner.
- CPython 3.10.20 has now passed the Stage 2–3 archive check, all 24 existing tests, and fresh numeric comparisons for Stages 4–8. `python -m src.eesm19_qc` rechecked both scorer files for all five windows. The original PDF matched the copy in `course.zip`. Stage 8 included the actual Icarus run and 46,676 valid I/Q pairs.
- Vivado 2024.1 is running with `vivado.bat -mode batch -source <root>/rtl/synthesize.tcl -tclargs <root>/results/local/vivado-stage9-review.csv` in `results/local/vivado-stage9-scratch/`. Monitor `results/local/vivado-stage9-review.log` for the four current synthesis results.
- The four figures are generated in `report/figures/`. The 21:02 report source includes them, new citations, and a switched-ratio proposal. The first cached Tectonic call lacked `graphicx.sty`. A retry without `--only-cached` is fetching the standard graphics packages. Verify the five page renders and package the sources next.
- `python -m src.stage9_calibration` preliminarily found 15 Hz for nominal gain with cutoff uncertainty and 75 Hz for the switched ratio. The independent checks agreed. Tighten scenario-input validation and propagate slot mismatch into reference noise, rerun all four calibration tables, and then verify the layout and start the Overleaf upload.

## Current checkpoint — 27 November 2026, 20:45 IST

- Consolidated the Stage 1–8 handoff in the live BRICD folder. [README.md](README.md) indexes the updates, editable report and review PDF, source, results, figures, original inputs and reproducibility commands. The underlying Stage 1–8 evidence remains at `1032f5e`.
- Copied the inspected build to [report/BRICD_Review_Through_Stage_8.pdf](report/BRICD_Review_Through_Stage_8.pdf). `pdfinfo` confirmed five A4 pages. The copy and `report/.preview/main.pdf` share SHA-256 `411532bba61cd8f404309b03418aecb055d69bc6ffcca6034deae05fe9670d1f`. Earlier page renders are still in `report/.preview/`.
- Saved the successful Vivado synthesis log to `results/local/vivado-stage8.log`. Ran `python -m rtl.verify --output-dir <scratch> --vectors-dir results/local/rtl_vectors` to save ten stimulus and ten expected-output files. All three regenerated RTL summary tables matched the saved tables byte for byte. The local PDF, logs, vectors and recorded EEG are Git-ignored.
- Next task remains Stage 9.1, freezing the evidence for the final review report and mapping each plotted result to its artifact.

## Stages 6–8 checkpoint — 27 November 2026, 20:25 IST

- Stages 6–8 are complete for the software and RTL study. The Stages 4–5 review gate passed first, with corrected scan validation and documented frequency sensitivity. The next task is Stage 9.1, freezing the evidence for the final review report and mapping each plotted result to the submitted artifact. The submission route, cutoff time and time zone still depend on the official invitation.
- Retain the 100-sample boxcar and the calibrated 90 Hz comparison frequency, with 25 Hz as the common benchmark. No faster tracker met the prespecified noise and event-RMSE screen. The 90 Hz choice depends on nominal front-end gain and phase and the sampled recordings. Preserve the raw EEG alongside corrected output for review of coincident-frequency loss.
- `report/.preview/main.pdf` is a five-page local preview. All five pages and the tracking figure were visually checked. Public release and final submission remain with the owner.

### Stage 6 — tracking

| Tasks | Exact command | Evidence |
|---|---|---|
| 6.1–6.3 | `python -m src.stage6_tracking` | 18 fixed-filter checks at N=100/200/400 and 25/90 Hz. Independent integration matched 2.5/1.25/0.625 Hz one-sided ENBW. Two fixed Wake development recordings supplied the Kalman tuning. N=100 froze Q/R=0.00025 at 25 Hz and 0.0001 at 90 Hz. In 2,500 independent ideal-white windows per size, the largest coordinate variance deviation was under 4.84%. Observed doubling gain was 2.941–2.991 dB. Colored power stayed within 1.58 record-level standard errors of the PSD prediction. |
| 6.4–6.5 | Same tracking command | 100 paired records per noisy scenario, with 4,944 per-case rows and 192 summary rows. A return-only increase produced about +20 kΩ false real ear change at both frequencies. At 90 Hz, one-pole saved 29.42 ms and cost 28.36% stationary RMSE. Kalman lowered stationary RMSE while adding 97.42 ms to half response. Boxcar remained the primary choice. See `docs/stage6.md`, `results/stage6_decision.csv`, and `figures/stage6_tradeoff.svg`. |
| Reproduction | `python -m src.verify_stage 6` | CPython 3.10.20 reproduced eight saved tables and the SVG structure from Python 3.13.17 runs. Independently reconstructed a paired colored record using direct boxcar sums, a long one-pole convolution and a separate quantizer. |

### Stage 7 — cleanup and hum

| Tasks | Exact command | Evidence |
|---|---|---|
| 7.1–7.3 | `python -m src.stage7_cleanup` | Complex tone and folded-image checks, −3 dB widths, motion residue, and five cleanup comparisons. For a 25 Hz probe, 59.38% of a separate 26 Hz tone remained and genuine 25 Hz EEG was removed. Offline centering cut 25 Hz step residue energy from 479.46 to 115.31 µV²s with 100 ms lookahead and pre-event residue. The tested flag overtriggered on steady probes. |
| 7.4 | `python -m src.stage7_hum` | 96 fit scores and 30 design-rank checks. Causal estimation reduced the 90 Hz probe RMSE from 29.69 to 20.71 µV for the 60 Hz family in the 10 mV slow-drift stress. The exact collision lost two ranks. Independent NumPy SVD matched all 30 rank cases. |
| 7.5 | `python -m src.stage8_replay` | Identical frozen held-out replay at 90 Hz. The half-response time was 104 ms boxcar and 58 ms one-pole, with complex event RMSE 5.58 and 9.15 kΩ. Butterworth had lower trace-wide RMSE and more delay. The tested methods improve different metrics. See `docs/stage8_replay.md`. |
| Reproduction | `python -m src.verify_stage 7` | CPython 3.10.20 reproduced seven saved tables. Direct delay-kernel computation verified both notch edges and coincident-tone cancellation. |

### Stage 8 — recorded replay and digital block

| Tasks | Exact command | Evidence |
|---|---|---|
| 8.1 | `python -m src.stage8_replay --write-freeze` at 20:18 IST, then `python -m src.stage8_replay` | Selection SHA and tuning settings were recorded before evaluation analysis. Evaluated all three fixed held-out Wake ELA windows at native 500 Hz, including an alternate circuit, in 90 participant-level comparisons with 30 pooled rows. Static boxcar 25/90 Hz path RMS 2.569%/1.802% and EEG RMS error 5.673/1.962 µV. Independent calculations reproduced both 90 Hz boxcar and one-pole scores on `sub-003`. |
| 8.2–8.5 | `python -m rtl.verify` | Ten Icarus configurations across both frequencies, coherent and noncoherent windows, 46,676 valid I/Q pairs and no mismatches. At N=100 the raw history uses 2,000 bits versus 7,200 product-history bits. The pipeline adds one clock after input capture. The Q1.15 reference checks quantify the nonzero constant-offset leakage from asymmetric table rails. |
| 8.5 targeted synthesis | Vivado 2024.1 `-mode batch -nojournal -nolog -source rtl/synthesize.tcl -tclargs <output>` from scratch with absolute file paths | All four N=100 Artix-7 `xc7a35tcpg236-1` variants synthesized. Raw/product mapped to 2/6 DSP48E1 cells. The final CSV confirms two multiplier-mode cells in each raw configuration and four multiplier-mode plus two non-multiplier-mode cells in each product configuration. No placement, timing closure or power measurement. See `rtl/README.md` for the full command and `results/stage8_rtl_fpga_mapping.csv`. |
| Reproduction and report | `python -m src.verify_stage 8`, `python -m unittest discover -s tests -v`, `tectonic --only-cached --outdir report/.preview report/main.tex`, `pdfinfo report/.preview/main.pdf`, `pdftoppm -r 95 -png report/.preview/main.pdf report/.preview/stages678` | CPython 3.10.20 reproduced two replay and three Icarus tables. Twenty-four unit tests passed. Inspected the five rendered pages. |

## Stages 4–5 review gate passed — 27 November 2026, 20:07 IST

The user requested a fresh review of Stages 4 and 5 before any Stage 6–8 implementation. From `7296bff`, `python -m src.verify_stage 4` and `python -m src.verify_stage 5` reproduced the eight Stage 4 and six Stage 5 tables. Independently checked direct PSD integration and time-domain covariance, all six motion rows, all 44 clock mappings, and the 14 flicker comparisons. The 108 ms result is for the contact-resistance step alone. Independent direct convolution and ADC conversion agreed with the combined RMS and near-rail clipping. `python -m unittest discover -s tests -v` and `python -m src.verify_results --check-archive` also passed.

Fixed a review defect where an incomplete frequency table could silently change the winner. A complete grid still selects 90 Hz, while a grid omitting 90 Hz now raises an error. Added development-block and calibrated-gain sensitivity to the decision and clarified the EEG montage-selector and true-RMS standards conditions. The 90 Hz benchmark remains conditional on the nominal front end, and the modeled current scenarios do not establish hardware compliance. The software evidence gate passed for Stages 6–8. Stage 6 tracker choices must be frozen before opening evaluation waveforms. [Stage 4 decision](docs/stage4_decision.md) · [Stage 5 conditions](docs/stage5.md)

## Stages 6–8 work log — 27 November 2026, 20:08–20:18 IST

- Stage 6 implements fixed and Kalman tracking, independent white/colored noise checks and motion cases. Stage 7 implements synthetic subtraction, cleanup and drifting-hum comparisons. Stage 8 implements integer and RTL equivalence at both probe frequencies and blind evaluation using the three staged participants. Waveform evaluation stays closed until the Stage 6 choice and replay settings are written to disk.
- Stage 8.1 harness and settings are in `src/stage8_replay.py` and `configs/stage8_replay.json`. `python -m unittest discover -s tests -p test_stage8_replay.py -v` passed two synthetic controls for steady 25/90 Hz complex calibration and separation of probe residue from genuine-EEG loss. The CLI has a mandatory verified selection freeze and has not opened evaluation waveforms. The independent review also recalculated 90 Hz nominal ADC probe amplitude as 167.689 µV peak and ideal 19-bit sine SQNR as 54.622 dB (62.166 dB at 25 Hz). The 60 dB ideal SQNR example therefore needs 20 bits at 90 Hz.
- Stage 6 development-only tuning via `python -m src.stage6_tracking --tune-only` froze the N=100 Kalman ratios at 0.00025 for 25 Hz and 0.0001 for 90 Hz. `results/stage6_kalman_frozen.csv` records all window lengths. The paired synthetic selection is still running separately.
- At 20:18 IST the full `python -m src.stage6_tracking` completed 4,944 per-case scores and 192 summary rows. The predeclared 90 Hz rule retained boxcar at N=100. One-pole was the fastest challenger (76.00 vs 105.42 ms) with 28.36% more stationary RMS and 1.450 µV more event RMSE under the paired colored case. `python -m src.stage8_replay --write-freeze` wrote `results/tracking_freeze.json` (Git blob `1804303692a95771215e73b701c0823039ffd235`) before analyzing the evaluation waveforms. The evaluation command is `python -m src.stage8_replay`; expected outputs are `results/stage8_replay.csv` and `results/stage8_replay_summary.csv`.
- Initial `python -m src.stage7_cleanup` passed the synthetic tone, mirror/image, notch-width, step/ramp, and method cases. It reproduced 59.3797% retained amplitude at 26 Hz with a 25 Hz probe and zero at coincidence. Initial `python -m rtl.verify` compared 46,676 valid pairs across ten frequency/window/mode configurations with zero mismatches. Final reproducibility checks will rerun both sets.

## Stage 4–5 checkpoint — 27 November 2026, 18:43 IST

- The user authorized Stages 4 and 5 and requested independent checks before each local commit. The audit and prevention notes are in `docs/review_lessons.md` and the chat. The corrected input-referred noise configuration starts from `c06dc56`.
- Stage 4 work uses independent synthetic attribution and recorded development analysis. Before selecting a frequency, the project screen is whole-cycle on the 5 Hz grid, away from both 50 and 60 Hz mains scenarios, with at most 0.5 dB absolute change in each of the 8–12 and 13–30 Hz EEG bands in each development recording after cleanup. This is an engineering screen. Rank qualifying frequencies by the equal-participant mean of squared predicted relative errors, and preserve the measured 25 Hz comparison. The three held-out waveforms are reserved for later evaluation.
- Stages 4 and 5 are complete for the software study. The next task is Stage 6.1, comparing matched-noise bandwidth and delay for the three fixed smoothers at 25 Hz and the calibrated 90 Hz candidate. Keep EEG loss separate and keep held-out participants for the later evaluation.
- The review draft is at `report/.preview/main.pdf`. The confirmed final filename is `Kalash_Bheda_Submission.pdf`. The official cutoff, time zone and upload route still depend on the invitation.

### Stage 4 checkpoint

| Tasks | Command | Result |
|---|---|---|
| 4.1–4.2 | `python -m src.error_budget` | 24 independent synthetic records. Corrected amplifier PSD 6.230 µV versus observed 6.194 µV. Combined 25 Hz error 7.624 µV RMS (1.907%), with 21.792 µV max and no nominal clipping. The movement step reaches half response in 108 ms at both 25 and 90 Hz. `docs/error_budget.md` records settings and three results. |
| 4.3–4.4 | `python -m src.eesm19_frequency` | 86 PSD frequencies, 18 coherent candidates with 108 disjoint block comparisons, all Wake development data. Parseval maximum relative error about 2.12 × 10⁻¹⁶. At 25/90 Hz, predicted 2.428%/1.203% and replay 2.399%/1.096%. Compared an independent detrend, geometric-kernel PSD sum, and direct windowed DFT with the saved 25/90 Hz results for each development participant. They agree to the tested tolerance. |
| 4.5 | `python -m src.stage4_decision` | Choose 90 Hz for the nominal calibrated comparison and prioritize faster tracking under the tested motion. Preserve 25 Hz as reference. At 90 Hz, ±5% cutoff deviation gives up to 10.55° path phase error after nominal calibration. A hypothetical additional independent input amplifier moves the candidate minimum to 40 Hz. See `docs/stage4_decision.md` for the recorded screen, uncertainty and conditional interpretation. |
| Reproduction | `python -m src.verify_stage 4` and `python -m unittest discover -s tests -v` | CPython 3.10.20 regenerated eight tables and the plot from the 3.13.17 evidence, with numeric tolerance and exact identity fields. Stage 2–3 archival checks remain separately runnable. The Stage 4 commit is `1d53a20`. |

### Stage 5 checkpoint

| Tasks | Command | Result |
|---|---|---|
| 5.1–5.3 | `python -m src.stage5_interference` | 44 clock, 36 harmonic and 14 flicker cases. +0.1 Hz probe drift yields 7.2° advance and 24.27 µV complex error. +0.1 Hz ADC drift yields 0.0424 µV leakage from a fixed 50 Hz line. The 1% current harmonic makes 2.977 µV peak across the path and is rejected at the coherent 25 Hz estimate. For flicker at 25 Hz, 8.951 µV predicted and 8.826 µV simulated. |
| 5.4–5.5 | `python -m src.stage5_converter` | 18 calculated ceilings, 9 current sensitivities, 30 converter stress cases. The assumed 500 µV raw probe limit binds at 1.251 nA peak. ±200 mV, 19 ideal bits gives 62.166 dB sine SQNR. At +199.9 mV, 40% clipping leaves 59.239 µV AC RMS error. At +205 mV the estimate has undefined phase. `--skip-recorded` also passed. |
| Independent check | Recomputed Stage 5 clock scaling and line leakage from physical timestamps, and ADC codes and clipped phasors using the direct DFT and Butterworth polynomial. | Results agree with the saved tables. Checked peak/RMS conversion, exact rail counts, saturation and half-LSB reconstruction. At partial clipping, fitted output bins are relabeled to reflect nonlinear cross-frequency distortion. |
| Reproduction and review | `python -m src.verify_stage 5`, `python -m unittest discover -s tests -v`, `tectonic --only-cached --outdir report/.preview report/main.tex`, `pdfinfo report/.preview/main.pdf` | Six Stage 5 tables and two plots reproduced on CPython 3.10.20 from the 3.13.17 runs. Thirteen unit tests and the earlier archive verification passed. Inspected all five pages of the local review draft. Full assumptions and links are in `docs/stage5.md`. |

## Previous checkpoint — 27 November 2026, 18:28 IST

- **Scope and state.** Pre-Stage-4 corrections are complete. The 25 Hz amplifier-noise model predicts 6.230020 µV RMS (1.559%). The seeded saved waveform gives 6.618643 µV RMS (1.656%). The 4.000000 µV value applies to ideal independent white ADC samples. Stage 4.1 is the next run.
- **Continuation.** Read `docs/stage4_preflight.md` before Stage 4.1. Apply the corrected PSD predictions, quantify individual and combined error with the ADC modeled, and keep motion, clipping and calibration bias visible. For Stage 4.3–4.5 use the two linearly detrended, scorer-confirmed Wake development windows. Keep the three held-out recordings for evaluation. The source hardware filter response remains unspecified.
- **Sources in this folder.** `Submission_Task.pdf` is the original brief. `docs/local/Ear_EEG_10_Stage_Plan.docx` and `docs/local/Implementation_Blueprint.txt` are byte-for-byte local copies of the supplied planning references. `docs/assignment_checklist.md` is the private brief checklist.
- **Delivery.** The project owner confirmed `Kalash_Bheda_Submission.pdf`. The official cutoff time, time zone and upload route still depend on the invitation.

## Pre-Stage-4 correction evidence — 27 November 2026 (IST)

| Work | Commands run | Verified result |
|---|---|---|
| Noise-model diagnosis | Applied `src.impedance.lock_in_voltage` to the saved original amplifier-noise component at samples 600 through 14999 using 144 disjoint 100-sample windows. | Reproduced the owner's 6.62 µV observation as 6.616811 µV. The old 4 µV budget value assumed independent ADC samples. |
| Corrected noise prediction | `python -m src.recording_checks`, then `python -m src.noise_check` | Set a one-sided 1,975 nV/√Hz input-referred simulation density. The filtered PSD integral and impulse-response covariance both give 6.230020 µV RMS. The saved waveform gives 6.618643 µV RMS, 1.53 empirical standard errors above the predicted power. The illustrative EEG and hum PSD predictions are 4.563408 and 0.852094 µV RMS. See `results/noise_model_check.csv`. |
| Filter-cutoff tolerance and ADC | `python -m src.drawback_preflight` | A ±5% cutoff deviation yields −2.029°/+1.830° path phase error with nominal calibration (−2.121°/+1.916° inferred ear). The modeled ±200 mV, 19-bit ADC has 0.76294 µV per LSB. The new 30 s record saves pre-ADC sum, code, reconstructed voltage and rail flags. Real development-window extrema leave 159.036/93.139 mV of conditional headroom after the probe. The ±199.9 mV hypothetical stress clips 40% of samples. |
| EESM19 reference and Wake audit | `python -m src.eesm19_qc --fetch` and `python -m src.eesm19_qc` | Both scorers assigned Wake with full coverage to all five windows. Study/vendor documentation and exact native dev frames support spatial average referencing. Development means 40.347/106.154 mV and raw SDs 68.554/183.874 µV. Linear detrending reduces the SDs to 65.453/136.527 µV. `docs/eesm19.md` records source hashes, timing, preprocessing and the held-out boundary. |
| Portable checks | `python -m unittest discover -s tests -v` and `python -m src.verify_results --check-archive` | Nine tests passed. Python 3.10.20, 3.12.14 and 3.13.17 reproduced ten artifacts and 15,120 rows within tolerances with exact labels and discrete fields. The saved artifact hashes are checked separately. The earlier same-interpreter byte match was specific to its local rerun. |
| Review report | `tectonic --only-cached --outdir report/.preview report/main.tex`, `pdfinfo report/.preview/main.pdf`, and `pdftoppm -r 110 -png report/.preview/main.pdf report/.preview/review` | Rendered and inspected five pages. The report labels coincident EEG destruction as a limitation and includes the corrected noise model, ADC and component-tolerance results. |

## Stages 1–3 evidence — 27 November 2026 (IST)

### First executed result: noise-off 25 Hz benchmark

From the workspace root, run `python -m src.clean_probe`. The command ran with Python 3.13.17 and wrote `results/clean_25hz.csv`. The input was `configs/baseline.json`, with a 1 nA peak current, 500 samples/s, 100 samples, a fixed 20 kΩ tissue-plus-return term, and additive sources and front-end filtering disabled.

| Quantity | Analytical magnitude (kΩ) | I/Q magnitude (kΩ) | Fit magnitude (kΩ) | Analytical phase (°) | I/Q phase (°) | Fit phase (°) |
|---|---:|---:|---:|---:|---:|---:|
| Ear contact | 381.957275 | 381.957275 | 381.957275 | −28.148387 | −28.148387 | −28.148387 |
| Full measurement path | 399.703226 | 399.703226 | 399.703226 | −26.795775 | −26.795775 | −26.795775 |

Both methods passed the 0.1% magnitude and 0.1° wrapped-phase thresholds. The maximum observed absolute errors were 1.12 × 10⁻¹⁴% and 5.78 × 10⁻¹⁴°, respectively. Both fitted path phasors have negative imaginary parts. The ear estimate subtracts the fixed return from the complex path estimate, before computing magnitude and phase. This result is a simulation against an analytical prediction.

### Workspace and assignment audit

`Submission_Task.pdf` is the original one-page assignment. Its SHA-256 is `41d94e407c07689b2ee7f9f4445085425e29815cfa8c75cddf7dbdfb5278f97b` and matches the copy in `course.zip`. The rendered brief gives the filename `{full_name}_Submission.pdf`, requires a PDF prepared in Overleaf, limits it to five pages including figures and references, and lists 30 November 2026 as the submission date. The private `docs/assignment_checklist.md` transcribes the four questions and Going Beyond prompt. The attached DOCX and pasted handoff define the engineering stages. `PLAN.md` and `COURSE_MAP.md` were prior research and course notes. At intake the workspace had no Git history, source implementation, simulator outcomes, EEG files, or submission artifact. The handoff's numerical examples were predictions.

### Stage 1 — Submission and evidence setup

| Task | State | Evidence or dependency |
|---|---|---|
| 1.1 Delivery | Partially verified | Original date and format verified. The owner confirmed the entrant name and filename. The original invitation is needed to confirm the cutoff time, time zone and delivery route. |
| 1.2 Report | Complete for review | `report/main.tex` has one page per brief question and Going Beyond. `tectonic --only-cached --outdir report/.preview report/main.tex` compiled the local preview using the downloaded bundle. `pdfinfo` confirmed five pages, and all five Poppler renders were visually checked. The frequency and improvement sections await later-stage evidence. |
| 1.3 Project | Complete | Initialized local Git `main`. Added simulation, hardware, tests, settings, figures and report paths. Pinned Python 3.13.17 and Icarus Verilog 12.0 (devel), build `s20150603-1539-g2693dd32b`. `results/manifest.json` supplies source and saved-output SHA-256 fingerprints. |
| 1.4 Claim ledger | Complete | `docs/claims.md` identifies the method, expected and observed values, units and limits. |
| 1.5 EESM19 | Complete | `python -m src.stage_eesm19` acquired five official 30 s ELA windows at native 500 Hz with 15,000 finite samples each. Two participants are for development and three are held out. `docs/eesm19.md` records the channel, reference, units, unknown filter settings and checksums. The exact IDs and source ranges are in `results/eesm19_segments.csv`. |

### Stage 2 — Model and mathematical checks

- **2.1–2.3** The series-path diagram, fixed-return subtraction, 25 Hz benchmark and I/Q derivation are in `docs/measurement.md`. The fitted sine/cosine/DC regression independently agrees with the clean lock-in result above. The changed-return experiment is scheduled for Stage 6.4.
- **2.4** For independent Gaussian sample noise the coherent estimates have coordinate variance `2σ²/N`. The per-coordinate standard deviation is 2.828427 µV and complex RMS error is 4.000000 µV for 20 µV sample noise and 100 samples. High-SNR phase variance is `2σ²/(NA²)` in radians squared. These are analytical results.
- **2.5** `python -m src.rice_check` saved the analytical predictions before the 200,000-trial-per-level simulation. All six first and second moments passed, with a maximum discrepancy of 2.17 standard errors. At `A/s = 2, 3, 5`, prediction was 13.619%, 5.753%, 2.021% and simulation gave 13.517%, 5.758%, 2.024%. At zero input, predicted mean magnitude was 3.54491 µV and simulated mean was 3.55015 µV. See `results/rice_predictions.csv` and `results/rice_simulation.csv`. This coordinate simulation uses independent Gaussian noise. The filtered amplifier noise in Stage 3 is correlated.

### Stage 3 — Synthetic acquisition and validation

| Task | Command that ran | Observed result |
|---|---|---|
| 3.1 Separate components | `python -m src.recording_checks` | Saved 30 s and 15,000 samples, with impedance truth, current and six separate voltage components before and after the filter. The corrected waveform also includes ADC codes and rail flags. Filtered amplifier noise was 20.40775 µV RMS after one second. |
| 3.2 Front-end model | `python -m src.recording_checks` | Used the 8 kHz-grid, fourth-order 100 Hz Butterworth surrogate followed by 16:1 decimation. Calculated gain at 25 Hz was 0.999992400 and phase was −37.748087°. At 10 Hz the gain was 0.999999995 and phase was −14.985255°. |
| 3.3 Forced alias | `python -m src.alias_stress` | All six cases passed. 475 Hz and 525 Hz aliases went from 100 µV peak each to 0.187847 and 0.124565 µV peak, or 54.52 and 58.09 dB attenuation. The seeded broadband stress went from 30.417409 to 0.020920 µV peak at the probe. |
| 3.4 Complex phase sweep | `python -m src.recording_checks` | All 84 I/Q and independent-fit comparisons passed at 10 and 25 Hz, across bypass, raw filtered and calibrated results. Maximum errors were 2.35 × 10⁻¹²% in magnitude and 1.00 × 10⁻¹²° in wrapped phase. |
| 3.5 Synthetic coexistence | `python -m src.recording_checks` | Seven cases passed. The separated 40 Hz rhythm retained 100% of its probe-off amplitude to shown precision. A coincident 20 µV peak 10 Hz rhythm was removed to numerical precision at each of six phases and produced 20 kΩ complex path error (4.385%). The 10/40 Hz pair is motivated by Xu et al., Extended Data Fig. 6. These are synthetic waveform comparisons. |

At the original Stage 1–3 checkpoint the four simulation commands produced nine byte-identical files in an empty output directory on Python 3.13.17. The owner's Linux Python 3.10 rerun passed with small floating-point differences. The current verifier compares regenerated numbers within tolerances and verifies archivals separately. See `results/manifest.json`.

The Stage 2–3 synthetic checks and the Stage 1 recorded-data intake are ready for review. Source hardware filter settings remain unspecified for the EESM19 windows.

### Next task at the original Stage 3 checkpoint

After review, start Stage 4.1 by measuring each simulated error source in isolation and then together. The frequency scan in 4.3–4.5 uses development participants, with held-out participants reserved for later evaluation. Use the attribution and the recorded-data comparison before selecting the improvement.
