import unittest
from scripts.history import team_stats, missing_team_stats, settle


def fixture(home=(4, 2, 0), away=(5, 1, 0)):
    def stats(team_id, values):
        return {"team": {"id": team_id}, "statistics": [
            {"type": name, "value": v}
            for name, v in zip(("Corner Kicks", "Yellow Cards", "Red Cards"), values)]}
    return {"teams": {"home": {"id": 10}, "away": {"id": 20}},
            "score": {"fulltime": {"home": 2, "away": 1}},
            "statistics": [stats(20, away), stats(10, home)]}


class MissingStatsTests(unittest.TestCase):
    def test_explicit_zero_and_team_order(self):
        self.assertEqual(team_stats(fixture((0, 0, 0))), ([0, 5], [0, 1]))

    def test_null_corner_is_missing(self):
        fx = fixture((None, 2, 0))
        self.assertEqual(team_stats(fx), (None, [2, 1]))
        self.assertTrue(missing_team_stats("cu9.5", fx))
        self.assertTrue(missing_team_stats("hcu3.5", fx))
        self.assertIsNone(settle("cu9.5", fx, {}))

    def test_null_card_is_missing(self):
        fx = fixture((4, 2, None))
        self.assertEqual(team_stats(fx), ([4, 5], None))
        self.assertTrue(missing_team_stats("ku3.5", fx))
        self.assertIsNone(settle("ku3.5", fx, {}))

    def test_invalid_statistics_are_missing(self):
        for value in (True, -1, 1.5, "mangler"):
            with self.subTest(value=value):
                self.assertIsNone(team_stats(fixture((value, 2, 0)))[0])

    def test_wrong_team_is_missing(self):
        fx = fixture()
        fx["statistics"][0]["team"]["id"] = 30
        self.assertEqual(team_stats(fx), (None, None))

    def test_missing_stats_do_not_block_goal_market(self):
        fx = fixture()
        fx["statistics"] = []
        self.assertFalse(missing_team_stats("o25", fx))
        self.assertTrue(settle("o25", fx, {}))

    def test_valid_stats_and_push_are_distinct(self):
        fx = fixture()
        self.assertFalse(missing_team_stats("cu9.0", fx))
        self.assertIsNone(settle("cu9.0", fx, {}))
        self.assertTrue(settle("cu9.5", fx, {}))
