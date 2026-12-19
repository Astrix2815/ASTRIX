import unittest

from museum.build_i18n import build_text
from museum.arcade_discord import ArcadeSessionView
from museum.arcade_session import (
    _apply_reasoning_archetype,
    _minimum_cut,
    _weighted_causal_path,
    build_session,
    decrypt_cipher_signal,
    generate_cipher_encounter,
    generate_fracture_encounter,
    generate_paradox_encounter,
    generate_raid_encounter,
    resolve_raid_turn,
)


class ArcadeReasoningArchetypeTests(unittest.TestCase):
    def test_causal_intervention_removes_only_events_without_alternate_support(self):
        found = None
        for seed in range(300):
            encounter = _apply_reasoning_archetype(
                generate_paradox_encounter(seed, 0, "expert"),
                seed, 0, "expert",
            )
            if encounter.metadata.get("reasoning_archetype") == "causal_intervention":
                found = encounter
                break
        self.assertIsNotNone(found)
        metadata = found.metadata
        graph = metadata["graph"]
        source, target = metadata["intervention_edge"]
        delays = metadata.get("relay_delays", {})
        window = metadata.get("relay_window")
        before = {
            node for node in graph
            if node != source and _weighted_causal_path(graph, delays, source, node, max_cost=window)
        }
        reduced = {
            key: [value for value in values if (key, value) != (source, target)]
            for key, values in graph.items()
        }
        after = {
            node for node in graph
            if node != source and _weighted_causal_path(reduced, delays, source, node, max_cost=window)
        }
        self.assertEqual(sorted(before - after), metadata["intervention_affected"])
        self.assertEqual(found.answer, " ".join(metadata["intervention_affected"]))
        self.assertFalse(metadata["requires_explanation"])

    def test_minimum_cut_is_unique_and_disconnects_every_directed_route(self):
        found = None
        for seed in range(300):
            encounter = _apply_reasoning_archetype(
                generate_fracture_encounter(seed, 0, "expert"),
                seed, 0, "expert",
            )
            if encounter.metadata.get("reasoning_archetype") == "minimum_cut":
                found = encounter
                break
        self.assertIsNotNone(found)
        metadata = found.metadata
        edges = [
            (item["source"], item["target"], item["cost"])
            for item in metadata["minimum_cut_network"]
        ]
        result = _minimum_cut(edges, "S", "T")
        self.assertIsNotNone(result)
        self.assertEqual(result[0], metadata["minimum_cut_cost"])
        self.assertEqual([f"L{index + 1}" for index in result[1]], metadata["minimum_cut_edges"])
        removed = set(result[1])
        reachable = {"S"}
        pending = ["S"]
        while pending:
            node = pending.pop()
            for index, (left, right, _cost) in enumerate(edges):
                if index not in removed and left == node and right not in reachable:
                    reachable.add(right)
                    pending.append(right)
        self.assertNotIn("T", reachable)
        self.assertFalse(metadata["requires_explanation"])

    def test_known_plaintext_crib_and_checksum_match_the_generated_cipher(self):
        found = None
        for seed in range(300):
            encounter = _apply_reasoning_archetype(
                generate_cipher_encounter(seed, 0, "expert"),
                seed, 0, "expert",
            )
            if encounter.metadata.get("reasoning_archetype") == "known_plaintext_checksum":
                found = encounter
                break
        self.assertIsNotNone(found)
        metadata = found.metadata
        checksum = sum(
            (position + 1) * ord(char)
            for position, char in enumerate(metadata["plaintext"])
        ) % 997
        self.assertEqual(checksum, metadata["integrity_checksum"])
        self.assertEqual(
            decrypt_cipher_signal(
                metadata["ciphertext"], metadata["key"], metadata["caesar_shift"],
                metadata["key_offset"], metadata["rail_fence_rails"],
            ),
            metadata["plaintext"],
        )
        self.assertEqual(len(metadata["known_plaintext_crib"]), 4)
        self.assertEqual(len(metadata["known_ciphertext_crib"]), 4)

    def test_raid_interrupt_damage_carries_into_the_next_turn(self):
        encounter = generate_raid_encounter("carryover-test", 0, "expert")
        encounter.metadata["carryover_rule"] = "interrupt_stagger"
        encounter.metadata["carryover_damage"] = 12
        encounter.metadata["intents"] = ["CHARGE", "GUARD", "CHANNEL"]
        encounter.metadata["solution"] = {
            "CHARGE": "interrupt", "GUARD": "attack", "CHANNEL": "skill",
        }
        state = {
            "boss_hp": 120, "player_hp": 100, "energy": 3, "turn": 0,
            "coordinate_bonus": False, "pending_damage": 0, "log": [],
        }
        first = resolve_raid_turn(encounter, state, "interrupt")
        self.assertEqual(first["pending_damage"], 12)
        before = first["boss_hp"]
        second = resolve_raid_turn(encounter, first, "attack", targeted=True)
        self.assertEqual(second["pending_damage"], 0)
        self.assertLessEqual(second["boss_hp"], before - 12 - 40)

    def test_new_prompt_and_hint_copy_is_localized_in_all_eight_non_english_locales(self):
        cases = (
            ("paradox", generate_paradox_encounter, "ASTRAL PARADOX / CAUSAL INTERVENTION", "causal_intervention"),
            ("fracture", generate_fracture_encounter, "FRACTURE / MINIMUM-CUT ISOLATION", "minimum_cut"),
            ("cipher", generate_cipher_encounter, "KNOWN-PLAINTEXT CRIB:", "known_plaintext_checksum"),
            ("raid", generate_raid_encounter, "TURN-ORDER LINK:", "turn_order_carryover"),
        )
        locales = ("vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de")
        for game, generator, english_marker, archetype in cases:
            encounter = None
            for seed in range(300):
                candidate = _apply_reasoning_archetype(
                    generator(seed, 0, "expert"), seed, 0, "expert",
                )
                if candidate.metadata.get("reasoning_archetype") == archetype:
                    encounter = candidate
                    break
            self.assertIsNotNone(encounter, game)
            for locale in locales:
                translated_prompt = build_text(locale, encounter.prompt)
                self.assertNotIn(english_marker, translated_prompt, (game, locale))
                translated_hint = build_text(locale, encounter.observation_hint)
                self.assertNotEqual(translated_hint, encounter.observation_hint, (game, locale))

    def test_new_archetypes_have_compact_discord_controls_on_phone_and_pc(self):
        cases = (
            ("paradox", "memory", "causal_intervention", "Written Answer"),
            ("fracture", "expedition", "minimum_cut", "Written Diagnosis"),
            ("cipher", "cipher", "known_plaintext_checksum", "Key Lab"),
            ("raid", "raid", "turn_order_carryover", "Interrupt"),
        )
        for game, record_key, archetype, required_label in cases:
            session = build_session(game, "expert", f"archetype-ui-{game}")
            index = next(
                i for i, item in enumerate(session.encounters)
                if item.metadata.get("reasoning_archetype") == archetype
            )
            session.current_index = index
            session.correct_answers = index
            session.results = [True] * index
            for phone_mode in (False, True):
                view = ArcadeSessionView(
                    object(), 123, "en", record_key, session,
                    reward=30, reward_eligible=True, phone_mode=phone_mode,
                )
                labels = {getattr(item, "label", None) for item in view.children}
                self.assertIn(required_label, labels, (game, phone_mode))
                if archetype in {"causal_intervention", "minimum_cut"}:
                    self.assertFalse(
                        any(item.__class__.__name__ == "Select" for item in view.children),
                        (game, phone_mode),
                    )
                if archetype == "minimum_cut":
                    self.assertIn("Minimum cut", view._state_detail(session.current))
                    self.assertNotIn("Simulate", labels)
                if archetype == "known_plaintext_checksum":
                    self.assertIn("KNOWN-PLAINTEXT CRIB", session.current.prompt)
                    self.assertIn("Validate", labels)
                if archetype == "turn_order_carryover":
                    self.assertIn("TURN-ORDER LINK", session.current.prompt)
                    self.assertIn("Carry-over", view._state_detail(session.current))

    def test_expert_sessions_include_new_and_existing_reasoning_profiles(self):
        # Seed sweep: each advanced run starts with the familiar encounter,
        # then introduces at least one new reasoning archetype before it ends.
        for game in ("paradox", "fracture", "cipher", "raid"):
            for seed_index in range(32):
                seed = f"archetype-mix-{game}-{seed_index:03d}"
                session = build_session(game, "expert", seed)
                self.assertIsNone(session.encounters[0].metadata.get("reasoning_archetype"), game)
                self.assertTrue(
                    any(item.metadata.get("reasoning_archetype") for item in session.encounters),
                    (game, seed),
                )
                self.assertTrue(
                    any(not item.metadata.get("reasoning_archetype") for item in session.encounters),
                    (game, seed),
                )
                replay = build_session(game, "expert", seed)
                self.assertEqual(
                    [item.answer for item in session.encounters],
                    [item.answer for item in replay.encounters],
                )


if __name__ == "__main__":
    unittest.main()
