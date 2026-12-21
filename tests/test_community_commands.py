"""Tests for runtime-derived command help retrieval."""
import unittest
from museum.config import GEODE_STONES
from types import SimpleNamespace
from museum.community_commands import answer_command_question,build_command_catalog

def fake_command(name,*,help_text="",signature="",aliases=(),hidden=False,parent=None):
    return SimpleNamespace(qualified_name=name,help=help_text,brief="",signature=signature,
                           aliases=aliases,hidden=hidden,parent=parent,cog_name="Museum")

class CommunityCommandKnowledgeTests(unittest.TestCase):
    def setUp(self):
        self.catalog=(
          {"name":"timezone set","aliases":"tz","signature":"<Area/City>","description":"Set your personal timezone."},
          {"name":"timezone clear","aliases":"","signature":"","description":"Return to the server timezone."},
          {"name":"unlock","aliases":"collection","signature":"","description":"Browse your personal collection."},
          {"name":"crack","aliases":"","signature":"","description":"Open the Geode cracking interface."},
        )
    def test_explicit_command_question_returns_exact_registered_usage(self):
        answer=answer_command_question("How do I use a timezone set?",self.catalog,"en")
        self.assertIn("`a timezone set <Area/City>`",answer)
        self.assertIn("Set your personal timezone",answer)
    def test_vietnamese_command_question_is_localized(self):
        answer=answer_command_question("cú pháp lệnh timezone set là gì?",self.catalog,"vi")
        self.assertIn("Lệnh",answer); self.assertIn("Cú pháp",answer)
        self.assertIn("`a timezone set <Area/City>`",answer)
    def test_all_supported_languages_can_trigger_command_lookup(self):
        samples={"en":"How do I use a unlock?","vi":"cách dùng lệnh unlock","ja":"unlock コマンドの使い方",
                 "zh-CN":"unlock 命令怎么用","ko":"unlock 명령어 사용법","hi":"unlock कमांड का उपयोग",
                 "es":"cómo usar el comando unlock","fr":"comment utiliser la commande unlock",
                 "de":"wie benutze ich den Befehl unlock"}
        for language,question in samples.items():
            with self.subTest(language=language):
                answer=answer_command_question(question,self.catalog,language)
                self.assertIsNotNone(answer); self.assertIn("`a unlock`",answer)
    def test_hidden_commands_and_hidden_parent_groups_are_not_indexed(self):
        hidden_group=fake_command("admin",hidden=True)
        hidden_child=fake_command("admin wipe",parent=hidden_group)
        public=fake_command("unlock",help_text="Browse your collection.")
        bot=SimpleNamespace(walk_commands=lambda:iter((hidden_group,hidden_child,public)))
        self.assertEqual({x["name"] for x in build_command_catalog(bot)},{"unlock"})
    def test_non_command_questions_do_not_get_hijacked(self):
        self.assertIsNone(answer_command_question("What does the Astral Geode do?",self.catalog,"en"))
        self.assertIsNone(answer_command_question("Thanks, that helped!",self.catalog,"en"))
        self.assertIsNone(answer_command_question("Can you give me a build for Kafka?",self.catalog,"en"))
    def test_actual_prefix_is_detected_without_command_wording(self):
        answer=answer_command_question("a timezone set Asia/Ho_Chi_Minh",self.catalog,"en")
        self.assertIn("`a timezone set <Area/City>`",answer)
    def test_unknown_command_does_not_invent_a_usage(self):
        self.assertIsNone(answer_command_question("How do I use a command called starjump?",self.catalog,"en"))
    def test_command_docs_are_used_by_the_conversation_router(self):
        from collections import deque
        from museum.community import LocalContextAssistant
        answer=LocalContextAssistant._conversation_reply(
            "How do I use a timezone set?",None,deque(),"en",(),self.catalog
        )
        self.assertIn("`a timezone set <Area/City>`",answer)
        self.assertIn("Set your personal timezone",answer)

    def test_ordinary_gameplay_question_keeps_the_knowledge_router(self):
        from collections import deque
        from museum.community import LocalContextAssistant
        answer=LocalContextAssistant._conversation_reply(
            "What does the Astral Geode do?",None,deque(),"en",(),self.catalog
        )
        self.assertIn(f"{GEODE_STONES['astral']['cost']:,} Coins",answer)
        self.assertIn("60%",answer)

class CommunityPrivacySurfaceTests(unittest.TestCase):
    def test_knowledge_review_commands_send_private_feedback(self):
        from pathlib import Path

        source = (Path(__file__).resolve().parents[1] / "museum" / "community.py").read_text(
            encoding="utf-8"
        )
        block = source.split('@community.group(name="knowledge"', 1)[1].split(
            "@commands.Cog.listener()", 1
        )[0]
        self.assertIn("await self._send_private_ui(", block)
        self.assertNotIn("await self._send_ui(", block)
        self.assertIn("@commands.has_guild_permissions(manage_guild=True)", block)

    def test_personal_memory_status_and_saved_notes_use_private_delivery(self):
        from pathlib import Path

        source = (Path(__file__).resolve().parents[1] / "museum" / "community.py").read_text(
            encoding="utf-8"
        )
        block = source.split('@community.group(name="memory"', 1)[1].split(
            '@community.group(name="knowledge"', 1
        )[0]
        self.assertIn("await self._send_private_ui(", block)
        self.assertNotIn("await self._send_ui(", block)


if __name__=="__main__":
    unittest.main()
