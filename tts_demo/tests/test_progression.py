import unittest

import progression


class ProgressionTests(unittest.TestCase):
    def test_new_player_is_level_one_with_no_points(self):
        r = progression.compute(0, 0, 0)
        self.assertEqual(r["level"]["n"], 1)
        self.assertEqual(r["points"], 0)
        self.assertEqual(r["next"]["sent_needed"], 50)

    def test_level_two_at_fifty_sent_even_if_nothing_reviewed(self):
        self.assertEqual(progression.compute(50, 0, 0)["level"]["n"], 2)

    def test_level_three_needs_eighty_percent_validated_among_reviewed(self):
        self.assertEqual(progression.compute(150, 0, 0)["level"]["n"], 2)   # rien relu
        self.assertEqual(progression.compute(150, 7, 3)["level"]["n"], 2)   # 70 %
        self.assertEqual(progression.compute(150, 8, 2)["level"]["n"], 3)   # 80 %
        self.assertEqual(progression.compute(150, 2, 0)["level"]["n"], 2)   # trop peu de relectures

    def test_level_four_needs_eighty_five_percent(self):
        self.assertEqual(progression.compute(400, 82, 18)["level"]["n"], 3)
        self.assertEqual(progression.compute(400, 85, 15)["level"]["n"], 4)

    def test_level_five_needs_a_nomination(self):
        self.assertEqual(progression.compute(500, 95, 5)["level"]["n"], 4)
        top = progression.compute(500, 95, 5, nominated=True)
        self.assertEqual(top["level"]["n"], 5)
        self.assertIsNone(top["next"])

    def test_points_split_effort_and_validation(self):
        r = progression.compute(10, 4, 1)
        self.assertEqual(r["effort_points"], 50)
        self.assertEqual(r["validated_points"], 40)
        self.assertEqual(r["points"], 90)
