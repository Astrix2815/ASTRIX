import unittest
from museum.community_verification import verify_grounded_answer

class GroundedAnswerVerificationTests(unittest.TestCase):
    def test_supported_numbers_pass(self):
        result = verify_grounded_answer(
            "The chance is 45% and the cost is 1,800 Coins.",
            "Astral Geode costs 1,800 Coins and has a 45% full unlock chance.",
        )
        self.assertTrue(result.ok)
        self.assertEqual(len(result.checked_claims), 2)

    def test_unsupported_number_fails(self):
        result = verify_grounded_answer(
            "The chance is 99% and the cost is 1,800 Coins.",
            "Astral Geode costs 1,800 Coins and has a 45% full unlock chance.",
        )
        self.assertFalse(result.ok)
        self.assertEqual(result.unsupported_claims, ("99%",))

    def test_unsupported_inline_command_fails(self):
        draft = "Run " + chr(96) + "a wipe" + chr(96) + " to reset the account."
        evidence = "Use " + chr(96) + "a profile" + chr(96) + " to open the Curator dashboard."
        result = verify_grounded_answer(draft, evidence)
        self.assertFalse(result.ok)
        self.assertIn("a wipe", result.unsupported_claims)

    def test_regular_prose_is_not_misread_as_a_command(self):
        result = verify_grounded_answer(
            "A profile can show your collection.",
            "The profile shows your collection.",
        )
        self.assertTrue(result.ok)

    def test_non_numeric_explanation_passes(self):
        self.assertTrue(verify_grounded_answer(
            "The two options have different trade-offs.",
            "Astral Geode has a 45% full unlock chance.",
        ).ok)

    def test_missing_evidence_fails(self):
        self.assertFalse(verify_grounded_answer("It costs 100 Coins.", None).ok)

    def test_unsupported_plain_language_command_fails(self):
        result = verify_grounded_answer(
            "Use a wipe to reset the account.",
            "Use a profile command to open the Curator dashboard.",
        )
        self.assertFalse(result.ok)
        self.assertIn("a wipe", result.unsupported_claims)

    def test_supported_plain_language_command_passes(self):
        result = verify_grounded_answer(
            "Use a profile to open the Curator dashboard.",
            "Use a profile to open the Curator dashboard.",
        )
        self.assertTrue(result.ok)



    def test_normal_english_prose_is_not_misread_as_a_plain_language_command(self):
        result = verify_grounded_answer(
            "Try a different approach to understand the mechanics.",
            "Use a profile command to open the Curator dashboard.",
        )
        self.assertTrue(result.ok)



if __name__ == "__main__":
    unittest.main()
