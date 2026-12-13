import unittest

from museum.community_answer_audit import audit_generated_answer


class CommunityAnswerAuditTests(unittest.TestCase):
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
