"""Small invented records validate logic, never PaySim performance."""

from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
import pandas as pd

from fraud_ops import (Config, NO_ALERT_THRESHOLD, allocate, evaluate, fit_model,
                       ranked_alerts, run, score_frame, select_threshold,
                       temporal_split, validate_data)


def fixture_data():
    rows = []
    for day in range(10):
        for hour in range(24):
            for number in range(3):
                rows.append({"step": day * 24 + hour + 1,
                             "type": ["TRANSFER", "PAYMENT", "CASH_OUT"][number],
                             "amount": float(10 + hour * 5 + number * 40),
                             "isFraud": int(number == 0 and hour % 6 == 0)})
    return pd.DataFrame(rows)


class OperationalControlsTests(unittest.TestCase):
    def setUp(self):
        self.config = Config(daily_capacity=1)
        self.frame = pd.DataFrame({
            "row_id": [0, 1, 2, 3], "day": [1, 1, 2, 2],
            "step": [1, 2, 25, 26], "type": ["TRANSFER"] * 4,
            "amount": [100., 200., 50., 20.], "isFraud": [1, 0, 1, 0],
            "score": [0.9, 0.8, 0.7, 0.1]})

    def evaluate(self, config=None, threshold=0.5):
        config = config or self.config
        return evaluate(self.frame, ranked_alerts(self.frame, config), threshold, config)

    def test_hand_calculated_cost_and_overflow(self):
        metrics, daily, queue = self.evaluate()
        self.assertEqual(metrics["alerts"], 3)
        self.assertEqual(metrics["reviewed"], 2)
        self.assertEqual(metrics["overflow"], 1)
        self.assertEqual(metrics["true_positives_reviewed"], 1)
        self.assertEqual(metrics["false_positives_reviewed"], 1)
        self.assertEqual(metrics["false_negatives_unreviewed"], 1)
        self.assertEqual(metrics["review_recall"], 0.5)
        self.assertEqual(metrics["alert_recall_before_capacity"], 1)
        self.assertAlmostEqual(metrics["total_cost_proxy"], 67.)
        self.assertEqual(set(queue.loc[queue.reviewed, "row_id"]), {1, 2})
        self.assertTrue(daily.reviewed.le(1).all())
        self.assertNotIn("isFraud", queue)

    def test_score_ranking_changes_actual_review(self):
        metrics, _, _ = self.evaluate(replace(self.config, priority="score"))
        self.assertAlmostEqual(metrics["total_cost_proxy"], 25.)
        self.assertEqual(metrics["review_recall"], 1.)

    def test_no_capacity_no_alerts_and_score_one(self):
        metrics, _, queue = self.evaluate(replace(self.config, daily_capacity=0))
        self.assertEqual(metrics["overflow"], 3)
        self.assertEqual(metrics["total_cost_proxy"], 75.)
        self.assertIsNone(metrics["review_precision"])
        self.assertFalse(queue.reviewed.any())
        self.frame.loc[0, "score"] = 1.
        metrics, _, queue = self.evaluate(threshold=NO_ALERT_THRESHOLD)
        self.assertEqual(metrics["alerts"], 0)
        self.assertTrue(queue.empty)

    def test_boundary_and_deterministic_ties(self):
        self.frame["score"] = 0.5
        self.frame["amount"] = 100.
        self.frame["step"] = [1, 1, 25, 25]
        shuffled = self.frame.sample(frac=1, random_state=8)
        ranked = ranked_alerts(shuffled, self.config)
        queue = allocate(ranked, 0.5, self.config)
        self.assertEqual(queue.loc[queue.reviewed, "row_id"].tolist(), [0, 2])
        self.assertEqual(len(queue), 4)

    def test_labels_cannot_change_queue_priority(self):
        altered = self.frame.copy()
        altered["isFraud"] = 1 - altered.isFraud
        pd.testing.assert_frame_equal(ranked_alerts(self.frame, self.config),
                                      ranked_alerts(altered, self.config))

    def test_threshold_selection_matches_hand_calculation(self):
        threshold, curve = select_threshold(self.frame, self.config)
        self.assertEqual(threshold, 0.9)
        self.assertAlmostEqual(curve.loc[curve.threshold.eq(threshold), "total_cost_proxy"].iloc[0], 40.)

    def test_unlimited_capacity_has_no_overflow(self):
        metrics, _, _ = self.evaluate(replace(self.config, daily_capacity=100))
        self.assertEqual(metrics["overflow"], 0)
        self.assertEqual(metrics["review_recall"], metrics["alert_recall_before_capacity"])

    def test_zero_fraud_denominators(self):
        self.frame["isFraud"] = 0
        metrics, _, _ = self.evaluate()
        self.assertIsNone(metrics["review_recall"])
        self.assertIsNone(metrics["alert_recall_before_capacity"])

    def test_invalid_configuration_and_scores(self):
        for fields in [{"daily_capacity": -1}, {"daily_capacity": 1.5},
                       {"daily_capacity": True}, {"loss_fraction": 2},
                       {"review_effectiveness": -0.1}, {"review_cost": float("nan")},
                       {"priority": "label"}]:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                Config(**fields)
        self.frame.loc[0, "score"] = np.inf
        with self.assertRaises(ValueError):
            ranked_alerts(self.frame, self.config)


