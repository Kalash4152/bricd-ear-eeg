# BRICD review report

Open [BRICD_Pre_Stage_9_Review.pdf](BRICD_Pre_Stage_9_Review.pdf) for the checked local copy. [main.tex](main.tex) is its editable source, and the [figure index](figures/README.md) maps each embedded plot to the saved evidence. The earlier [Stage 8 review PDF](BRICD_Review_Through_Stage_8.pdf) is available in the live folder.

For a local preview with Tectonic 0.17.0 and Poppler 26.11.0, run from the repository root:

```powershell
New-Item -ItemType Directory -Force report/.preview | Out-Null
Push-Location report
try {
    tectonic --keep-logs --outdir .preview main.tex
    pdfinfo .preview/main.pdf
    pdftoppm -r 145 -png .preview/main.pdf .preview/pre-stage9
} finally { Pop-Location }
```

Tectonic needs its resource bundle on the initial build. For the checked 27 November local build, `--only-cached` used the existing resources. The compiler log had zero typesetting warnings. Poppler and a separate PDF check confirmed five A4 pages, four embedded figures on the same pages as their captions, and nine resolved citations. All five renders were inspected. The [layout audit](.preview/pre-stage9-layout-audit.txt), [page montage](.preview/pre-stage9-layout.png) and individual `pre-stage9-1.png` through `pre-stage9-5.png` remain under `.preview/`. The review PDF SHA-256 is `3d51355f82b24f458d7cc0fd94e56a52c80f5094687522887c4b6320165aeb39`.

The original brief calls for an Overleaf build and the final filename `Kalash_Bheda_Submission.pdf`. The local preview supports the [pre–Stage 9 checkpoint](../docs/pre_stage9_checklist.md). The Stage 9.1 evidence freeze and Overleaf export remain pending.
