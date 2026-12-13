import unittest
from datetime import date

from museum.community_source_reliability import (
    _freshness, assess_source, parse_evidence_reliability,
)


class SourceReliabilityTests(unittest.TestCase):
    def test_missing_or_invalid_dates_remain_unknown(self):
        self.assertEqual(_freshness(None, today=date(2026, 12, 14)), "unknown")
        self.assertEqual(_freshness("not-a-date", today=date(2026, 12, 14)), "unknown")

    def test_explicit_dates_are_classified_by_age(self):
        today = date(2026, 12, 14)
        self.assertEqual(_freshness("2026-12-01", today=today), "fresh")
        self.assertEqual(_freshness("2026-07-01", today=today), "aging")
        self.assertEqual(_freshness("2025-01-01", today=today), "stale")

    def test_future_dates_are_not_treated_as_fresh(self):
        self.assertEqual(_freshness("2027-01-01", today=date(2026, 12, 14)), "unknown")

    def test_known_stale_source_is_not_hidden_by_unknown_date(self):
        evidence = (
            "[SOURCE META] id=unknown kind=game_rule authority=0.98 "
            "freshness=unknown updated=unknown group=astrix-config\\n"
            "[SOURCE META] id=stale kind=build_guide authority=0.62 "
            "freshness=stale updated=2024-01-01 group=curated-guide-index"
        )
        result = parse_evidence_reliability(evidence)
        self.assertEqual(result["freshness"], "stale")

    def test_retrieval_group_is_not_independent_per_document(self):
        first = assess_source("doc-a", "game_rule", "museum/config.py:PULL_CONFIG")
        second = assess_source("doc-b", "game_rule", "museum/config.py:TIER_CONFIG")
        evidence = (
            f"[SOURCE META] id={first.source_id} kind={first.kind} "
            f"authority={first.authority_score:.2f} freshness={first.freshness} "
            f"updated=unknown group={first.independence_group}\n"
            f"[SOURCE META] id={second.source_id} kind={second.kind} "
            f"authority={second.authority_score:.2f} freshness={second.freshness} "
            f"updated=unknown group={second.independence_group}"
        )
        result = parse_evidence_reliability(evidence)
        self.assertEqual(result["source_count"], 2)
        self.assertEqual(result["independent_source_count"], 1)
        self.assertEqual(result["freshness"], "unknown")

    def test_distinct_source_families_count_separately(self):
        evidence = (
            "[SOURCE META] id=cfg kind=game_rule authority=0.98 freshness=unknown "
            "updated=unknown group=astrix-config\n"
            "[SOURCE META] id=guide kind=build_guide authority=0.62 freshness=fresh "
            "updated=2026-12-01 group=curated-guide-index"
        )
        result = parse_evidence_reliability(evidence)
        self.assertEqual(result["independent_source_count"], 2)
        self.assertEqual(result["freshness"], "unknown")
        self.assertEqual(result["sources"][1]["updated_at"], "2026-12-01")


if __name__ == "__main__":
    unittest.main()
