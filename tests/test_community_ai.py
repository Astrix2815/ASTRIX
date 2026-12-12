"""Tests for the optional multilingual generative assistant."""
import unittest

from museum.community_ai import (
    CommunityAI,
    build_gemini_payload,
    build_system_instruction,
    detect_language,
    extract_gemini_text,
    extract_openai_text,
)


class LanguageDetectionTests(unittest.TestCase):
    def test_detects_all_supported_native_scripts(self):
        samples = {
            "vi": "Mình muốn hỏi thêm về ASTRIX",
            "ja": "このキャラクターについて教えて",
            "zh-CN": "请解释一下这个角色",
            "ko": "이 캐릭터에 대해 설명해 주세요",
            "hi": "कृपया इस किरदार के बारे में बताएं",
            "en": "Can you explain this character?",
        }
        for expected, text in samples.items():
            with self.subTest(language=expected):
                self.assertEqual(detect_language(text, "vi"), expected)

    def test_detects_unaccented_vietnamese_shorthand(self):
        self.assertEqual(
            detect_language("minh muon bt Firefly lam j, noi tai co gi?", "en"),
            "vi",
        )

    def test_english_overrides_vietnamese_ui_preference(self):
        self.assertEqual(detect_language("What does this do?", "vi"), "en")

    def test_short_ambiguous_message_uses_profile_fallback(self):
        self.assertEqual(detect_language("ok", "ja"), "ja")


class PromptAndPayloadTests(unittest.TestCase):
    def test_prompt_demands_native_language_and_grounded_game_facts(self):
        prompt = build_system_instruction(
            "vi",
            game="hsr",
            grounded_context="Astral Geode costs 1,800 Coins.",
        )
        self.assertIn("Vietnamese", prompt)
        self.assertIn("Do not draft in English and translate afterward", prompt)
        self.assertIn("1,800 Coins", prompt)
        self.assertIn("repository", prompt)

    def test_gemini_payload_preserves_turn_order_and_current_text(self):
        payload = build_gemini_payload(
            "còn cái đó thì sao?",
            "vi",
            history=[("How much is the Astral Geode?", "It costs 1,800 Coins.")],
            grounded_context="The verified price is 1,800 Coins.",
        )
        self.assertEqual(
            [turn["role"] for turn in payload["contents"]],
            ["user", "model", "user"],
        )
        self.assertIn("còn cái đó", payload["contents"][-1]["parts"][0]["text"])
        self.assertIn(
            "The verified price is 1,800 Coins.",
            payload["systemInstruction"]["parts"][0]["text"],
        )
        generation = payload["generationConfig"]
        self.assertEqual(generation["thinkingConfig"]["thinkingLevel"], "low")
        self.assertNotIn("temperature", generation)
        self.assertNotIn("topP", generation)

    def test_gemini_response_parser_ignores_thought_parts(self):
        response = {
            "candidates": [{
                "content": {
                    "parts": [
                        {"text": "private draft", "thought": True},
                        {"text": "Đây là câu trả lời."},
                    ]
                }
            }]
        }
        self.assertEqual(extract_gemini_text(response), "Đây là câu trả lời.")

    def test_openai_compatible_response_parser(self):
        response = {
            "choices": [{
                "message": {
                    "content": [
                        {"type": "text", "text": "Hello"},
                        {"type": "text", "text": "there"},
                    ]
                }
            }]
        }
        self.assertEqual(extract_openai_text(response), "Hello\nthere")


class ProviderConfigurationTests(unittest.TestCase):
    def test_provider_is_off_when_no_opt_in_configuration_exists(self):
        engine = CommunityAI(environ={})
        self.assertFalse(engine.enabled)
        self.assertEqual(engine.provider, "off")

    def test_gemini_requires_an_explicit_api_key(self):
        disabled = CommunityAI(environ={"ASTRIX_AI_PROVIDER": "gemini"})
        enabled = CommunityAI(environ={
            "ASTRIX_AI_PROVIDER": "gemini",
            "ASTRIX_GEMINI_API_KEY": "test-key",
        })
        self.assertFalse(disabled.enabled)
        self.assertTrue(enabled.enabled)
        self.assertEqual(enabled.model, "gemini-3.8-flash")

    def test_local_openai_compatible_endpoint_needs_no_api_key(self):
        engine = CommunityAI(environ={
            "ASTRIX_AI_PROVIDER": "ollama",
            "ASTRIX_AI_BASE_URL": "http://127.0.0.1:11434/v1",
            "ASTRIX_AI_MODEL": "qwen2.5:3b",
        })
        self.assertTrue(engine.enabled)
        self.assertEqual(
            engine._openai_url(),
            "http://127.0.0.1:11434/v1/chat/completions",
        )


if __name__ == "__main__":
    unittest.main()
