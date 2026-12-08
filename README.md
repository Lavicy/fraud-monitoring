# Transaction Fraud Monitoring & Operational Risk Analysis

A Python project exploring how fraud detection can support operational decisions when review capacity is limited.

Using the public **PaySim dataset**, I examine which transactions receive fraud alerts, which alerts can realistically be reviewed, what remains unresolved, and how different thresholds affect workload and risk.

## Project Overview

The dataset contains **6,362,620 simulated mobile-money transactions**, including **8,213 fraud-labelled records**. It does not contain real bank or customer records.

The project combines descriptive transaction analysis with an interpretable **Decision Tree** model and a capacity-limited review process.

The central question is:

> How should a team prioritise fraud alerts when increasing detection also increases false positives and review workload?

## Approach

- **Data validation:** Check missing values, transaction amounts, payment types, time steps and fraud labels. Count repeated records without automatically deleting potentially legitimate transactions.
- **Exploratory analysis:** Compare fraud counts and rates across payment types, transaction amounts and simulation days.
- **Chronological evaluation:** Separate earlier training data, a validation period for threshold selection, and a later held-out test period.
- **Risk-based prioritisation:** Rank eligible alerts using model score × transaction amount as an exposure proxy.
- **Capacity analysis:** Apply an illustrative limit of **100 reviews per simulation day** and record alerts that exceed capacity.
- **Cost-sensitive threshold selection:** Compare hypothetical residual fraud exposure, review costs and false-positive costs.

Model scores are not calibrated probabilities, and score × amount is not a measured expected financial loss.

## Results

The validation-selected threshold was approximately **0.010608**. Applied unchanged to the held-out test period:

| Measure | Result |
|---|---:|
| Test transactions | 161,426 |
| Fraud-labelled transactions | 1,840 |
| Alerts generated | 933 |
| Transactions selected for review | 622 |
| Alerts exceeding daily capacity | 311 |
| Fraud-labelled transactions selected | 439 |
| Review precision | 70.58% |
| Review recall | 23.86% |

Review recall measures the proportion of fraud-labelled transactions selected for review; it does not establish that fraud was prevented.

## What the Analysis Showed

Generating an alert and reviewing it are different operational outcomes. Limited capacity leaves unresolved cases even when the model has flagged them.

The validation-selected policy did **not** achieve the lowest hypothetical cost on the test period. Making every transaction eligible before daily ranking produced a lower cost proxy, but also created a much larger unresolved queue. The simplified cost model does not capture all the costs of managing that queue.

These findings show why a threshold should be assessed alongside operational capacity, unresolved exposure and performance on later data.

## Limitations and Reflection

**1. Simulation results do not establish real-world performance.**

PaySim represents simulated payment behaviour. Fraud prevalence increased from approximately **0.081% in training to 1.140% in testing**, creating materially different evaluation conditions. Further validation would require appropriately authorised, representative data and reliable investigation outcomes.

**2. Fraud coverage remains limited.**

The selected policy reviewed 439 of 1,840 fraud-labelled transactions in the test period. This leaves substantial residual exposure. The model uses only payment type and amount, so its results do not support using it as a standalone fraud control.

**3. The preferred threshold depends on assumptions.**

Daily capacity, review costs, loss fractions and review effectiveness are illustrative inputs rather than observed business estimates. Different assumptions could lead to a different decision. Probability calibration also remains unvalidated, limiting how confidently model scores can be interpreted.

**4. The workflow is an offline prototype.**

It allocates reviews using each simulation day's complete batch. It does not model real-time arrivals, review duration or backlog carried into later days. Overflow is recorded, but case ownership, escalation notifications, audit trails, access controls and production monitoring are not implemented.

The main reflection is that **a model score alone is insufficient to justify an operational decision**. A useful workflow also needs credible assumptions, sufficient review capacity, clear accountability and evidence that its performance remains acceptable over time.

## Next Steps

Further work would focus on probability calibration, more realistic cost and capacity assumptions, and backlog management. Any live application would require additional validation and a controlled shadow-mode trial.

## Reproducibility

The project includes:

- Automated tests covering data validation, cost calculations, ranking, capacity limits and separation of training, validation and test data.
- Run records containing configuration, package versions and input/code fingerprints.
- Readable model rules, policy comparisons and daily control reports.
- An analysis notebook for inspecting trade-offs and workload.

**14 automated tests passed**, and the full PaySim analysis was completed. These checks verify the implemented workflow; they do not establish production readiness.

## Explore the Project

- [Run instructions and output guide](docs/running.md)
- [Original transaction analysis](fraud_analysis.ipynb)
- [Model and operational analysis code](fraud_ops.py)
- [Results and visual walkthrough](operational_analysis.ipynb)
- [Full findings and limitations](docs/results.md)
- [Methodology](docs/methodology.md)
- [Operational control runbook](docs/controls.md)
- [Dataset instructions](data/README.md)

## Scope

This project demonstrates transferable skills in data validation, exception prioritisation, operational risk analysis and communicating trade-offs.

It analyses simulated mobile-money payments. It does not model securities settlement, custody or fund accounting, and no actual financial savings or production performance are claimed.
