"""Regression tests for deterministic semantic answer validation."""
import unittest

from museum.arcade_session import build_session


class ArcadeSemanticAnswerTests(unittest.TestCase):
    def test_paradox_accepts_explicit_semantic_equivalents(self):
        session = build_session("paradox", "adept", "semantic-paradox")
        encounter = session.current
        false_pair = encounter.metadata["false_pair"] if "false_pair" in encounter.metadata else None
        # The generator's authored equivalences are accepted without a model call.
        alias = encounter.metadata["semantic_answer_aliases"][0]
        self.assertTrue(session.submit(alias)["correct"])

    def test_fracture_accepts_semantic_alias_and_validates_its_explanation(self):
        session = build_session("fracture", "adept", "semantic-fracture")
        encounter = session.current
        alias = encounter.metadata["semantic_answer_aliases"][0]
        explanation = encounter.explanation.replace(encounter.answer, alias, 1)
        result = session.submit(alias + "\n" + explanation, require_explanation=True)
        self.assertTrue(result["correct"], result)

    def test_fracture_semantic_alias_does_not_bypass_required_evidence(self):
        session = build_session("fracture", "adept", "semantic-fracture-evidence")
        alias = session.current.metadata["semantic_answer_aliases"][0]
        result = session.submit(alias + "\nIt is the one that looks unsafe.", require_explanation=True)
        self.assertFalse(result["correct"])
        self.assertEqual(session.current_index, 0)

    def test_punctuation_and_unicode_dash_variants_are_harmless(self):
        session = build_session("cipher", "initiate", "semantic-punctuation")
        answer = session.current.answer
        # Cipher plaintexts may contain hyphens; only Unicode dash presentation
        # variants and terminal punctuation are normalized.
        variant = answer.replace("-", "—") + "."
        self.assertTrue(session.submit(variant)["correct"])

    def test_unlisted_near_miss_is_not_fuzzy_accepted(self):
        session = build_session("fracture", "adept", "semantic-near-miss")
        alias = session.current.metadata["semantic_answer_aliases"][0]
        wrong = alias[:-1] + "Z"
        self.assertFalse(session.submit(wrong)["correct"])
        self.assertEqual(session.current_index, 0)

    def test_answer_equivalence_groups_are_bounded_and_deduplicated(self):
        session = build_session("cipher", "initiate", "semantic-bounded")
        session.current.metadata["semantic_answer_aliases"] = ["Alias A"] * 200
        # Explicitly authored aliases are normalized and deduplicated; a large
        # metadata payload cannot create unbounded matching work.
        from museum.arcade_session import _semantic_answer_candidates
        candidates = _semantic_answer_candidates(session.current)
        self.assertEqual(candidates.count("alias a"), 1)
        self.assertLessEqual(len(candidates), 96)


if __name__ == "__main__":
    unittest.main()
