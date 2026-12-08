"""Offline fraud alert and operational risk experiment; not a production control."""

import argparse
from dataclasses import asdict, dataclass, replace
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import platform

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.metrics import average_precision_score, brier_score_loss
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.tree import DecisionTreeClassifier, export_text


COLUMNS = ["step", "type", "amount", "isFraud"]
PAYMENT_TYPES = {"CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER"}
FEATURES = ["type", "amount"]
NO_ALERT_THRESHOLD = float(np.nextafter(1.0, 2.0))


@dataclass(frozen=True)
class Config:
    daily_capacity: int = 100
    review_cost: float = 5.0
    false_positive_cost: float = 2.0
    loss_fraction: float = 0.5
    review_effectiveness: float = 0.8
    priority: str = "score_amount"
    max_depth: int = 4
    min_samples_leaf: int = 100
    random_state: int = 42

    def __post_init__(self):
        for name in ["daily_capacity", "max_depth", "min_samples_leaf", "random_state"]:
            value = getattr(self, name)
            minimum = 1 if name in {"max_depth", "min_samples_leaf"} else 0
            if type(value) is not int or value < minimum:
                raise ValueError(f"{name} must be an integer >= {minimum}")
        for name in ["review_cost", "false_positive_cost", "loss_fraction", "review_effectiveness"]:
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not np.isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and non-negative")
        if self.loss_fraction > 1 or self.review_effectiveness > 1:
            raise ValueError("loss_fraction and review_effectiveness must be <= 1")
        if self.priority not in {"score", "score_amount"}:
            raise ValueError("priority must be score or score_amount")


