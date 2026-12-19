"""Regression tests for deterministic semantic answer validation."""
import unittest

from museum.arcade_session import build_session


class ArcadeSemanticAnswerTests(unittest.TestCase):
    def test_paradox_accepts_explicit_semantic_equivalents(self):
        session = build_session("paradox", "adept", "semantic-paradox")
        encounter = session.current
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
        from museum.arcade_session import normalize_semantic_answer
        self.assertEqual(normalize_semantic_answer("E‑01."), "e-01")
        self.assertEqual(normalize_semantic_answer("A—B"), "a-b")
        session = build_session("cipher", "initiate", "semantic-punctuation")
        self.assertTrue(session.submit(session.current.answer + ".")["correct"])

    def test_unlisted_near_miss_is_not_fuzzy_accepted(self):
        session = build_session("fracture", "adept", "semantic-near-miss")
        alias = session.current.metadata["semantic_answer_aliases"][0]
        wrong = alias[:-1] + "Z"
        self.assertFalse(session.submit(wrong)["correct"])
        self.assertEqual(session.current_index, 0)

    def test_answer_equivalence_groups_are_bounded_and_deduplicated(self):
        session = build_session("cipher", "initiate", "semantic-bounded")
        session.current.metadata["semantic_answer_aliases"] = ["Alias A"] * 200
        session.current.metadata["answer_equivalence_groups"] = [
            ["canonical concept", "another wording"]
        ]
        # Explicitly authored aliases are normalized and deduplicated; a large
        # metadata payload cannot create unbounded matching work.
        from museum.arcade_session import _semantic_answer_candidates
        candidates = _semantic_answer_candidates(session.current)
        self.assertEqual(candidates.count("alias a"), 1)
        self.assertIn("another wording", candidates)
        self.assertLessEqual(len(candidates), 96)

    def test_player_can_submit_an_explicit_equivalence_group_member(self):
        session = build_session("cipher", "initiate", "semantic-group")
        session.current.metadata["answer_equivalence_groups"] = [
            [session.current.answer, "the same decoded signal"]
        ]
        self.assertTrue(session.submit("the same decoded signal")["correct"])

    def test_cipher_accepts_explicit_decoded_message_forms(self):
        session = build_session("cipher", "adept", "semantic-cipher")
        encounter = session.current
        self.assertTrue(session.submit(encounter.metadata["semantic_answer_aliases"][0])["correct"])

    def test_raid_accepts_explicit_natural_language_victory_alias(self):
        session = build_session("raid", "adept", "semantic-raid")
        alias = session.current.metadata["semantic_answer_aliases"][0]
        self.assertTrue(session.submit(alias)["correct"])

    def test_cipher_localized_answer_labels_normalize_in_all_nine_locales(self):
        from museum.arcade_i18n import normalize_localized_arcade_answer
        session = build_session("cipher", "adept", "semantic-cipher-locales")
        answer = session.current.answer
        prefixes = {
            "en": "Decoded message:",
            "vi": "Bản giải mã:",
            "ja": "復号文：",
            "zh-CN": "解码内容：",
            "hi": "डिकोड किया गया संदेश:",
            "ko": "해독된 메시지:",
            "es": "Mensaje descifrado:",
            "fr": "Message déchiffré :",
            "de": "Entschlüsselte Nachricht:",
        }
        for locale, prefix in prefixes.items():
            with self.subTest(locale=locale):
                self.assertEqual(
                    normalize_localized_arcade_answer(locale, prefix + " " + answer),
                    answer,
                )

    def test_raid_localized_outcomes_normalize_in_all_nine_locales(self):
        from museum.arcade_i18n import normalize_localized_arcade_answer
        answers = {
            "en": "WARDEN DEFEATED",
            "vi": "WARDEN BỊ ĐÁNH BẠI",
            "ja": "ウォーデンを撃破",
            "zh-CN": "击败守卫者",
            "hi": "वार्डन को हराया",
            "ko": "워든 격파",
            "es": "GUARDIÁN DERROTADO",
            "fr": "GARDIEN VAINCU",
            "de": "WÄCHTER BESIEGT",
        }
        for locale, answer in answers.items():
            with self.subTest(locale=locale):
                self.assertEqual(
                    normalize_localized_arcade_answer(locale, answer),
                    "TACTICAL VICTORY",
                )


if __name__ == "__main__":
    unittest.main()
