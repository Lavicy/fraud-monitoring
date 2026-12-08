# Running and interpreting the project

Run commands from the repository root.

## Run it

Use Python 3.11 or newer for the extension. Tests were run using Python 3.14.6; the recorded environment is in [requirements-tested.txt](../requirements-tested.txt). The broader supported ranges below have not all been tested.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-ops.txt
python -m unittest discover -s tests -v
```

On Windows, activate with `.venv\Scripts\activate`.

Download the original CSV following [data/README.md](../data/README.md). Then run from the project folder:

```bash
python fraud_ops.py \
  --data data/PS_20174392719_1491204439457_log.csv \
  --config config/operations.json \
  --dataset-label paysim \
  --output reports/paysim-run-001
```

The run refuses to overwrite an existing non-empty output folder. Allow several GB of memory for the full CSV; the full run completed locally, but a formal runtime/peak-memory benchmark was not recorded. Do not use a tiny first-row sample to make claims about the full data.

For the original notebook and the new visual walkthrough:

```bash
python -m pip install -r requirements.txt
python -m notebook operational_analysis.ipynb
```

Open `fraud_analysis.ipynb` for the original descriptive analysis. The new notebook reads an already-completed run and plots validation trade-offs and daily workload; it does not silently retrain the model.

## Read the outputs

Start with `manifest.json`: check the dataset label, row counts, date-step partitions, input hash, assumptions and limitations before quoting results.

- `validation_thresholds.csv`: every distinct tree-score boundary, plus all-eligible and no-alert choices. Selection minimises the hypothetical cost **after applying capacity**.
- `test_policy_comparison.csv`: frozen validation-selected policy versus threshold 0.5, no alerts and all transactions eligible, under the same capacity/ranking assumptions.
- `test_daily_controls.csv`: observed hours, raw alerts, reviewed cases, overflow, reviewed fraud labels, false positives and unreviewed fraud labels. Partial days are flagged.
- `test_alert_queue.csv`: source row IDs, scores, ranking values and `REVIEW_SELECTED` / `CAPACITY_ESCALATION` status. Fraud labels are excluded from this queue.
- `validation_sensitivity.csv`: capacity and review/friction-cost scenarios at the **fixed selected threshold**, using validation data only.
- `model_rules.txt`: readable tree splits. `RUN_NOTE.txt`: evidence and interpretation cautions.

`row_id` is a zero-based source-row reference, not a genuine payment identifier. Interpret it together with the input hash. Generated reports and datasets remain local and are ignored by Git. The `evidence/paysim-run-001/` folder contains only the reviewed aggregate outputs, model rules and charts from the completed run; it excludes the raw dataset and individual alert queue.

## Assumptions that change the decision

The example configuration assumes 100 reviews per observed day, a review cost of 5, false-positive friction cost of 2, loss fraction of 50%, and review effectiveness of 80%. **These are illustrative scenario inputs, not bank estimates.** All costs use the same hypothetical dataset currency units; they are not GBP.

The default priority is `score_amount` (uncalibrated tree score × amount). Set `priority` to `score` to study a different operational objective. Choose the objective using training/validation evidence, before inspecting held-out test results.

This is an **offline end-of-day batch** experiment. It grants each observed day its configured capacity, including partial days. Overflow is explicitly unreviewed, counted in residual exposure and marked for escalation; it is not carried into later days. A real workflow needs arrival times, ageing, service times, label delays, reviewer outcomes and durable case ownership.

Read [methodology](../docs/methodology.md), [control runbook](../docs/controls.md), and [review and verification](../docs/review.md) before interpreting performance or discussing the project in an interview.
