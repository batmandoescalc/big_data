"""Exact-Jaccard check of LSH candidate pairs on four tiny articles."""

import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import pair_accuracy  # noqa: E402

ARTICLES = [
    {"article_id": 1, "text": "the volcano erupted in the night and ash fell"},
    {"article_id": 2, "text": "the volcano erupted in the night and ash rose"},
    {"article_id": 3, "text": "a river runs past the old stone bridge today"},
    {"article_id": 4, "text": "chess openings begin with a pawn or a knight"},
]


class PairAccuracyTest(unittest.TestCase):
    """Precision and recall of candidate pairs match a hand count."""

    def setUp(self):
        self.sets = pair_accuracy.shingle_sets([json.dumps(a) for a in ARTICLES], 3)

    def test_jaccard_matches_a_hand_count(self):
        # Articles 1 and 2 share 6 of their 7 three-word shingles each: 6 / 8.
        self.assertEqual(pair_accuracy.jaccard(self.sets["1"], self.sets["2"]), 0.75)

    def test_true_pairs_finds_only_the_similar_pair(self):
        self.assertEqual(list(pair_accuracy.true_pairs(self.sets, 0.3)), [("1", "2")])

    def test_one_right_and_one_wrong_candidate_is_half_precision_full_recall(self):
        result = pair_accuracy.report(self.sets, [("2", "1"), ("3", "4")], thresholds=(0.5,))
        self.assertEqual(result["by_threshold"][0],
                         {"threshold": 0.5, "true_pairs": 1, "candidates_at_or_above": 1,
                          "precision": 0.5, "recall": 1.0})

    def test_a_missed_true_pair_lowers_recall(self):
        result = pair_accuracy.report(self.sets, [("3", "4")], thresholds=(0.5,))
        self.assertEqual(result["by_threshold"][0]["recall"], 0.0)


if __name__ == "__main__":
    unittest.main()
