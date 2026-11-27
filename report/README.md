# BRICD review report

## Overleaf review draft, 28 November 2026

The separate [review draft PDF](BRICD_Overleaf_Draft.pdf) brings the three frequency selection criteria into one table and reports the held-out tracker results at the precision of the checked summary. The source is [BRICD_Overleaf_Draft.tex](BRICD_Overleaf_Draft.tex). [BRICD_Overleaf_Draft.zip](BRICD_Overleaf_Draft.zip) packages that source as `main.tex` with four vector figures and the embedded-font notice. Import the ZIP as a private project and select XeLaTeX. [Overleaf import guide](https://www.overleaf.com/learn/latex/Kb/Uploading_a_project)

The draft ZIP was extracted and compiled locally with `tectonic --only-cached --keep-logs --outdir .. main.tex`. The five A4 pages contain four figures and nine resolved citations. The exact values, layout checks and page renders are saved under [.preview/overleaf-draft](.preview/overleaf-draft/). Browser access stopped before a private Overleaf project could be opened. The frozen release candidate below provides the engineering evidence for the draft.

| Draft artifact | SHA-256 |
|---|---|
| `BRICD_Overleaf_Draft.pdf` | `dfbf6efb56fc776a4ca0bbf8279abb66c52c5f38e2e6714d95e463bf720daa51` |
| `BRICD_Overleaf_Draft.zip` | `3d7244199d4ce181286997b36f18a006ae5bbbc5d44d1e7bb7c68038739243b6` |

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

The dashboard could not be reached from either browser connection on 27 November 2026. The checked proof was built locally from the ZIP. The Overleaf compile and export checks are pending.

Import [BRICD_Overleaf_Source.zip](BRICD_Overleaf_Source.zip) using Overleaf's **New Project → Upload Project**. The ZIP contains `main.tex` at the root, four vector PDFs and the font notice under `figures/`. Set `main.tex` as the main file and choose XeLaTeX to match the local proof's compiler family. Recompile and inspect the five pages. The original brief requires the exported filename `Kalash_Bheda_Submission.pdf`. [Import guide](https://www.overleaf.com/learn/latex/Kb/Uploading_a_project) · [Export guide](https://docs.overleaf.com/managing-projects-and-files/downloading-a-project)

| Local artifact | SHA-256 |
|---|---|
| `BRICD_Stage_9_Review.pdf` | `3be0c385d29d6b19cac9871ffdc0d61cc433d291dc5619d1fe7425f42e01a600` |
| `BRICD_Overleaf_Source.zip` | `525ac9965be48aaeeac2f119aa9750940e89a6e06be89eee6274f219e95a50ba` |
