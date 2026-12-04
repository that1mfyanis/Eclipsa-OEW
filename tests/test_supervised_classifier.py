import unittest

import numpy as np
import pandas as pd

from backend.app.modules.classification.supervised import matrix, threshold_for


class ClassifierFeatureTests(unittest.TestCase):
    def test_missing_context_and_history_are_masked(self):
        frame = pd.DataFrame({
            "frp_mw": ["8", np.inf], "sensor": [None, "VIIRS"],
            "hot_days_7d": [2, 5], "stationary_baseline_days": [0, 3],
            "history_span_days": [4, 10], "target": [1, 0],
        })
        cols = ("frp_mw", "sensor", "hot_days_7d", "stationary_baseline_days", "crop_fraction_9")
        scored = matrix(frame, cols, guard_history=True)
        self.assertEqual(tuple(scored), cols)
        self.assertEqual(scored["sensor"].tolist(), ["UNKNOWN", "VIIRS"])
        self.assertEqual(scored["frp_mw"].iloc[0], 8.)
        self.assertTrue(pd.isna(scored["frp_mw"].iloc[1]))
        self.assertTrue(pd.isna(scored["hot_days_7d"].iloc[0]))
        self.assertEqual(scored["hot_days_7d"].iloc[1], 5)
        self.assertTrue(scored["stationary_baseline_days"].isna().all())
        self.assertTrue(scored["crop_fraction_9"].isna().all())

    def test_threshold_preserves_required_recall(self):
        scores = np.array([0.9, 0.7, 0.6, 0.4, 0.3, 0.2])
        labels = np.array([1, 0, 1, 1, 0, 1])
        threshold = threshold_for(labels, scores, min_recall=0.75)
        self.assertEqual(threshold, 0.4)
        self.assertEqual(labels[scores >= threshold].sum(), 3)
