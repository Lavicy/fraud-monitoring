# Relevance to securities services and financial operations

This project remains a mobile-money fraud simulation. Its value for an internship application is the evidence of analytical judgement, transparent trade-offs and control design.

| Demonstrated capability | Project evidence | Honest transfer to an operations discussion |
|---|---|---|
| Data quality and attention to detail | Input validation and reconciled control totals | Explain how you check inputs before relying on a report |
| Risk-based prioritisation | Reproducible score/exposure ranking under capacity | Explain why not all exceptions should receive equal priority |
| Commercial judgement | Explicit review/friction costs and residual exposure | Explain an assumption-dependent decision and what would change it |
| Operational awareness | Separate eligible alerts, reviewed cases and overflow | Discuss resources, unresolved exceptions and escalation |
| Python analysis and communication | Repeatable workflow, readable outputs, visual notebook | Translate a technical result into a decision with limitations |

M&G's official [2027 Asset Management COO Internship description](https://mgpru.wd3.myworkdayjobs.com/en-US/mandgprudential/job/London/Asset-Management--COO-Internship--London-_R20840) describes operations, business risk and controls, and data/AI. LSEG's [graduate programmes overview](https://www.lseg.com/en/careers/graduate-internship-programmes/graduate-programmes) describes analytical work and problem solving in businesses including Post Trade. These sources support the skills mapping; the latter is a general graduate overview, not evidence of a particular open 2027 internship. The mapping is an interpretation, not an employer endorsement. Sources checked 8 December 2026; vacancy availability is outside this project review.

## Interview explanation after the full-data run

“I extended a PaySim fraud-analysis project to explore how risk scores could support a capacity-limited review process. I separated training, threshold selection and held-out evaluation, and made review costs and residual exposure explicit. On the later test period, the chosen policy selected 439 of 1,840 fraud-labelled transactions for review and left 311 eligible alerts beyond capacity. I also found that the validation-selected policy did not achieve the lowest scenario cost on the test period, alongside a substantial shift in fraud prevalence. That showed why a policy needs monitoring and challenge before any production use.”

Be ready to explain why score × amount is only an exposure proxy, why overflow remains risky, and why the lowest-cost scenario may not meet a firm's risk appetite.

## Claims this project does not support

- Experience operating a securities settlement, custody, clearing or fund-accounting system.
- Identifying failed trades, calculating NAV, performing cash/position reconciliation or preventing settlement fails.
- Real bank/customer results, actual cost savings, production deployment or regulatory compliance.
- Generalisation to real customers or a claim that the validation-selected policy is universally optimal.

When discussing the completed run, report its exact held-out sample, policy assumptions, recall, precision, overflow and scenario cost comparison. Use “hypothetical cost proxy under stated assumptions,” not “money saved.” Explain your own understanding of the implementation before adding the extension to a CV.
