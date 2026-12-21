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

    def test_inactive_public_memory_write_stubs_are_not_registered(self):
        from pathlib import Path

        source = (Path(__file__).resolve().parents[1] / "museum" / "community.py").read_text(
            encoding="utf-8"
        )
        memory = source.split('@community.group(name="memory"', 1)[1].split(
            '@community.group(name="knowledge"', 1
        )[0]
        self.assertNotIn('@community_memory.command(name="remember")', memory)
        self.assertNotIn('@community_memory.command(name="update")', memory)
        self.assertNotIn("async def community_memory_remember", memory)
        self.assertNotIn("async def community_memory_update", memory)
        self.assertIn('@app_commands.command(name="memory"', source)
        self.assertIn("class PrivateMemoryModal", source)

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


    def test_community_role_memory_and_report_feedback_is_localized(self):
        from museum.i18n import ui_text

        phrases = (
            "Your feedback is already being saved. Please wait.",
            "{action} {role}",
            "Added: {role}",
            "Removed: {role}",
            "Use this button inside the server.",
            "The Explorer player role is missing. Ask an administrator to restore it.",
            "Removed Explorer. You can choose it again in the role channel at any time.",
            "Added Explorer and ASTRIX Newcomer.",
            "Added Explorer, but the ASTRIX Newcomer role is missing. Ask an administrator to restore it.",
            "I cannot manage these roles. Move the ASTRIX bot role above them and grant Manage Roles.",
            "Discord could not update your roles. Please try again.",
            "This role is missing. Ask an administrator to run the role panel setup again.",
            "Removed {role}",
            "Added {role}",
            "I cannot manage these roles. Move the ASTRIX bot role above the notification roles and grant Manage Roles.",
            "Discord could not update your roles. Please try again in a moment.",
            "This private memory form belongs to another user.",
            "Long-term memory is unavailable because persistent storage is not configured.",
            "Saved private memory #{memory_id}.",
            "Memory ID must be a number.",
            "Updated private memory #{memory_id}.",
            "That memory ID was not found in your account.",
            "Enter a memory ID or type all.",
            "Deleted {count} private memory entr(y/ies).",
            "Forgot private memory #{memory_id}.",
            "Enable long-term memory with /memory before saving or updating notes.",
            "The private memory operation failed. Please try again.",
            "Long-term memory enabled. Nothing is saved automatically; external AI sharing remains off.",
            "Long-term memory disabled. Your saved notes and provider-sharing consent were deleted; game progress was not changed.",
            "No saved AI memories found. Enable memory and use /memory → Remember a note first.",
            "External AI sharing is enabled for relevant saved notes.",
            "External AI sharing is off; saved notes will not be sent to an AI provider.",
            "Enable long-term memory first. Provider sharing is off by default.",
            "Reports must be started from a server. Open the report form from that server first.",
            "Your report #{report_id} was saved in this server's private report store.",
            "The moderator inbox is not configured as a private channel or cannot be reached. Your report remains saved; ask a server administrator to set a private report channel.",
            "Reports must be started from a server. Run the report command there first.",
            "I couldn't DM you. Enable server-member DMs and retry; private moderator data was not posted here.",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    translated = ui_text(locale, phrase)
                    self.assertNotEqual(translated, phrase)
                    self.assertTrue(translated.strip())

if __name__=="__main__":
    unittest.main()