def validate_data(raw):
    """Fail closed on invalid inputs; retain legitimate repeated projections."""
    missing = sorted(set(COLUMNS) - set(raw.columns))
    if missing:
        raise ValueError(f"Missing columns: {missing}")
    frame = raw[COLUMNS].copy()
    if frame.empty or frame.isna().any().any():
        raise ValueError("Input must be non-empty and contain no missing values")
    for name in ["step", "amount", "isFraud"]:
        frame[name] = pd.to_numeric(frame[name], errors="raise")
        if not np.isfinite(frame[name]).all():
            raise ValueError(f"{name} must contain finite values")
    if not (frame.step.ge(1) & frame.step.eq(np.floor(frame.step))).all():
        raise ValueError("step must be a positive whole simulated hour")
    if frame.step.max() > np.iinfo(np.int64).max // 2:
        raise ValueError("step is outside supported integer range")
    if not frame.amount.ge(0).all() or not frame.isFraud.isin([0, 1]).all():
        raise ValueError("amount must be >= 0 and isFraud must be 0 or 1")
    if not frame.type.isin(PAYMENT_TYPES).all():
        raise ValueError("Unrecognised payment type; review schema before proceeding")
    quality = {
        "rows": len(frame),
        "fraud_labels": int(frame.isFraud.sum()),
        "duplicate_four_column_rows": int(frame.duplicated().sum()),
        "duplicate_action": "retained: four columns are not a transaction identifier",
    }
    frame["row_id"] = np.arange(len(frame), dtype=np.int64)
    frame["day"] = ((frame.step - 1) // 24 + 1).astype(np.int64)
    return frame, quality


def temporal_split(frame):
    """Whole observed simulation days; never split one day across partitions."""
    days = sorted(frame.day.unique())
    if len(days) < 5:
        raise ValueError("Need at least five observed days for train/validation/test")
    train_end, validation_end = int(len(days) * 0.6), int(len(days) * 0.8)
    subsets = [days[:train_end], days[train_end:validation_end], days[validation_end:]]
    result = {}
    for name, selected_days in zip(["train", "validation", "test"], subsets):
        part = frame.loc[frame.day.isin(selected_days)].copy()
        if part.isFraud.nunique() != 2:
            raise ValueError(f"{name} needs both labels; use more data, not a random split to hide this")
        result[name] = part
    return result


def fit_model(train, config):
    transform = ColumnTransformer([
        ("payment_type", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["type"]),
        ("amount", "passthrough", ["amount"]),
    ])
    model = Pipeline([
        ("features", transform),
        ("tree", DecisionTreeClassifier(max_depth=config.max_depth,
                                       min_samples_leaf=config.min_samples_leaf,
                                       random_state=config.random_state)),
    ])
    model.fit(train[FEATURES], train.isFraud)
    return model


def score_frame(model, frame):
    # Labels, time, customer identifiers and post-transaction balances are excluded.
    result = frame.copy()
    result["score"] = model.predict_proba(frame[FEATURES])[:, 1]
    return result


def ranked_alerts(frame, config):
    """No label input is used to calculate priority or daily rank."""
    required = ["row_id", "day", "step", "type", "amount", "score"]
    queue = frame[required].copy()
    if queue.empty or queue.isna().any().any() or not queue.row_id.is_unique:
        raise ValueError("Queue requires non-empty, complete rows with unique row_id")
    if not (np.isfinite(queue.score) & queue.score.between(0, 1)).all():
        raise ValueError("Scores must be finite and between 0 and 1")
    if not (np.isfinite(queue.amount) & queue.amount.ge(0)).all():
        raise ValueError("Amounts must be finite and non-negative")
    queue["priority_value"] = queue.score * queue.amount if config.priority == "score_amount" else queue.score
    if not np.isfinite(queue.priority_value).all():
        raise ValueError("Non-finite priority value")
    # Explicit stable tie-break: higher score, earlier simulated hour, source row.
    return queue.sort_values(["day", "priority_value", "score", "step", "row_id"],
                             ascending=[True, False, False, True, True])


def allocate(ranked, threshold, config):
    if not np.isfinite(threshold) or threshold < 0 or threshold > NO_ALERT_THRESHOLD:
        raise ValueError("Invalid threshold")
    queue = ranked.loc[ranked.score.ge(threshold)].copy()
    queue["daily_rank"] = queue.groupby("day").cumcount() + 1
    queue["reviewed"] = queue.daily_rank.le(config.daily_capacity)
    queue["status"] = np.where(queue.reviewed, "REVIEW_SELECTED", "CAPACITY_ESCALATION")
    queue["reason"] = f"score >= threshold; ranked by {config.priority}; daily capacity applied"
    return queue


def ratio(numerator, denominator):
    return float(numerator / denominator) if denominator else None


def evaluate(frame, ranked, threshold, config):
    queue = allocate(ranked, threshold, config)
    result = frame[["row_id", "day", "step", "type", "amount", "isFraud", "score"]].copy()
    result["alert"] = result.row_id.isin(queue.row_id)
    result["reviewed"] = result.row_id.isin(queue.loc[queue.reviewed, "row_id"])
    fraud = result.isFraud.eq(1)
    reviewed = result.reviewed
    result["reviewed_fraud"] = fraud & reviewed
    result["reviewed_nonfraud"] = ~fraud & reviewed
    result["unreviewed_fraud"] = fraud & ~reviewed
    result["overflow"] = result.alert & ~reviewed
    # Historical labels evaluate a hypothetical policy, not realised savings.
    result["loss_proxy"] = result.amount * result.isFraud * config.loss_fraction * (1 - reviewed * config.review_effectiveness)
    result["review_cost_proxy"] = reviewed.astype(int) * config.review_cost
    result["friction_cost_proxy"] = result.reviewed_nonfraud.astype(int) * config.false_positive_cost
    result["total_cost_proxy"] = result.loss_proxy + result.review_cost_proxy + result.friction_cost_proxy
    if not np.isfinite(result.total_cost_proxy).all() or not np.isfinite(result.total_cost_proxy.sum()):
        raise ValueError("Cost calculation overflow; check amounts and scenario assumptions")
    tp = int(result.reviewed_fraud.sum())
    fp = int(result.reviewed_nonfraud.sum())
    fn = int(result.unreviewed_fraud.sum())
    negatives = int((~fraud).sum())
    daily = result.groupby("day").agg(
        transactions=("row_id", "size"), observed_hours=("step", "nunique"),
        fraud_labels=("isFraud", "sum"), alerts=("alert", "sum"),
        reviewed=("reviewed", "sum"), overflow=("overflow", "sum"),
        reviewed_fraud=("reviewed_fraud", "sum"), false_positives=("reviewed_nonfraud", "sum"),
        unreviewed_fraud=("unreviewed_fraud", "sum"), total_cost_proxy=("total_cost_proxy", "sum"))
    daily["capacity"] = config.daily_capacity
    daily["capacity_utilisation"] = daily.reviewed / config.daily_capacity if config.daily_capacity else np.nan
    daily["partial_observed_day"] = daily.observed_hours.lt(24)
    daily["escalation_required"] = daily.overflow.gt(0)
    metrics = {
        "threshold": float(threshold), "transactions": len(result),
        "alerts": int(result.alert.sum()), "reviewed": int(reviewed.sum()),
        "overflow": int(result.overflow.sum()), "overflow_days": int(daily.escalation_required.sum()),
        "true_positives_reviewed": tp, "false_positives_reviewed": fp,
        "false_negatives_unreviewed": fn, "true_negatives_unreviewed": negatives - fp,
        "review_precision": ratio(tp, tp + fp), "review_recall": ratio(tp, tp + fn),
        "review_false_positive_rate": ratio(fp, negatives),
        "alert_recall_before_capacity": ratio(int((fraud & result.alert).sum()), int(fraud.sum())),
        "review_rate": ratio(int(reviewed.sum()), len(result)),
        "reviewed_fraud_amount": float(result.loc[fraud & reviewed, "amount"].sum()),
        "unreviewed_fraud_amount": float(result.loc[fraud & ~reviewed, "amount"].sum()),
        "loss_proxy": float(result.loss_proxy.sum()),
        "review_cost_proxy": float(result.review_cost_proxy.sum()),
        "friction_cost_proxy": float(result.friction_cost_proxy.sum()),
        "total_cost_proxy": float(result.total_cost_proxy.sum()),
    }
    if not (len(queue) == metrics["reviewed"] + metrics["overflow"] and
            tp + fp + fn + negatives - fp == len(result) and
            daily.reviewed.le(config.daily_capacity).all()):
        raise RuntimeError("Control total reconciliation failed")
    return metrics, daily, queue


def threshold_candidates(scores):
    # A shallow tree has few distinct scores: sweep all decision boundaries.
    return np.unique(np.r_[0.0, np.asarray(scores), NO_ALERT_THRESHOLD])


def select_threshold(frame, config):
    ranked = ranked_alerts(frame, config)
    curve = pd.DataFrame([evaluate(frame, ranked, t, config)[0]
                          for t in threshold_candidates(frame.score)])
    best = curve.sort_values(["total_cost_proxy", "alerts", "threshold"],
                             ascending=[True, True, False]).iloc[0]
    return float(best.threshold), curve


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def run(csv_path, output, config, dataset_label="user_supplied"):
    output = Path(output)
    if output.exists() and any(output.iterdir()):
        raise ValueError("Output directory must be new or empty; preserve previous run evidence")
    frame, quality = validate_data(pd.read_csv(csv_path, usecols=COLUMNS))
    parts = temporal_split(frame)
    model = fit_model(parts["train"], config)
    validation = score_frame(model, parts["validation"])
    threshold, curve = select_threshold(validation, config)
    # The test set is first scored after model and threshold have been fixed.
    test = score_frame(model, parts["test"])
    ranked = ranked_alerts(test, config)
    chosen, daily, queue = evaluate(test, ranked, threshold, config)
    baselines = []
    for name, cutoff in [("no_alerts", NO_ALERT_THRESHOLD), ("default_0.5", 0.5), ("all_eligible", 0.0), ("validation_selected", threshold)]:
        row = evaluate(test, ranked, cutoff, config)[0]
        baselines.append({"policy": name, **row})
    sensitivity = []
    for capacity in sorted({0, config.daily_capacity // 2, config.daily_capacity, config.daily_capacity * 2}):
        scenario = replace(config, daily_capacity=capacity)
        row = evaluate(validation, ranked_alerts(validation, scenario), threshold, scenario)[0]
        sensitivity.append({"scenario": "capacity", "value": capacity, **row})
    for multiplier in [0.5, 1.0, 2.0]:
        scenario = replace(config, review_cost=config.review_cost * multiplier,
                           false_positive_cost=config.false_positive_cost * multiplier)
        row = evaluate(validation, ranked_alerts(validation, scenario), threshold, scenario)[0]
        sensitivity.append({"scenario": "review_and_friction_cost_multiplier", "value": multiplier, **row})
    split_summary = {}
    for name, part in parts.items():
        split_summary[name] = {"rows": len(part), "fraud_labels": int(part.isFraud.sum()),
                               "min_step": int(part.step.min()), "max_step": int(part.step.max()),
                               "days": int(part.day.nunique()), "fraud_rate": float(part.isFraud.mean())}
    features = model.named_steps["features"].get_feature_names_out()
    manifest = {
        "dataset_label": dataset_label, "input_sha256": sha256_file(csv_path),
        "code_sha256": sha256_file(__file__), "python": platform.python_version(),
        "versions": {name: version(name) for name in ["numpy", "pandas", "scikit-learn"]},
        "config": asdict(config), "quality": quality, "splits": split_summary,
        "features": FEATURES, "selected_on": "validation only", "selected_threshold": threshold,
        "ranking_score": "uncalibrated tree score; score_amount is an exposure proxy, not expected loss",
        "test_average_precision": float(average_precision_score(test.isFraud, test.score)),
        "test_brier_score": float(brier_score_loss(test.isFraud, test.score)),
        "test_prevalence_baseline": float(test.isFraud.mean()),
        "test_policy": chosen,
        "limits": ["Offline end-of-day batch; no real-time claim", "No backlog carry-forward",
                   "Full capacity granted on partially observed days", "Labels assumed available before each phase",
                   "Illustrative costs in dataset units, not GBP or realised savings",
                   "PaySim simulation is not securities settlement", "No production deployment"],
    }
    output.mkdir(parents=True, exist_ok=True)
    curve.to_csv(output / "validation_thresholds.csv", index=False)
    pd.DataFrame(baselines).to_csv(output / "test_policy_comparison.csv", index=False)
    pd.DataFrame(sensitivity).to_csv(output / "validation_sensitivity.csv", index=False)
    daily.to_csv(output / "test_daily_controls.csv")
    queue.to_csv(output / "test_alert_queue.csv", index=False)
    write_json(output / "manifest.json", manifest)
    (output / "model_rules.txt").write_text(export_text(model.named_steps["tree"], feature_names=list(features)), encoding="utf-8")
    (output / "RUN_NOTE.txt").write_text(
        f"Dataset label: {dataset_label}\n"
        "Actual computed outputs for this input only. Inspect manifest.json before quoting any metric.\n"
        "Costs are hypothetical scenario proxies. Review selection is not confirmed fraud prevention.\n"
        "CAPACITY_ESCALATION rows remain unreviewed in this experiment; no rollover is modelled.\n",
        encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=Path("config/operations.json"))
    parser.add_argument("--dataset-label", choices=["paysim", "synthetic_test", "user_supplied"], default="user_supplied")
    args = parser.parse_args()
    config = Config(**json.loads(args.config.read_text(encoding="utf-8")))
    manifest = run(args.data, args.output, config, args.dataset_label)
    print(f"Completed {args.dataset_label} run; evidence in {args.output}")
    print(f"Validation-selected threshold: {manifest['selected_threshold']:.8g}")


if __name__ == "__main__":
    main()
