# BRICD review report

## Verified Overleaf export

[Read the five-page report](Kalash_Bheda_Submission.pdf). The downloaded PDF passed its content, results and layout checks. [Page-by-page review](../docs/stage10_export_review.md)

This export predates the calibration-table correction. The current proof and ZIP below contain the revision. Page 5 separates pre-ADC and post-ADC errors and identifies the latter as a single undithered realization. The revised proof passed the five-page check. A fresh Overleaf export is pending.

## Overleaf review draft, 28 November 2026

The [five-page review draft](BRICD_Overleaf_Draft.pdf) incorporates the independent red-team findings. Page 2 shows the sense terminals and shared front end. Page 3 reports the retained boxcar's adverse beta-band result. Page 5 compares each cutoff, distinguishes the development ranking from the waveform simulation, and gives the EEG cost per two-second cycle. [Editable source](BRICD_Overleaf_Draft.tex) · [Review decisions](../docs/stage9_red_team_response.md)

Import [the revised draft ZIP](BRICD_Overleaf_Draft.zip) as a private Overleaf project, use XeLaTeX, and verify the downloaded PDF. Its six inputs include the complete schematic in main.tex and four vector plots. The local proof compiled from the extracted ZIP. All five A4 pages, all nine citations and the printed results passed the audit. [Local layout audit](../results/verification/owner-review-layout.txt)

| Revised draft artifact | SHA-256 |
|---|---|
| `BRICD_Overleaf_Draft.pdf` | `3a4c4bdc8e24cd80139e84e798a95722bfe4e061cccddbf4d72633c70145a301` |
| `BRICD_Overleaf_Draft.zip` | `6e650f66fba0f3d2480c992e1393af5e708753372bf9ee6b52a4a0d3b1014fa5` |

## Frozen Stage 9 review

Open [BRICD_Stage_9_Review.pdf](BRICD_Stage_9_Review.pdf) for the five-page local proof. [main.tex](main.tex) is its source. The [frozen evidence index](../docs/stage9_evidence.md) maps all four figures to their saved results. The [pre–Stage 9 review](BRICD_Pre_Stage_9_Review.pdf) and [Stage 8 review](BRICD_Review_Through_Stage_8.pdf) remain in the live folder.

For a local preview with Tectonic 0.17.0 and Poppler 26.11.0, run from the repository root:

```powershell
New-Item -ItemType Directory -Force report/.preview/stage9-final | Out-Null
Push-Location report
try {
    tectonic --keep-logs --outdir .preview/stage9-final main.tex
    pdfinfo .preview/stage9-final/main.pdf
    pdftoppm -r 145 -png .preview/stage9-final/main.pdf .preview/stage9-final/stage9
} finally { Pop-Location }
```

The checked 27 November local build also compiled directly from the extracted Overleaf ZIP using `--only-cached`. The TeX log had zero typesetting warnings. `pdfinfo`, a bundled Python/PDF audit and visual inspection verified the five A4 pages, four fully embedded figures and captions, the correct author name, and nine resolved citations. [Layout audit](.preview/stage9-final/layout-audit.txt) · [Page montage](.preview/stage9-final/layout.png)

## Private Overleaf build

The dashboard could not be reached from either browser connection on 27 November 2026. The checked proof was built locally from the ZIP. The later owner-supplied export passed the checks documented above.

For the revised submission draft, import [BRICD_Overleaf_Draft.zip](BRICD_Overleaf_Draft.zip) using Overleaf's **New Project → Upload Project**. The ZIP contains `main.tex` at the root, four vector PDFs and the font notice under `figures/`. Set `main.tex` as the main file and choose XeLaTeX to match the local proof's compiler family. Recompile and inspect the five pages. The original brief requires the exported filename `Kalash_Bheda_Submission.pdf`. [Import guide](https://www.overleaf.com/learn/latex/Kb/Uploading_a_project) · [Export guide](https://docs.overleaf.com/managing-projects-and-files/downloading-a-project)

| Local artifact | SHA-256 |
|---|---|
| `BRICD_Stage_9_Review.pdf` | `3be0c385d29d6b19cac9871ffdc0d61cc433d291dc5619d1fe7425f42e01a600` |
| `BRICD_Overleaf_Source.zip` | `525ac9965be48aaeeac2f119aa9750940e89a6e06be89eee6274f219e95a50ba` |
