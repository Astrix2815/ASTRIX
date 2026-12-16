import unittest

from museum.community_answer_audit import audit_generated_answer


class CommunityAnswerAuditTests(unittest.TestCase):
    def test_factual_prompts_require_grounding_but_casual_chat_does_not(self):
        from museum.community_answer_audit import requires_grounded_evidence
        self.assertTrue(requires_grounded_evidence("What is the live banner right now?"))
        self.assertTrue(requires_grounded_evidence("How many pulls does pity need?"))
        self.assertTrue(requires_grounded_evidence("cái banner hiện tại thế nào?"))
        self.assertTrue(requires_grounded_evidence("现在的卡池是什么？"))
        self.assertTrue(requires_grounded_evidence("今のイベントは何？"))
        self.assertTrue(requires_grounded_evidence("현재 배너가 뭐야?"))
        self.assertTrue(requires_grounded_evidence("अभी कौन सा बैनर है?"))
        self.assertTrue(requires_grounded_evidence("¿Cuál es el banner actual?"))
        self.assertTrue(requires_grounded_evidence("Quel est le prix actuel ?"))
        self.assertTrue(requires_grounded_evidence("Was ist der aktuelle Banner?"))
        self.assertFalse(requires_grounded_evidence("That was a great pull!"))
        self.assertFalse(requires_grounded_evidence("Haha, congrats!"))
        self.assertFalse(requires_grounded_evidence("Really?"))
        self.assertFalse(requires_grounded_evidence("Really, why?"))

    def test_factual_question_without_evidence_is_high_risk(self):
        result = audit_generated_answer(
            "How many pulls guarantee the character?",
            "You are guaranteed the character after 90 pulls.",
            None,
        )
        self.assertEqual(result["risk_level"], "high")
        self.assertEqual(result["verification_status"], "no_evidence")
        self.assertGreaterEqual(result["risk_score"], 65)
        self.assertTrue(result["hard_claims"])

    def test_unsupported_numeric_claim_is_flagged_against_evidence(self):
        result = audit_generated_answer(
            "How many coins do I get?",
            "You receive 5000 Coins.",
            "Players can receive 2500 Coins from this reward.",
        )
        self.assertEqual(result["risk_level"], "high")
        self.assertEqual(result["verification_status"], "unsupported_claims")

    def test_grounded_hard_claim_passes_limited_check(self):
        result = audit_generated_answer(
            "How many fragments are needed?",
            "You need 3 fragments.",
            "A full unlock requires 3 fragments.",
        )
        self.assertEqual(result["verification_status"], "passed")
        self.assertEqual(result["risk_level"], "low")

    def test_casual_chat_is_not_misclassified_as_factual(self):
        result = audit_generated_answer(
            "That was a great pull!",
            "Haha, congrats! That's exciting.",
            None,
        )
        self.assertEqual(result["verification_status"], "not_applicable")
        self.assertEqual(result["risk_level"], "low")


    def test_conflicting_values_across_retrieved_sources_are_high_risk(self):
        evidence = (
            "SUBQUESTION 1: What is Epic pity?\nVERIFIED EVIDENCE:\n"
            "Hard pity Epic is 80 pulls.\n\n"
            "SUBQUESTION 2: Confirm Epic pity.\nVERIFIED EVIDENCE:\n"
            "Hard pity Epic is 90 pulls."
        )
        result = audit_generated_answer(
            "How many pulls for Epic pity?",
            "Epic pity is 90 pulls.",
            evidence,
        )
        self.assertEqual(result["verification_status"], "source_conflict")
        self.assertEqual(result["risk_level"], "high")
        self.assertTrue(result["source_conflicts"])

    def test_unrelated_numeric_facts_are_not_reported_as_conflicts(self):
        evidence = (
            "SUBQUESTION 1: What is Epic pity?\nVERIFIED EVIDENCE:\n"
            "Hard pity Epic is 80 pulls.\n\n"
            "SUBQUESTION 2: What does the reward cost?\nVERIFIED EVIDENCE:\n"
            "The reward costs 500 Coins."
        )
        result = audit_generated_answer(
            "How many pulls for Epic pity?",
            "Epic pity is 80 pulls.",
            evidence,
        )
        self.assertNotEqual(result["verification_status"], "source_conflict")
        self.assertEqual(result["source_conflicts"], [])


    def test_opposite_polarity_statements_across_sources_are_flagged(self):
        evidence = (
            "SUBQUESTION 1: Does the feature consume energy?\nVERIFIED EVIDENCE:\n"
            "The expedition consumes energy during every mission.\n\n"
            "SUBQUESTION 2: Confirm expedition energy rules.\nVERIFIED EVIDENCE:\n"
            "The expedition does not consume energy during every mission."
        )
        result = audit_generated_answer(
            "Does the expedition consume energy?",
            "The expedition consumes energy during every mission.",
            evidence,
        )
        self.assertEqual(result["verification_status"], "source_conflict")
        self.assertEqual(result["risk_level"], "high")
        self.assertTrue(result["semantic_conflicts"])

    def test_similar_statements_with_same_polarity_are_not_conflicts(self):
        evidence = (
            "SUBQUESTION 1: Does the feature consume energy?\nVERIFIED EVIDENCE:\n"
            "The expedition consumes energy during every mission.\n\n"
            "SUBQUESTION 2: Confirm expedition energy rules.\nVERIFIED EVIDENCE:\n"
            "The expedition consumes energy for each mission."
        )
        result = audit_generated_answer(
            "Does the expedition consume energy?",
            "The expedition consumes energy during every mission.",
            evidence,
        )
        self.assertEqual(result["semantic_conflicts"], [])


    def test_unsupported_explanatory_claim_is_flagged_for_review(self):
        result = audit_generated_answer(
            "How does the expedition work?",
            "The expedition consumes energy and grants bonus rewards. "
            "Players can permanently increase their account level by completing it.",
            "The expedition consumes energy during each mission. "
            "Completing missions grants bonus rewards.",
        )
        self.assertEqual(result["verification_status"], "partial_support")
        self.assertTrue(result["weakly_supported_claims"])
        self.assertIn("permanently increase", result["weakly_supported_claims"][0])

    def test_supported_explanatory_claims_are_not_flagged(self):
        result = audit_generated_answer(
            "How does the expedition work?",
            "The expedition consumes energy during each mission. "
            "Completing missions grants bonus rewards.",
            "The expedition consumes energy during each mission. "
            "Completing missions grants bonus rewards.",
        )
        self.assertEqual(result["weakly_supported_claims"], [])


    def test_vietnamese_claim_support_is_checked(self):
        result = audit_generated_answer(
            "Thám hiểm hoạt động như thế nào?",
            "Thám hiểm tiêu hao năng lượng trong mỗi nhiệm vụ. "
            "Người chơi được tăng vĩnh viễn cấp độ tài khoản sau nhiệm vụ.",
            "Thám hiểm tiêu hao năng lượng trong mỗi nhiệm vụ.",
        )
        self.assertEqual(result["verification_status"], "partial_support")
        self.assertTrue(any("tăng vĩnh viễn" in claim for claim in result["weakly_supported_claims"]))

    def test_source_metadata_reports_one_origin_not_fake_corroboration(self):
        evidence = (
            "[astrix:pull-system] Pull rules\nFacts: Epic pity is 80 pulls.\n"
            "Source: museum/config.py:PULL_CONFIG\n"
            "[SOURCE META] id=astrix:pull-system kind=game_rule authority=0.98 "
            "freshness=unknown updated=unknown group=astrix-config\n\n"
            "[astrix:rarity-tiers] Rarity\nFacts: Epic is a rarity.\n"
            "Source: museum/config.py:TIER_CONFIG\n"
            "[SOURCE META] id=astrix:rarity-tiers kind=game_rule authority=0.98 "
            "freshness=unknown updated=unknown group=astrix-config"
        )
        result = audit_generated_answer(
            "How many pulls for Epic pity?", "Epic pity is 80 pulls.", evidence
        )
        reliability = result["source_reliability"]
        self.assertEqual(reliability["source_count"], 2)
        self.assertEqual(reliability["independent_source_count"], 1)
        self.assertEqual(reliability["reliability_level"], "high")
        self.assertEqual(reliability["freshness"], "unknown")
        self.assertTrue(any("independent second-source" in reason for reason in result["risk_reasons"]))

    def test_distinct_provenance_groups_are_counted_independently(self):
        from museum.community_source_reliability import parse_evidence_reliability
        evidence = (
            "[SOURCE META] id=config kind=game_rule authority=0.98 "
            "freshness=unknown updated=unknown group=astrix-config\n"
            "[SOURCE META] id=guide kind=build_guide authority=0.62 "
            "freshness=unknown updated=unknown group=curated-guide-index"
        )
        result = parse_evidence_reliability(evidence)
        self.assertEqual(result["source_count"], 2)
        self.assertEqual(result["independent_source_count"], 2)
        self.assertEqual(result["reliability_level"], "medium")

    def test_stale_evidence_increases_review_risk(self):
        result = audit_generated_answer(
            "How does this build work?",
            "This build improves damage.",
            "[SOURCE META] id=old-guide kind=build_guide authority=0.62 "
            "freshness=stale updated=2024-01-01 group=curated-guide-index",
        )
        self.assertTrue(any("older than one year" in reason for reason in result["risk_reasons"]))
        self.assertGreaterEqual(result["risk_score"], 20)

    def test_absolute_claims_raise_review_signal(self):
        result = audit_generated_answer(
            "Is this always guaranteed?",
            "This is always guaranteed.",
            "This reward is usually available.",
        )
        self.assertGreater(result["risk_score"], 0)
        self.assertEqual(result["risk_level"], "low")
        self.assertTrue(any("absolute" in reason.lower() for reason in result["risk_reasons"]))


if __name__ == "__main__":
    unittest.main()
