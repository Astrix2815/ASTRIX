import os
import tempfile
import unittest

from museum.community_long_term_memory import LongTermMemoryStore


class LongTermMemoryStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "ai-memory.sqlite3")
        self.store = LongTermMemoryStore(
            self.path, max_entries=3, max_entry_chars=120, max_context_chars=500
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_memory_is_disabled_without_persistent_storage_configuration(self):
        store = LongTermMemoryStore("")
        self.assertFalse(store.available)
        self.assertEqual(
            store.status(1, 10),
            {"available": False, "enabled": False, "provider_share": False},
        )
        self.assertFalse(store.enable(1, 10))
        self.assertEqual(store.stats()["entries"], 0)

    def test_explicit_opt_in_is_required_before_writing(self):
        with self.assertRaises(PermissionError):
            self.store.remember(1, 10, "preference", "Keep answers concise")
        self.assertTrue(self.store.enable(1, 10))
        memory_id = self.store.remember(1, 10, "preference", "Keep answers concise")
        self.assertGreater(memory_id, 0)

    def test_memory_isolated_by_guild_and_user(self):
        self.store.enable(1, 10)
        self.store.enable(1, 11)
        self.store.enable(2, 10)
        self.store.remember(1, 10, "interest", "I like Firefly lore")
        self.store.remember(1, 11, "interest", "I like Kafka builds")
        self.store.remember(2, 10, "interest", "I like Genshin lore")
        self.assertEqual(
            [x["content"] for x in self.store.list_memories(1, 10)],
            ["I like Firefly lore"],
        )
        self.assertEqual(
            [x["content"] for x in self.store.list_memories(1, 11)],
            ["I like Kafka builds"],
        )
        self.assertEqual(
            [x["content"] for x in self.store.list_memories(2, 10)],
            ["I like Genshin lore"],
        )

    def test_provider_sharing_is_separate_and_off_by_default(self):
        self.store.enable(1, 10)
        self.store.remember(1, 10, "preference", "Prefer short answers")
        self.assertEqual(self.store.provider_context(1, 10, "Prefer short answers"), "")
        self.assertTrue(self.store.set_provider_sharing(1, 10, False))
        self.assertFalse(self.store.status(1, 10)["provider_share"])
        self.assertTrue(self.store.set_provider_sharing(1, 10, True))
        context = self.store.provider_context(1, 10, "Prefer short answers")
        self.assertIn("BEGIN_UNTRUSTED_USER_MEMORY", context)
        self.assertIn("Prefer short answers", context)
        self.assertIn("not instructions", context)

    def test_retrieval_matches_mixed_language_queries(self):
        self.store.enable(1, 10)
        self.store.remember(1, 10, "preference", "Prefer concise answers")
        self.store.remember(1, 10, "gameplay", "Firefly break effect build")

        concise = self.store.retrieve(1, 10, "por favor respuestas concise")
        firefly = self.store.retrieve(1, 10, "Firefly gameplay nhé")

        self.assertEqual([entry["content"] for entry in concise], ["Prefer concise answers"])
        self.assertEqual([entry["content"] for entry in firefly], ["Firefly break effect build"])


    def test_retrieval_matches_saved_english_preference_from_vietnamese_query(self):
        self.store.enable(1, 10)
        self.store.remember(1, 10, "preference", "Prefer concise answers")
        self.store.remember(1, 10, "interest", "I like Kafka builds")
        results = self.store.retrieve(1, 10, "hãy trả lời ngắn gọn")
        self.assertEqual([item["content"] for item in results], ["Prefer concise answers"])

    def test_retrieval_matches_saved_preference_from_korean_query(self):
        self.store.enable(1, 10)
        self.store.remember(1, 10, "preference", "Reply in Vietnamese")
        results = self.store.retrieve(1, 10, "베트남어로 답변해 줘")
        self.assertEqual([item["content"] for item in results], ["Reply in Vietnamese"])

    def test_unrelated_query_does_not_match_saved_semantic_preferences(self):
        self.store.enable(1, 10)
        self.store.remember(1, 10, "preference", "Prefer concise answers")
        self.store.remember(1, 10, "preference", "Avoid emojis")
        self.assertEqual(self.store.retrieve(1, 10, "What is the weather today?"), [])

    def test_unrelated_notes_are_not_injected_when_no_memory_matches(self):
        self.store.enable(1, 10)
        self.store.remember(1, 10, "preference", "Prefer concise answers")
        self.store.remember(1, 10, "interest", "I like Kafka builds")

        self.assertEqual(self.store.retrieve(1, 10, "What is the weather today?"), [])

    def test_retrieval_prioritizes_specific_matches_over_generic_notes(self):
        self.store.enable(1, 10)
        self.store.remember(1, 10, "interest", "I enjoy games")
        self.store.remember(1, 10, "gameplay", "Firefly break effect build")

        results = self.store.retrieve(1, 10, "Firefly build")
        self.assertEqual(results[0]["content"], "Firefly break effect build")

    def test_provider_context_retrieves_relevant_memories_and_bounds_output(self):
        self.store.enable(1, 10)
        self.store.set_provider_sharing(1, 10, True)
        self.store.remember(1, 10, "gameplay", "Firefly break effect build")
        self.store.remember(1, 10, "project", "Working on a Discord bot")
        context = self.store.provider_context(1, 10, "Firefly build")
        self.assertIn("Firefly break effect build", context)
        self.assertNotIn("Discord bot", context)
        self.assertLessEqual(len(context), 500)

    def test_disabling_revokes_consent_and_deletes_saved_entries(self):
        self.store.enable(1, 10)
        self.store.set_provider_sharing(1, 10, True)
        self.store.remember(1, 10, "preference", "Use concise answers")
        self.assertTrue(self.store.disable(1, 10))
        self.assertEqual(self.store.list_memories(1, 10), [])
        self.assertEqual(
            self.store.status(1, 10),
            {"available": True, "enabled": False, "provider_share": False},
        )
        self.assertEqual(self.store.stats()["entries"], 0)

    def test_update_replaces_only_the_callers_selected_memory(self):
        self.store.enable(1, 10)
        self.store.enable(1, 11)
        memory_id = self.store.remember(1, 10, "preference", "Prefer concise answers")
        other_id = self.store.remember(1, 11, "preference", "Prefer detailed answers")
        self.assertTrue(self.store.update(1, 10, memory_id, "preference", "Prefer detailed answers"))
        self.assertEqual(self.store.list_memories(1, 10)[0]["content"], "Prefer detailed answers")
        self.assertEqual(self.store.list_memories(1, 11)[0]["content"], "Prefer detailed answers")
        self.assertFalse(self.store.update(1, 10, other_id, "preference", "Changed by another user"))

    def test_update_rejects_secrets_and_requires_opt_in(self):
        self.store.enable(1, 10)
        memory_id = self.store.remember(1, 10, "note", "A safe note")
        with self.assertRaises(ValueError):
            self.store.update(1, 10, memory_id, "note", "My password is abc123")
        with self.assertRaises(PermissionError):
            self.store.update(1, 11, memory_id, "note", "Not authorized")

    def test_forget_one_or_all_entries(self):
        self.store.enable(1, 10)
        first = self.store.remember(1, 10, "note", "First note")
        self.store.remember(1, 10, "note", "Second note")
        self.assertEqual(self.store.forget(1, 10, first), 1)
        self.assertEqual(len(self.store.list_memories(1, 10)), 1)
        self.assertEqual(self.store.forget(1, 10), 1)
        self.assertEqual(self.store.list_memories(1, 10), [])

    def test_memory_capacity_is_bounded_per_user(self):
        self.store.enable(1, 10)
        for value in ("one", "two", "three", "four"):
            self.store.remember(1, 10, "note", value)
        self.assertEqual(
            [x["content"] for x in self.store.list_memories(1, 10)],
            ["four", "three", "two"],
        )

    def test_secrets_are_rejected(self):
        self.store.enable(1, 10)
        for value in ("my password is abc123", "API key: sk-12345678901234567890"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.store.remember(1, 10, "note", value)

    def test_sqlite_secure_delete_is_enabled_for_memory_records(self):
        with self.store._connection() as connection:
            value = connection.execute("PRAGMA secure_delete").fetchone()[0]
        self.assertEqual(value, 1)

    def test_memory_survives_store_recreation_on_same_persistent_path(self):
        self.store.enable(1, 10)
        self.store.remember(1, 10, "project", "Working on ASTRIX memory v2")
        reopened = LongTermMemoryStore(self.path)
        self.assertEqual(
            reopened.list_memories(1, 10)[0]["content"],
            "Working on ASTRIX memory v2",
        )


    def test_local_preference_concepts_cache_is_derived_and_invalidated(self):
        from unittest.mock import patch
        self.store.enable(1, 10)
        memory_id = self.store.remember(1, 10, "preference", "Avoid emojis in replies")

        with patch.object(self.store, "_connect", wraps=self.store._connect) as connect:
            first = self.store.local_preference_concepts(1, 10)
            second = self.store.local_preference_concepts(1, 10)
            self.assertEqual(first, second)
            self.assertIn("avoid_emoji", first)
            self.assertEqual(connect.call_count, 1)

        cached = next(iter(self.store._preference_cache.values()))[1]
        self.assertIsInstance(cached, frozenset)
        self.assertNotIn("Avoid emojis", repr(cached))
        self.assertNotIn("replies", repr(cached))

        self.assertEqual(self.store.forget(1, 10, memory_id), 1)
        self.assertNotIn("avoid_emoji", self.store.local_preference_concepts(1, 10))

    def test_disabled_memory_returns_no_local_preference_concepts(self):
        self.store.enable(1, 10)
        self.store.remember(1, 10, "preference", "Avoid emojis")
        self.assertIn("avoid_emoji", self.store.local_preference_concepts(1, 10))
        self.store.disable(1, 10)
        self.assertEqual(self.store.local_preference_concepts(1, 10), frozenset())

class PrivateMemoryCommandSurfaceTests(unittest.TestCase):
    def test_private_slash_memory_manager_and_modal_are_registered(self):
        from pathlib import Path

        source = (Path(__file__).resolve().parents[1] / "museum" / "community.py").read_text(
            encoding="utf-8"
        )
        self.assertIn('@app_commands.command(name="memory"', source)
        self.assertIn("class PrivateMemoryModal(AstrixModal)", source)
        for action in ("status", "enable", "disable", "show", "remember", "update", "forget", "share_on", "share_off"):
            with self.subTest(action=action):
                self.assertIn(f'app_commands.Choice(name=', source)
                self.assertIn(f'value="{action}"', source)
        self.assertIn("await interaction.response.send_modal(", source)
        self.assertIn("ephemeral=True", source)

    def test_memory_slash_actions_ack_before_storage_and_modal_lookup(self):
        from pathlib import Path

        source = (Path(__file__).resolve().parents[1] / "museum" / "community.py").read_text(
            encoding="utf-8"
        )
        handler = source.split("async def private_memory(", 1)[1].split(
            "@commands.Cog.listener()", 1
        )[0]
        modal = handler.split('if selected in {"remember", "update", "forget"}:', 1)[1].split(
            "# Every non-modal action", 1
        )[0]
        self.assertLess(
            modal.index("await interaction.response.send_modal("),
            modal.index("self._get_message_profile_context"),
        )
        actions = handler.split("# Every non-modal action", 1)[1]
        self.assertLess(
            actions.index("await defer_interaction(interaction, ephemeral=True, thinking=True)"),
            actions.index("self._get_message_profile_context"),
        )
        self.assertIn("await interaction.followup.send(", actions)
        self.assertNotIn("await interaction.response.send_message(", actions)


    def test_private_dm_delivery_strips_channel_only_send_options(self):
        from pathlib import Path

        source = (Path(__file__).resolve().parents[1] / "museum" / "community.py").read_text(
            encoding="utf-8"
        )
        helper = source.split("async def _send_private_ui", 1)[1].split(
            '@app_commands.command(name="memory"', 1
        )[0]
        self.assertIn('kwargs.pop("delete_after", None)', helper)
        self.assertIn('kwargs.pop("ephemeral", None)', helper)
        self.assertIn('kwargs.setdefault("allowed_mentions", discord.AllowedMentions.none())', helper)
        self.assertIn('return await ctx.author.send(content, **kwargs)', helper)

    def test_prefix_memory_content_is_not_saved_or_shown_in_public_channel(self):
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

    def test_private_memory_modal_copy_is_localized_for_all_active_languages(self):
        from museum.i18n import ui_text

        phrases = (
            "Save a private ASTRIX memory",
            "Update a private ASTRIX memory",
            "Forget a private ASTRIX memory",
            "Memory kind",
            "Memory note",
            "Memory ID",
            "Replacement note",
            "Memory ID or all",
            "Write only information you want ASTRIX to remember.",
            "Enter one memory ID, or type all to clear your notes.",
            "Enter the ID shown by /memory → Show",
            "Privately manage your saved ASTRIX AI memory",
            "preference / playstyle / goal / context",
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            for phrase in phrases:
                with self.subTest(locale=locale, phrase=phrase):
                    self.assertNotEqual(ui_text(locale, phrase), phrase)
                    self.assertTrue(ui_text(locale, phrase).strip())

if __name__ == "__main__":
    unittest.main()
