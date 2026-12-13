"""Regression tests for the offline multilingual assistant normalizer."""
import unittest

from museum.community_nlu import detect_language, normalize_message


class CommunityNLUTests(unittest.TestCase):
    def test_normalization_reuses_precompiled_alias_patterns(self):
        from museum.community_nlu import _compile_alias_pattern, normalize_message
        normalize_message("ko dc, minh muon xem index", "vi")
        first = _compile_alias_pattern.cache_info().misses
        normalize_message("ko dc, minh muon xem unlock", "vi")
        second = _compile_alias_pattern.cache_info().misses
        self.assertEqual(second, first)

    def test_english_normalization_preserves_numeric_counts(self):
        for message in ("a pull 2 coins", "open 2 geodes", "I have 2 characters"):
            with self.subTest(message=message):
                self.assertIn("2", normalize_message(message, "en"))

    def test_numeric_token_is_not_rewritten_as_english_shorthand(self):
        self.assertEqual(normalize_message("2", "en"), "2")

    def test_language_detection_handles_supported_languages(self):
        samples = {
            "vi": "mình muốn hỏi về nhân vật này",
            "en": "Could you explain this character?",
            "ja": "キャラクターについて教えて",
            "zh-CN": "请介绍这个角色",
            "ko": "이 캐릭터를 설명해 주세요",
            "hi": "इस किरदार के बारे में बताइए",
        }
        for expected, phrase in samples.items():
            with self.subTest(language=expected):
                self.assertEqual(detect_language(phrase), expected)

    def test_language_detection_uses_fallback_for_ambiguous_short_text(self):
        self.assertEqual(detect_language("12345", fallback="vi"), "vi")

    def test_language_detection_recognizes_vietnamese_teencode_mixed_with_game_names(self):
        self.assertEqual(detect_language("furina co manh ko?"), "vi")
        self.assertEqual(detect_language("Firefly lam j, noi tai ntn?"), "vi")

    def test_language_detection_keeps_english_when_game_names_are_present(self):
        self.assertEqual(detect_language("pls explain Firefli passive"), "en")

    def test_language_detection_recognizes_all_nine_supported_locales(self):
        samples = {
            "en": "Can you explain this character?",
            "vi": "mình muốn hỏi về nhân vật này",
            "ja": "キャラクターについて教えて",
            "zh-CN": "请介绍这个角色",
            "ko": "이 캐릭터를 설명해 주세요",
            "hi": "इस किरदार के बारे में बताइए",
            "es": "Quiero hablar de este personaje",
            "fr": "Je veux parler de ce personnage",
            "de": "Ich möchte über diesen Charakter sprechen",
        }
        for expected, phrase in samples.items():
            with self.subTest(language=expected):
                self.assertEqual(detect_language(phrase), expected)

    def test_new_locale_shorthand_expands_without_losing_game_terms(self):
        samples = {
            "es": ("q xq", "que", "por qué"),
            "fr": ("jsp", "je ne sais pas", "je ne sais pas"),
            "de": ("kp", "kein plan", "kein plan"),
        }
        for language, (phrase, first, second) in samples.items():
            with self.subTest(language=language):
                value = normalize_message(f"{phrase} Firefly", language)
                self.assertIn("firefly", value)
                self.assertIn(first, value)
                self.assertIn(second, value)

    def test_vietnamese_teencode_and_unaccented_text_keep_game_terms(self):
        value = normalize_message("crack la lam j v, ko hieu", "vi")
        self.assertIn("crack", value)
        self.assertIn("what can you do", value)
        self.assertIn("khong", value)

    def test_vietnamese_accented_and_unaccented_feature_phrases(self):
        accented = normalize_message("Mình muốn xem bộ sưu tập", "vi")
        unaccented = normalize_message("minh muon xem bo suu tap", "vi")
        self.assertIn("collection", accented)
        self.assertIn("collection", unaccented)

    def test_vietnamese_normalization_uses_one_nonduplicated_token_stream(self):
        value = normalize_message(
            "Astral Geode giá bao nhiêu và pity hoạt động thế nào?", "vi"
        )
        self.assertEqual(value.count("astral"), 1)
        self.assertIn("price", value)
        self.assertIn("pity", value)

    def test_english_slang_and_typos_are_normalized(self):
        value = normalize_message("wut does crack do rn? plz help", "en")
        self.assertIn("what", value)
        self.assertIn("crack", value)
        self.assertIn("right now", value)
        self.assertIn("please", value)
        self.assertIn("help", value)

    def test_japanese_feature_words_are_recognized_without_transliteration(self):
        value = normalize_message("ガチャのやり方を教えて", "ja")
        self.assertIn("ガチャ", value)
        self.assertIn("pull", value)

    def test_simplified_chinese_feature_words_are_recognized(self):
        value = normalize_message("抽卡怎么用", "zh-CN")
        self.assertIn("抽卡", value)
        self.assertIn("pull", value)

    def test_korean_feature_words_are_recognized(self):
        value = normalize_message("캐릭터 뽑기", "ko")
        self.assertIn("캐릭터", value)
        self.assertIn("character", value)
        self.assertIn("pull", value)

    def test_hindi_feature_words_are_recognized(self):
        value = normalize_message("नमस्ते मदद", "hi")
        self.assertIn("hello", value)
        self.assertIn("help", value)

    def test_mentions_and_urls_do_not_pollute_intent_text(self):
        value = normalize_message("<@123456> how do I use crack https://example.com", "en")
        self.assertNotIn("<@123456>", value)
        self.assertIn("URL", value)
        self.assertIn("crack", value)

    def test_native_price_and_probability_phrases_normalize_in_all_supported_languages(self):
        samples = {
            "en": ("Astral Geode price probability", ("price", "probability")),
            "vi": ("Astral Geode giá bao nhiêu, tỉ lệ thế nào", ("price", "rate")),
            "ja": ("Astral Geode の値段はいくら？確率は？", ("price", "how much", "probability")),
            "zh-CN": ("Astral Geode 多少钱？概率是多少？", ("how much", "probability")),
            "ko": ("Astral Geode 가격이 얼마야? 확률은?", ("price", "how much", "probability")),
            "hi": ("Astral Geode की कीमत कितनी है? संभावना क्या है?", ("price", "how much", "probability")),
            "es": ("¿Cuánto cuesta Astral Geode? ¿Cuál es la probabilidad?", ("how much", "cost", "probability")),
            "fr": ("Combien coûte Astral Geode ? Quelle est la probabilité ?", ("how much", "cost", "probability")),
            "de": ("Was kostet Astral Geode? Wie hoch ist die Wahrscheinlichkeit?", ("cost", "probability")),
        }
        for language, (phrase, expected) in samples.items():
            with self.subTest(language=language):
                normalized = normalize_message(phrase, language)
                for token in expected:
                    self.assertIn(token, normalized)


if __name__ == "__main__":
    unittest.main()
