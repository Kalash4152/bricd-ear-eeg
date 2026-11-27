# BRICD report source

`main.tex` is a five-page review scaffold. It uses a separate page for each of the four assignment questions and for Going Beyond. Bracketed review notes identify the evidence still needed. The submission filename confirmed by the owner is `Kalash_Bheda_Submission.pdf`.

To preview locally from the workspace root with Tectonic 0.17.0, create the output folder and compile:

```powershell
New-Item -ItemType Directory -Force report/.preview
tectonic --outdir report/.preview report/main.tex
```

Tectonic compiled the local preview at `report/.preview/main.pdf`. `pdfinfo` confirmed five A4 pages, and all five rendered pages were inspected. Tectonic needs its resource bundle on the initial build. The source uses standard pdfLaTeX packages and can be imported into an Overleaf project as its main file. The rendered assignment brief specifies the final filename pattern `{full_name}_Submission.pdf`.
