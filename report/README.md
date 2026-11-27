# BRICD review report

Open [BRICD_Review_Through_Stage_8.pdf](BRICD_Review_Through_Stage_8.pdf) for the latest five-page review copy. [main.tex](main.tex) is its editable source. The PDF covers the four assignment questions and Going Beyond through the Stage 8 checkpoint. The final submission filename confirmed by the owner is `Kalash_Bheda_Submission.pdf`.

To preview locally from the workspace root with Tectonic 0.17.0, create the output folder and compile:

```powershell
New-Item -ItemType Directory -Force report/.preview
tectonic --outdir report/.preview report/main.tex
```

Tectonic compiled the local preview at `report/.preview/main.pdf`. `pdfinfo` confirmed five A4 pages, and all five rendered pages were inspected. Tectonic needs its resource bundle on the initial build. The source uses standard pdfLaTeX packages and can be imported into an Overleaf project as its main file. The rendered assignment brief specifies the final filename pattern `{full_name}_Submission.pdf`.

The review copy matches the checked build byte for byte. The latest page renders are `stages678-1.png` through `stages678-5.png` in [.preview](.preview/), alongside earlier stage renders.
