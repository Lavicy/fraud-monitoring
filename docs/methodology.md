# Methodology and decision boundaries

## Data and evaluation

The input is the original four-column PaySim projection: `step`, `type`, `amount`, `isFraud`. Validation rejects missing/non-finite values, negative amounts, non-integral or non-positive steps, unrecognised payment types and labels outside 0/1. Repeated four-column rows are counted but retained: without a unique transaction ID, deleting them could remove legitimate records.

A simulation day is `(step - 1) // 24 + 1`. The earliest 60% of **observed days** train the model, the next 20% select the threshold, and the remaining days are held out. Whole days stay together. Rounding uses floor at the two cut points. Every partition must have both classes; otherwise the run stops. Missing calendar/simulation days are not invented or filled with transactions. This is a chronological holdout, not proof of robustness across independent institutions or economic regimes.

Only payment type and amount are model features. Time is used for partitioning and queue ordering. Fraud labels, customer identifiers, balance columns and `isFlaggedFraud` are excluded from model features. One-hot categories are fitted on training data. A fixed-depth Decision Tree (`max_depth=4`, `min_samples_leaf=100`, seed 42) is an interpretable baseline, not a claim of optimal modelling. There is no resampling or class weighting. The training and configuration choices must be locked before the final test evaluation.

Tree leaf scores are uncalibrated estimates. Average Precision (AP, not trapezoidal PR-AUC) is reported against held-out fraud prevalence, alongside Brier score. Neither metric establishes adequate probability calibration. Rare events and synthetic behaviour can create unstable results. Labels are assumed available by the next evaluation phase; real investigations may resolve much later. No customer-level independence claim is possible with the four-column projection.

## Eligibility and prioritisation

An alert is eligible when `score >= threshold`. Candidate thresholds include all distinct validation scores, 0 (all eligible), and the next representable float above 1 (no alerts, including when score equals 1). A shallow tree creates few score boundaries, so all of them can be inspected.

Eligible cases are ranked independently within each simulation day by either score or score × amount. Ties use higher score, then earlier step, then source-row ID. Only the first `daily_capacity` cases are selected. Label values never enter this ranking. The queue is an end-of-day allocation: it uses that day's whole batch, not a real-time arrival simulation.

`score × amount` is an exposure-ranking proxy. It can prefer a large lower-score payment to a smaller higher-score payment. It must not be described as a calibrated probability-weighted expected loss. Compare the operational objective and resulting missed cases before choosing it.

## Hypothetical cost model

For transaction i, let y be its eventual fraud label, A its amount, r indicate selection for review, L the loss fraction, e the assumed review effectiveness, c the per-review cost and f the false-positive friction cost:

`cost_i = y_i × A_i × L × (1 − r_i × e) + r_i × c + r_i × (1 − y_i) × f`

The total includes:

1. Full assumed fraud loss exposure for all unreviewed fraud labels, including capacity overflow.
2. Residual assumed exposure for reviewed fraud labels when effectiveness is below 100%.
3. Review cost for every reviewed case and friction cost only for reviewed non-fraud cases.

Unreviewed alerts incur no review/friction charge in this simplified scenario. This would understate costs if merely flagging a payment already delays it. There is no modelling of recoveries, claim reimbursement, investigator error patterns, opportunity cost or regulatory penalties. Transaction amount is not observed financial loss.

Choose the lowest total validation cost after the capacity constraint. Ties prefer fewer raw alerts, then a higher threshold. It is valid for no alerts to win under some assumptions; the code does not invent a commercially attractive conclusion. There is no minimum-recall constraint or real risk-appetite approval in this experiment.

Freeze the chosen threshold before evaluating the test set. Baselines use identical ranking and capacity rules. Sensitivity tables change capacity or review/friction costs **on validation data at the fixed chosen threshold**; they are stress tests, not newly optimised policies. Changing the policy after reading test results requires a new untouched evaluation window.

## Metric definitions

- Alert recall before capacity: fraud-labelled eligible alerts / all fraud-labelled cases.
- Review recall: fraud-labelled reviewed cases / all fraud-labelled cases. Review selection is not guaranteed prevention.
- Review precision: fraud-labelled reviewed cases / all reviewed cases.
- Review false-positive rate: non-fraud reviewed cases / all non-fraud cases.
- Overflow: eligible alerts not selected because that day's capacity is exhausted.
- Review rate: reviewed cases / all transactions.
- Undefined ratios are `null` in JSON or blank in CSV, not falsely reported as zero.

Control totals reconcile alerts = reviewed + overflow, and the review-based confusion matrix to input rows. Daily review count cannot exceed capacity. The queue excludes evaluation labels; daily evaluation tables necessarily use eventual labels and are retrospective.

## References

- [Scikit-learn: tuning decision thresholds](https://scikit-learn.org/stable/modules/classification_threshold.html) explains why threshold tuning needs data distinct from model training.
- [Scikit-learn: data leakage and pipelines](https://scikit-learn.org/stable/common_pitfalls.html) supports fitting preprocessing on training data and keeping test data out of policy decisions.
- [PaySim dataset source](https://www.kaggle.com/datasets/ealaxi/paysim1/data) provides the simulated payment data; follow its access and licence terms.
