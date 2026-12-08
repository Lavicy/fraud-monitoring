# Full PaySim run — 8 December 2026

The original public [Kaggle PaySim dataset](https://www.kaggle.com/datasets/ealaxi/paysim1/data) was downloaded through its public download endpoint and extracted locally. No bank/customer records, user credentials or manually supplied CSV were used.

- Original file: `PS_20174392719_1491204439457_log.csv`, 493,534,783 bytes.
- SHA-256: `16910f90577b0d981bf8ff289714510bb89bc71bff7d3f220f024e287e4eea6b`.
- 6,362,620 transactions; 8,213 fraud labels.
- 7,597 repeated four-column projections were retained because the projection is not a unique transaction identifier.
- [Manifest and configuration](../evidence/paysim-run-001/manifest.json) record the exact code hash, package versions, inputs and assumptions.

## Chronological partitions

The split uses observed days, not row counts. Because transaction volume is uneven, 60% of the observed days contain about 94.4% of the transactions.

| Partition | Simulation steps | Days | Transactions | Fraud labels | Fraud prevalence |
|---|---|---:|---:|---:|---:|
| Train | 1–432 | 18 | 6,008,416 | 4,857 | 0.0808% |
| Validation | 433–576 | 6 | 192,778 | 1,516 | 0.7864% |
| Test | 577–743 | 7 | 161,426 | 1,840 | 1.1398% |

The roughly fourteen-fold prevalence difference between train and test is a material limitation. The final observed day contains 272 transactions, all fraud-labelled, across 23 observed hours. This is a feature of this simulation/extract, not evidence that a real bank would experience the same pattern. That day remains included and explicitly flagged; removing it after seeing the outcomes would change the evaluation.

## Held-out policy comparison

Configuration was unchanged from the initial implementation: 100 reviews per observed day, score × amount priority, review cost 5, false-positive friction cost 2, loss fraction 50%, and review effectiveness 80%. Costs are hypothetical dataset units, not GBP or realised losses.

The validation-selected threshold was **0.010607979734008866**. The threshold remained fixed for the test set.

| Policy | Eligible alerts | Reviewed | Overflow | Reviewed fraud labels | Review precision | Review recall | Total scenario cost proxy |
|---|---:|---:|---:|---:|---:|---:|---:|
| No alerts | 0 | 0 | 0 | 0 | Undefined | 0.00% | 1,483,322,916.82 |
| Default threshold 0.5 | 188 | 188 | 0 | 188 | 100.00% | 10.22% | 1,032,980,346.29 |
| Validation-selected | 933 | 622 | 311 | 439 | 70.58% | 23.86% | 591,762,093.10 |
| All eligible, then daily ranking | 161,426 | 700 | 160,726 | 494 | 70.57% | 26.85% | 550,046,075.65 |

Exact computed values are in [test_policy_comparison.csv](../evidence/paysim-run-001/test_policy_comparison.csv). Review recall measures selection of eventually fraud-labelled cases, not confirmed prevention. The selected policy's pre-capacity alert recall was 26.47%; 1,401 fraud-labelled records were not selected for review. Three test days exceeded review capacity.

**The validation-selected policy was not the lowest-cost policy on the test period.** Making every transaction eligible and ranking within the same daily budget produced a lower cost proxy on this later sample, but created 160,726 unresolved alerts. The cost model does not charge for managing that unresolved queue or for delay caused merely by flagging a transaction, so it cannot establish that this is operationally preferable. The held-out result is reported without retuning or relabelling the winner.

The model's held-out Average Precision was **0.2838** against a prevalence baseline of **0.0114**; its Brier score was **0.00961**. These diagnostics do not establish adequate calibration. A shallow model using only payment type and amount leaves substantial fraud-label coverage gaps.

## Visual inspection

![Validation trade-offs](../evidence/paysim-run-001/validation-tradeoffs.png)

![Held-out daily workload](../evidence/paysim-run-001/daily-workload.png)

The all-eligible policy and no-alert boundary are explicit alternatives. These figures are computed from the full PaySim run, unlike the small fixtures used for unit tests.

## What this supports in an interview

The useful finding is a transparent operational trade-off: the chosen threshold broadens review coverage relative to 0.5, but uses more resources, introduces false positives and leaves overflow. It also does not remain cost-optimal on the later sample. This provides concrete material for discussing risk appetite, monitoring, limited capacity, data shifts and model limitations.

A next research iteration could examine calibration, additional independently justified features, realistic backlog costs and rolling validation. Any changes informed by these test outcomes need a new evaluation design; the same test period can no longer be treated as untouched evidence for the revised policy. No production deployment, realised savings or securities-settlement capability is claimed.
