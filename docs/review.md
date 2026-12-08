# Review and verification record

Reviewed on 8 December 2026 against the connected public repository [Lavicy/fraud-monitoring](https://github.com/Lavicy/fraud-monitoring), whose reported main head was `e1ae6761ae3f9e40b2369f78811259f608c427db`.

## Findings in the original repository

1. The current project is descriptive analysis, not a trained fraud classifier. It loads four PaySim columns, validates them, compares payment types and amounts, and inspects daily patterns.
2. It already makes useful distinctions between rates and counts, complete and partial days, simulated data and real bank records, and transaction amount and final financial loss.
3. Its README contains historical descriptive counts, while the notebook has cleared outputs and says it has not been run on the full CSV in that revision. Those figures are not newly verified evidence. The rewritten README makes the evidence status explicit and retains the old text separately.
4. There was no operational review queue, capacity-constrained policy comparison, threshold-selection workflow, model implementation or automated test suite in the inspected main tree.
5. Dependencies were unpinned and no input/code fingerprint or run manifest was recorded.

## Changes made

- Preserved the original notebook, data guide and original dependency file byte for byte; archived the original README.
- Added a small, interpretable classifier and chronological training/validation/test workflow.
- Added explicit cost assumptions, validation-only threshold selection, comparable held-out baselines, label-free daily queue allocation, overflow controls and sensitivity tables.
- Added an analysis notebook reading completed runs, plus methodology, role mapping and an operational control runbook.
- Added meaningful tests using invented records. Their numerical results are not PaySim findings.

## Verified

14 automated tests passed locally under Python 3.14.6. They cover invalid data/configuration, retained duplicate projections, time separation, model feature boundaries, hand-calculated cost/overflow, alternate ranking, deterministic ties, score=1/no-alert handling, zero and unlimited capacity, undefined ratios, label-free queue ranking, validation threshold choice, reproducible outputs, held-out label isolation, overwrite protection and the command-line entry point.

The five code cells of the new analysis notebook also executed headlessly against synthetic fixture reports. Both plots were rendered and inspected. Notebook schemas validated. Test plots remain outside the deliverable so they cannot be mistaken for PaySim results.

Preservation checks matched these Git blob hashes from the connector:

| Preserved content | Blob SHA |
|---|---|
| Original notebook | `b50b598c09d6923334e81c16491e79c8471e177c` |
| Data README | `692c3ff63b50d41787675175471e78e782c9057a` |
| Original requirements | `a8dc86bf4af748966b39c0b90d2b5dae886aa4f6` |
| Archived original README | `d991950544d7e8086e56b85069078229877241a2` |

## Still pending

The user did not have the source CSV available initially. On 8 December 2026 it was downloaded directly from the original public Kaggle source, and the full extension plus all five analysis-notebook code cells ran successfully. Input size was 493,534,783 bytes; 6,362,620 transactions and 8,213 fraud labels were checked. Actual simulation results are recorded in `docs/results.md` and `evidence/paysim-run-001/`.

Empirical calibration assessment, real-bank validation and a formal full-scale peak-memory/runtime benchmark remain pending. No actual financial savings or securities-processing outcomes are claimed. Broader dependency-version ranges have not been exhaustively tested.

## Preservation and delivery

Work was implemented in an isolated local snapshot on `review/operational-risk`, with a baseline commit preserving the five original files. This is a safe working copy, not a clone of the repository's full history. The GitHub delivery uses the separate `review/operational-risk` branch, preserving the original main branch and its history. The repository name and visibility are unchanged. The raw PaySim CSV and individual alert queue are excluded from the upload; aggregate results and charts are included.
