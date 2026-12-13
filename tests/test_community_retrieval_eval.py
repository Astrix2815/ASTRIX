import unittest

from tools.bench.eval_community_retrieval import evaluate


class CommunityRetrievalEvaluationTests(unittest.TestCase):
    def test_golden_set_meets_retrieval_and_abstention_thresholds(self):
        report = evaluate(k=5)
        metrics = report["metrics"]
        self.assertGreaterEqual(metrics["recall_at_k"], 0.90, report["results"])
        self.assertGreaterEqual(metrics["hit_rate_at_1"], 0.80, report["results"])
        self.assertEqual(metrics["abstention_accuracy"], 1.0, report["abstention_results"])

    def test_golden_set_covers_all_nine_supported_locales(self):
        report = evaluate(k=5)
        languages = {row["language"] for row in report["results"]}
        self.assertTrue({"en", "vi", "ja", "zh-CN", "ko", "hi", "es", "fr", "de"} <= languages)


if __name__ == "__main__":
    unittest.main()
