import csv
import math
import tempfile
import unittest
from pathlib import Path
from scripts.validate_markets import audit, match_result, metrics, probabilities, scores


class MarketValidationTests(unittest.TestCase):
    def test_normalization_and_positive_probabilities(self):
        for odds in ([2.1, 3.4, 3.5], [1.32, 3.7], [2.4, 2.4]):
            for p in probabilities(odds).values():
                self.assertAlmostEqual(sum(p), 1.0, places=12)
                self.assertTrue(all(0 <= v <= 1 for v in p))

    def test_equal_odds_and_no_margin(self):
        for p in probabilities([3.0, 3.0, 3.0]).values():
            for v in p:
                self.assertAlmostEqual(v, 1/3)
        for p in probabilities([1.5, 3.0]).values():
            self.assertAlmostEqual(p[0], 2/3)

    def test_invalid_odds(self):
        for bad in ([1., 2.], [math.inf, 2.], [math.nan, 2.], [2.], [-3., 2.]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                probabilities(bad)

    def test_draw_and_total(self):
        self.assertEqual(match_result({"FTHG": "1", "FTAG": "1"}), {"1x2": 1, "ou25": 1})
        self.assertEqual(match_result({"FTHG": "1", "FTAG": "2"}), {"1x2": 2, "ou25": 0})

    def test_score_convention(self):
        b, ll = scores([.7, .3], 0)
        self.assertAlmostEqual(b, .18)
        self.assertAlmostEqual(ll, -math.log(.7))

    def test_common_sample_and_missing_markets(self):
        fields = ["Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG", "PSH", "PSD", "PSA", "P>2.5", "P<2.5", "PSCH"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"2526_E0.csv"
            with path.open("w", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(fields)
                w.writerow(["01/08/2025", "A", "B", 1, 1, 2.1, 3.4, 3.5, 1.9, 2.0, 99])
                w.writerow(["02/08/2025", "C", "D", 2, 1, 2.0, "", 3.5, 1.9, 2.0, 99])
                w.writerow(["01/08/2025", "A", "B", 1, 1, 2.1, 3.4, 3.5, 1.9, 2.0, 99])
            report = audit(tmp)
        self.assertEqual(report["unikke_gyldige_kampe"], 2)
        self.assertEqual(report["udeladt"]["dublet"], 1)
        self.assertEqual(report["udeladt"]["1x2_mangler_gyldige_odds"], 1)
        self.assertEqual(report["markeder"]["1x2"]["samlet"]["n"], 1)
        self.assertEqual(report["markeder"]["ou25"]["samlet"]["n"], 2)
        self.assertEqual(report["markeder"]["1x2"]["samlet"]["modeller"], metrics([(probabilities([2.1, 3.4, 3.5]), 1)])["modeller"])

    def test_empty_sample(self):
        self.assertEqual(metrics([]), {"n": 0})
