# Stage 9 release preparation

The successor owner-review snapshot is tagged `bricd-owner-review-v1`. Its report source is `report/BRICD_Overleaf_Draft.tex`. The [current draft](../report/BRICD_Overleaf_Draft.pdf) and [private Overleaf import](../report/BRICD_Overleaf_Draft.zip) correspond to this successor. The original tag and archive described below document the earlier proof.

The release candidate is a local source snapshot under tag `bricd-stage9-review`. The owner can inspect [the five-page report](../report/BRICD_Stage_9_Review.pdf), the [frozen evidence index](stage9_evidence.md), and the tagged source together. The tag covers the report TeX, graphics, code, HDL, settings, tests, generated results, and acquisition and reproduction instructions. The local [source snapshot ZIP](../results/local/stage9-release/BRICD_Source_Stage_9.zip) comes from `git archive --format=zip --output=results/local/stage9-release/BRICD_Source_Stage_9.zip bricd-stage9-review`. The separate [Overleaf ZIP](../report/BRICD_Overleaf_Source.zip) carries `main.tex`, four vector graphics and their font notice.

## Public repository

On 28 November 2026 the owner authorized public release of the project. The repository contains the source history, both evidence tags, engineering tables, verification records and review PDFs. The local-only paths referenced in older checkpoints remain private. [Public repository](https://github.com/Kalash4152/bricd-ear-eeg)

## Release contents and rights review

- The project source has no owner-selected license file. The owner should choose the publication terms and confirm rights for all material they intend to publish. The vector PDFs embed Bitstream Vera regular and bold fonts supplied by ReportLab 4.4.9. The font redistribution notice is in both source packages. [Figure source map](../report/figures/README.md) · [Bitstream Vera font notice](../report/figures/bitstream-vera-license.txt)
- The official EESM19 1.0.2 BIDS metadata specifies CC0. The source candidate contains the staged-window identifiers, hashes, derived tables, and acquisition code. The official dataset remains the route to the original recordings. [BIDS license metadata](https://raw.githubusercontent.com/OpenNeuroDatasets/ds005185/1.0.2/dataset_description.json) · [Acquisition instructions](eesm19.md)
- Private coursework, assignment originals, raw/staged EEG, local logs, and scratch renders are ignored in Git. The source snapshot comes from Git, so ignored files stay in the live folder. Rebuild the report from `main.tex` and the bundled graphics. [Report instructions](../report/README.md)
- The local [archive QA](../results/local/stage9-release/archive-audit.txt) checks the contents and hashes, tests exclusion of local inputs and standard credential artifacts, and matches the report inputs to the Overleaf ZIP. Owner publication and verification of a public tag URL remain separate steps.

## Owner steps for public release and submission

1. Confirm the rights and repository owner, then publish the reviewed source and tag if you want a public companion. Open the repository and tag link while signed out. Use the verified public URL in the Overleaf report, then rerun the page limit and content checks. Use a new tag if the report source changes.
2. Keep the Overleaf project private while compiling and reviewing. Export it as `Kalash_Bheda_Submission.pdf`. Follow [the Overleaf import guide](https://www.overleaf.com/learn/latex/Kb/Uploading_a_project) and [PDF export guide](https://docs.overleaf.com/managing-projects-and-files/downloading-a-project).
3. Use the organizer's invitation to confirm the channel, exact cutoff and time zone. The original brief establishes 30 November 2026. Submit through the verified channel and save the receipt with the PDF and source tag.
