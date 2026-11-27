# BRICD project handoff

## Resume from the live folder

- Read the current checkpoint in [STATUS.md](STATUS.md), then inspect the files and results it links. Use [README.md](README.md) for reproduction commands and [the claim ledger](docs/claims.md) for evidence behind conclusions.
- Use the original assignment, `Submission_Task.pdf`, for submission requirements. The stage plan and implementation blueprint are in `docs/local/`. The user's latest request sets the scope of each session.
- Use the user's existing authorization for routine in-scope work. Public release and final submission are owner actions unless the user explicitly authorizes them.

## Write checkpoints as work happens

- Keep the latest checkpoint at the top of `STATUS.md`. Record the IST date and time, stage and task IDs, current state, decisions, blockers, and the next runnable step.
- Add a dated entry to the stage evidence after each meaningful change or run, before ending a session, and before handing work to another agent. Include changed paths, exact commands and inputs, observed results or failure messages, and the output paths. Give settings, seed or recording IDs where relevant.
- For a long-running job, record the launch command, where to check it, and the expected output when it starts. Update the checkpoint after verifying the result. Keep completed evidence and open items available to the next session.
- Save numerical output in `results/`, assumptions and claims in `docs/claims.md`, and report edits in `report/`. Label predictions, simulations, recorded-data results, and observed limitations. Keep raw recordings and private source materials in the ignored local paths.