class DataAndPipelineTests(unittest.TestCase):
    def test_invalid_data_fails_closed(self):
        original = fixture_data()
        for column, bad in [("amount", -1), ("amount", np.inf), ("step", 1.5),
                            ("step", 0), ("isFraud", 2), ("type", "UNKNOWN")]:
            frame = original.copy()
            # Allow bad floating values in an otherwise integer test column.
            if column == "step":
                frame[column] = frame[column].astype(float)
            frame.loc[0, column] = bad
            with self.subTest(column=column, bad=bad), self.assertRaises(ValueError):
                validate_data(frame)
        with self.assertRaises(ValueError):
            validate_data(original.drop(columns="type"))
        with self.assertRaises(ValueError):
            validate_data(original.iloc[:0])
        original.loc[0, "amount"] = np.nan
        with self.assertRaises(ValueError):
            validate_data(original)

    def test_duplicate_projection_is_retained(self):
        frame = fixture_data()
        result, quality = validate_data(pd.concat([frame, frame.iloc[[0]]]))
        self.assertEqual(len(result), len(frame) + 1)
        self.assertEqual(quality["duplicate_four_column_rows"], 1)
        self.assertTrue(result.row_id.is_unique)

    def test_temporal_separation_and_model_feature_boundary(self):
        frame, _ = validate_data(fixture_data())
        parts = temporal_split(frame)
        self.assertLess(parts["train"].step.max(), parts["validation"].step.min())
        self.assertLess(parts["validation"].step.max(), parts["test"].step.min())
        model = fit_model(parts["train"], Config(min_samples_leaf=2))
        before = score_frame(model, parts["test"])
        changed = parts["test"].copy()
        changed["isFraud"] = 1 - changed.isFraud
        changed["step"] += 1000
        after = score_frame(model, changed)
        np.testing.assert_array_equal(before.score, after.score)
        with self.assertRaises(ValueError):
            temporal_split(frame.loc[frame.day.le(4)])
        frame["isFraud"] = 0
        with self.assertRaises(ValueError):
            temporal_split(frame)

    def test_end_to_end_reproducibility_and_holdout_isolation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = fixture_data()
            path = root / "invented.csv"
            data.to_csv(path, index=False)
            config = Config(daily_capacity=5, min_samples_leaf=2)
            first = run(path, root / "first", config, "synthetic_test")
            second = run(path, root / "second", config, "synthetic_test")
            self.assertEqual(first, second)
            for file in (root / "first").iterdir():
                self.assertEqual(file.read_bytes(), (root / "second" / file.name).read_bytes())
            self.assertEqual(first["dataset_label"], "synthetic_test")
            self.assertEqual(first["splits"]["test"]["rows"], 144)
            # Change only held-out labels: policy selection must remain unchanged.
            mask = data.step.gt(8 * 24)
            data.loc[mask, "isFraud"] = 1 - data.loc[mask, "isFraud"]
            data.to_csv(path, index=False)
            third = run(path, root / "third", config, "synthetic_test")
            self.assertEqual(first["selected_threshold"], third["selected_threshold"])
            self.assertEqual((root / "first/validation_thresholds.csv").read_bytes(),
                             (root / "third/validation_thresholds.csv").read_bytes())
            with self.assertRaises(ValueError):
                run(path, root / "first", config, "synthetic_test")

    def test_command_line_smoke(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fixture_data().to_csv(root / "invented.csv", index=False)
            process = subprocess.run([
                sys.executable, "fraud_ops.py", "--data", str(root / "invented.csv"),
                "--output", str(root / "run"), "--dataset-label", "synthetic_test"],
                capture_output=True, text=True)
            self.assertEqual(process.returncode, 0, process.stderr)
            manifest = json.loads((root / "run/manifest.json").read_text())
            self.assertEqual(manifest["dataset_label"], "synthetic_test")
            self.assertEqual(manifest["selected_on"], "validation only")


if __name__ == "__main__":
    unittest.main()
