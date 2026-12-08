# Operational control runbook

This document separates controls executed by the code from controls a real team would still need to implement. No real cases are assigned, payments blocked or notifications sent.

| Risk / trigger | Implemented behaviour | Proposed human action |
|---|---|---|
| Missing fields, invalid types/values | Stop before producing reports | Data owner investigates source and records the resolution; do not silently fill labels |
| Repeated four-column projection | Count and retain rows | Obtain a real transaction identifier before declaring duplicates |
| Future information entering decisions | Training-only preprocessing; time-separated holdouts; label-free queue ranking | Reviewer confirms features were available at decision time and labels had matured |
| More alerts than available reviews | Mark overflow `CAPACITY_ESCALATION`; include its fraud exposure in cost | Operations lead agrees prioritisation, additional capacity or risk acceptance; record unresolved cases |
| Under-observed simulation day | Flag fewer than 24 distinct steps | Check missing records versus inactivity; do not claim equal daily coverage |
| Control totals do not reconcile | Raise an error | Investigate before using reports |
| Changed input, code or assumptions | Record SHA-256 hashes, config and versions; refuse report overwrite | Retain run evidence and document reason for change |
| High false positives / missed fraud exposure | Report review precision, recall, cost components and daily workload | Agree risk appetite with relevant stakeholders before changing threshold |

## Review sequence

1. Check `manifest.json`: dataset label must be appropriate, and the input should be the authorised source. A `synthetic_test` run is test evidence only.
2. Review partition dates/steps, counts and fraud prevalence. A dramatic change can reflect sampling or simulation behaviour rather than a useful business signal.
3. Compare raw alerts with reviewed cases and capacity escalations. A high alert recall does not mean the team reviewed or prevented that fraud.
4. Inspect the validation trade-off table and scenario assumptions. Explain the selected threshold and its disadvantages; keep held-out test data out of the decision.
5. Reconcile daily figures and review queues. Zero-based source row IDs are meaningful only against the same input hash.
6. Record human approval and any unresolved exceptions outside this prototype before considering deployment.

## Not implemented

Durable case state, assigned owners, maker-checker approval, real SLAs, ageing/rollover queues, intraday arrival/service-time simulation, genuine investigator outcomes, live drift alerts, access control and production monitoring are not implemented. The status field is an analysis output, not a case management system. No statutory or firm-specific compliance claim is made.

If developing this further, first obtain the data needed for those controls. For securities operations, use a separate genuine or explicitly synthetic trade/reconciliation dataset with relevant identifiers, intended settlement dates, counterparties, matching status and exception outcomes. Fraud labels are not settlement failures.
