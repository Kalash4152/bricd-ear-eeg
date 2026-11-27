# Stage 10.1 clean-checkout reproduction

## Checkpoint, 27 November 2026 at 21:24 IST

Started the local reproduction check from commit `95dca16a22a8c62a73f8ebc6a6ff0634f73ae805`. Use a detached clone under the ignored `results/local/stage10/repro/` path and copy the five existing EESM19 segments by their intake manifest. The work logs and scratch outputs are under `results/local/stage10/`. The [dataset intake record](eesm19.md) documents the source release and extraction. The numeric checks use CPython 3.10.20 and Icarus Verilog/vvp 12.0 devel. The tool versions and result counts will be recorded after verification.

### Checkout and commands

```powershell
git -c core.autocrlf=false clone --no-hardlinks --no-checkout . results/local/stage10/repro
git -C results/local/stage10/repro -c core.autocrlf=false checkout --detach 95dca16
git -C results/local/stage10/repro status --porcelain
```

For each of the five rows in `results/eesm19_segments.csv`, the local `data/eesm19/<segment_id>.csv` was SHA-256 checked against the manifest, copied into the same relative ignored destination in the clone, and checked again. The clone was clean before and after staging. This reuses the existing release data. [Dataset intake command and evidence](eesm19.md)

Ran the following from inside the clone, with output saved to the corresponding logs in its parent directory.

```powershell
uv run --python 3.10 python -u -X utf8 -m src.verify_results --check-archive
uv run --python 3.10 python -u -X utf8 -m unittest discover -s tests -v
uv run --python 3.10 python -u -X utf8 -m src.verify_stage 4
uv run --python 3.10 python -u -X utf8 -m src.verify_stage 5
uv run --python 3.10 python -u -X utf8 -m src.verify_stage 6
uv run --python 3.10 python -u -X utf8 -m src.verify_stage 7
uv run --python 3.10 python -u -X utf8 -m src.verify_stage 8
uv run --python 3.10 python -u -X utf8 -m src.stage9_calibration --output-dir ../calibration
uv run --python 3.10 python -u -X utf8 -m src.stage9_noise_sensitivity --output-dir ../noise
```

The frozen source figures are regenerated from the clone with ReportLab and Poppler and compared to the checked-out PDFs and PNGs. The clean-checkout local report smoke build uses the cached Tectonic bundle and the `report/` directory as its working directory.

```powershell
uv --system-certs run --python 3.10 --with reportlab==4.4.9 python -X utf8 -m src.stage9_figures --png --output-dir ../figures
Set-Location report
New-Item -ItemType Directory -Force -Path ../../report-build | Out-Null
tectonic --only-cached --keep-logs --outdir ../../report-build main.tex
pdfinfo ../../report-build/main.pdf
```

For the optional second figure check, set `$reportPython` to a CPython 3.12.14 executable with ReportLab 4.4.9 and run `& $reportPython -X utf8 -m src.stage9_figures --png --output-dir ../figures-bundle` from the clone root.

### Completed checks, 27 November 2026 at 21:34 IST

The numeric jobs used Windows CPython 3.10.20 under uv 0.11.23. Git was 2.56.0.windows.1. Icarus Verilog and vvp reported version 12.0 devel, build `s20150603-1539-g2693dd32b`. All 27 unit tests passed. The stages compared the tables within their defined numerical tolerances and preserve labels and integer counts. The SVG comparisons check structure. The report figure check verifies full artifact hashes.

| Check | Reproduced evidence | Local log |
|---|---|---|
| Baseline archive and regeneration | Source fingerprints and archive hashes matched. Ten regenerated files contained 15,120 rows, including the two clean 25 Hz impedance results. | [Archive](../results/local/stage10/archive.log) |
| Stage 4 | Eight CSVs with 16,812 rows and the frequency-scan SVG structure. | [Stage 4](../results/local/stage10/stage4.log) |
| Stage 5 | Six CSVs with 151 rows and clock and flicker SVG structures. | [Stage 5](../results/local/stage10/stage5.log) |
| Stage 6 | Eight CSVs with 5,288 rows, including 4,944 paired-tracker record rows, and the trade-off SVG structure. The frozen rule retains boxcar at both 25 and 90 Hz. | [Stage 6](../results/local/stage10/stage6.log) |
| Stage 7 | Seven CSVs with 406 rows. | [Stage 7](../results/local/stage10/stage7.log) |
| Stage 8 | Five CSVs with 142 rows, including 90 participant-level and 30 pooled replay rows. The ten Icarus cases checked 46,676 valid complex I/Q pairs with zero mismatches. | [Stage 8](../results/local/stage10/stage8.log) |
| Calibration and noise sensitivity | Four calibration files with 105 rows and a noise table with 90 rows. All five were byte-identical to the checkout. | [Numeric and byte comparison](../results/local/stage10/table-compare.log) |
| Report plots | CPython 3.12.14 from the WindowsApps bundle and CPython 3.10.20 via uv each reproduced all four PDF and four PNG hashes with ReportLab 4.4.9 and Poppler 26.11.0. | [Artifact hash comparison](../results/local/stage10/figure-hashes.csv) |
| Local report smoke build | Tectonic 0.17.0+20260731 and Poppler 26.11.0 delivered five A4 pages. An independent per-page comparison matched the live pre–Stage 9 PDF page sizes and decoded drawing streams. The cached engine reported an environment Fontconfig message. The TeX log contained zero typesetting warnings. | [Build](../results/local/stage10/report-build.log) · [Page comparison](../results/local/stage10/report-pdf-compare.log) |

All commands finished successfully and the clone still reported no tracked changes. The checkout uses already-staged EESM19 data, and the Tectonic run tests the pre–Stage 9 source in commit `95dca16`. The later report source and official Overleaf build have their own verification. The FPGA mapping is supported by the earlier Vivado 2024.1 reproduction documented in [the pre–Stage 9 checklist](pre_stage9_checklist.md).

### Final Stage 9 source proof, 27 November 2026 at 21:35 IST

`git diff --exit-code 95dca16 c7328bd -- configs src rtl tests figures report/figures 'results/*.csv'` confirmed that the tested engineering inputs and tables match the final report source commit. A separate `git archive` of `report/main.tex` and its four figure PDFs from `c7328bd` was unpacked into `results/local/stage10/final-report-source/`. From its `report/` directory, `tectonic --only-cached --keep-logs --outdir <root>/results/local/stage10/final-report-build main.tex` and `pdfinfo` again produced five A4 pages. The final tag carries the same TeX and the same four figure PDFs, plus the embedded-font notice alongside them.

Pypdf matched all five page content streams, extracted page text and figure streams against the saved review copy. `pdftoppm -r 145 -png` produced byte-identical PNGs for all five pages. This local comparison checks the rendered report independently of PDF metadata and compression. [Final source build comparison](../results/local/stage10/final-report-compare.log) · [Saved proof](../report/BRICD_Stage_9_Review.pdf)
