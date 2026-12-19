"""Tests for the Discord-independent ASTRAL ARCADE session engine."""
import asyncio
import unittest
import inspect
import re
from dataclasses import replace
from types import SimpleNamespace

import discord

from museum.arcade_session import (
    DIFFICULTY_ENCOUNTERS,
    QUESTION_TYPE_CATALOG,
    GAME_QUESTION_TYPES,
    question_taxonomy,
    ArcadeSession,
    ARCADE_GENERATOR_VERSION,
    ARCADE_ANSWER_CONTRACT_VERSION,
    Encounter,
    build_session,
    encounter_count,
    generate_fracture_encounter,
    generate_paradox_encounter,
    generate_cipher_encounter,
    generate_raid_encounter,
    decrypt_cipher_signal,
    resolve_raid_turn,
    normalize_difficulty,
    question_fingerprint,
    legacy_question_fingerprint,
    question_space_estimate,
    _contains_required_evidence,
    _weighted_causal_path,
    _paradox_certificate_path,
    _rail_fence_encrypt,
    _rail_fence_decrypt,
    _select_structurally_novel_candidate,
)
from museum.arcade_discord import ArcadeAnswerModal, ArcadeSessionView
from museum.build_i18n import build_text
from museum.i18n import ui_text
from museum.arcade_i18n import (
    arcade_action_guide, arcade_button_label, arcade_hint_label,
    localize_arcade_text, normalize_localized_arcade_answer, localize_arcade_prompt,
    question_type_guide, question_type_summary,
)


def _valid_submission(encounter):
    """Produce a deterministic answer that satisfies the encounter's own rubric."""
    metadata = encounter.metadata
    first_line = metadata.get("required_first_line") or encounter.answer
    if not metadata.get("requires_explanation"):
        return first_line

    minimum = int(metadata.get("minimum_explanation_words", 4))
    tier_rank = int(metadata.get("tier_rank", 0))
    certificate = ""

    if encounter.game == "paradox":
        path = metadata.get("proof_path", ())
        body = (
            "The verified archive establishes the opposite causal direction through "
            + " ".join(path)
            + ". Each adjacent record supports the next event in the chain."
        )
        body += " " + " ".join(["reasoning"] * max(0, minimum - len(body.split()) + 2))
        if tier_rank >= 5:
            certificate = "PATH: " + " > ".join(path)

    elif encounter.game == "fracture":
        load, effective_load, global_limit, bus_cap = metadata["required_evidence"][:4]
        threshold = min(int(global_limit), int(bus_cap))
        surcharge = int(effective_load) - int(load)
        body = (
            f"The raw load {load} receives a phase surcharge of {surcharge}, producing "
            f"effective load {effective_load}. The governing threshold is {threshold}; "
            f"the global reactor limit is {global_limit} and the local bus cap is {bus_cap}. "
            "Every other link remains at or below both limits, so this is the sole overload."
        )
        if metadata.get("task_form") == "governing_limit":
            body = (
                f"OPTION {metadata['governing_option']} identifies the "
                f"{metadata['governing_name']} as binding. " + body
            )
        elif metadata.get("task_form") == "boundary_link_scan":
            boundary = metadata["boundary_letter"]
            overloaded = chr(65 + metadata["overloaded_index"])
            body = (
                f"LINK {overloaded} IS OVERLOADED. "
                f"LINK {boundary} IS AT THE LIMIT. Equality with the reactor limit is safe. "
                + body
            )
        body += " " + " ".join(["therefore"] * max(0, minimum - len(body.split()) + 2))
        if tier_rank >= 5:
            audit = "AUDIT: " + "; ".join(
                f"{label}={value}/{metadata['proof_limits'][label]}"
                for label, value in sorted(metadata["proof_loads"].items())
            )
            certificate = audit + "\nOVERLOAD: " + first_line.split()[1]

    elif encounter.game == "cipher":
        key, shift = metadata["key"], metadata["caesar_shift"]
        body = (
            f"The recovered key {key} starts at alignment position {int(metadata.get('key_offset', 0)) + 1}, "
            f"reverses the Vigenere layer, then Caesar shift {shift} produces intermediate text "
            f"{metadata['intermediate']} and plaintext {metadata['plaintext']}."
        )
        body += " " + " ".join(["derivation"] * max(0, minimum - len(body.split()) + 2))
        if tier_rank >= 5:
            certificate = (
                f"DECRYPTION: KEY={key}; SHIFT={shift}; KEY_OFFSET={int(metadata.get('key_offset', 0)) + 1}; "
                f"INTERMEDIATE={metadata['intermediate']}; PLAINTEXT={metadata['plaintext']}"
            )
    else:
        return first_line

    return first_line + "\n" + body + (("\n" + certificate) if certificate else "")




class ArcadeAntiRepeatAndWrittenAnswerTests(unittest.TestCase):
    def test_fracture_telemetry_migration_preserves_anti_repeat_fingerprints(self):
        current = generate_fracture_encounter("fingerprint-legacy-bridge", 0, "nightmare")
        legacy_prompt, count = re.subn(
            r"(?m)^ACTIVE LINK TELEMETRY[^\n]*\n"
            r"(?:^LINK [A-Z] → [A-Z] · LOAD \d+ / BUS CAP \d+(?: · PHASE [A-C])?\n)+\n?",
            "",
            current.prompt,
        )
        self.assertEqual(count, 1)
        legacy_prompt = legacy_prompt.replace(
            "Every row includes a separate local capacity reading.",
            "Each link also displays its own BUS CAP.",
        )
        legacy = replace(current, prompt=legacy_prompt)

        self.assertEqual(
            legacy_question_fingerprint(current),
            legacy_question_fingerprint(legacy),
        )
        self.assertEqual(
            question_fingerprint(current),
            question_fingerprint(legacy),
        )

    def test_numeric_proof_evidence_requires_a_whole_number_token(self):
        self.assertTrue(_contains_required_evidence("the observed load is 7 units", "7"))
        self.assertFalse(_contains_required_evidence("the observed load is 17 units", "7"))
        self.assertFalse(_contains_required_evidence("the observed load is 70 units", "7"))
        self.assertTrue(_contains_required_evidence("reverse Caesar shift -3 after the key", "-3"))
        self.assertFalse(_contains_required_evidence("reverse Caesar shift 13 after the key", "-3"))

    def test_session_checkpoint_round_trips_all_generated_games(self):
        for game in ("paradox", "fracture", "cipher", "raid"):
            with self.subTest(game=game):
                session = build_session(game, "impossible", f"checkpoint-{game}")
                current = session.current
                session.attempts = 3
                session.wrong_answers = 1
                session.correct_answers = 2
                session.current_index = 2
                session.hint_usage = {0: ["observation", "reasoning"], 1: ["guidance"]}
                session.action_count = 7
                restored = ArcadeSession.from_checkpoint(session.to_checkpoint())
                self.assertEqual(restored.game, session.game)
                self.assertEqual(restored.difficulty, session.difficulty)
                self.assertEqual(restored.progress, session.progress)
                self.assertEqual(restored.summary(), session.summary())
                self.assertEqual(restored.current.prompt, session.current.prompt)
                self.assertEqual(restored.current.answer, session.current.answer)

    def test_structural_candidate_selection_is_soft_and_deterministic(self):
        # Candidate tuple shape mirrors build_session's bounded candidate pool.
        first = ("used-profile", 2, "first", "profile-a", "sig-a", {"q1"})
        second = ("fresh-profile", 5, "second", "profile-b", "sig-b", {"q2"})
        third = ("used-profile", 7, "third", "profile-c", "sig-c", {"q3"})

        selected = _select_structurally_novel_candidate(
            [first, second, third],
            {"used-profile": 3},
        )
        self.assertIs(selected, second)
        # If all profiles have equal usage, earliest deterministic attempt wins.
        self.assertIs(
            _select_structurally_novel_candidate([third, second], {}),
            second,
        )
        # Existing/saved-question validity remains a separate gate in build_session.
        for game in ("paradox", "fracture", "cipher", "raid"):
            with self.subTest(game=game):
                left = build_session(game, "initiate", f"soft-structural-{game}")
                right = build_session(game, "initiate", f"soft-structural-{game}")
                left_fingerprints = [question_fingerprint(item) for item in left.encounters]
                right_fingerprints = [question_fingerprint(item) for item in right.encounters]
                self.assertEqual(len(left.encounters), encounter_count("initiate"))
                self.assertEqual(left_fingerprints, right_fingerprints)
                self.assertEqual(len(left_fingerprints), len(set(left_fingerprints)))

    def test_saved_question_fingerprints_force_new_questions_for_every_game(self):
        for game in ("paradox", "fracture", "cipher", "raid"):
            with self.subTest(game=game):
                first = build_session(game, "initiate", f"repeat-check-{game}")
                seen = [question_fingerprint(item) for item in first.encounters]
                second = build_session(
                    game, "initiate", f"repeat-check-{game}",
                    seen_fingerprints=seen,
                )
                second_fingerprints = {
                    question_fingerprint(item) for item in second.encounters
                }
                self.assertFalse(set(seen) & second_fingerprints)

    def test_question_fingerprint_includes_choice_set_but_legacy_hash_remains_stable(self):
        encounter = generate_fracture_encounter("fingerprint-choice-set", 0, "initiate")
        changed_choices = replace(
            encounter,
            options=(*encounter.options[:-1], encounter.options[-1] + " · ALT"),
        )

        self.assertEqual(
            legacy_question_fingerprint(encounter),
            legacy_question_fingerprint(changed_choices),
        )
        self.assertNotEqual(
            question_fingerprint(encounter),
            question_fingerprint(changed_choices),
        )

    def test_legacy_saved_fingerprints_still_block_repeated_questions(self):
        first = build_session("fracture", "initiate", "legacy-repeat-history")
        old_history = [legacy_question_fingerprint(first.encounters[0])]

        resumed = build_session(
            "fracture", "initiate", "legacy-repeat-history",
            seen_fingerprints=old_history,
        )

        self.assertNotEqual(
            legacy_question_fingerprint(first.encounters[0]),
            legacy_question_fingerprint(resumed.encounters[0]),
        )

    def test_vietnamese_proof_budget_counts_space_delimited_syllables(self):
        def make_session():
            session = build_session("raid", "initiate", "vietnamese-proof-units")
            updated = []
            for encounter in session.encounters:
                metadata = dict(encounter.metadata)
                metadata.update({
                    "requires_explanation": True,
                    "minimum_explanation_words": 4,
                    "max_explanation_words": 6,
                })
                updated.append(replace(
                    encounter,
                    answer="KEY",
                    options=("KEY", "ALPHA", "BETA"),
                    metadata=metadata,
                ))
            session.encounters = tuple(updated)
            return session

        too_short = make_session().submit(
            "KEY\nđây là lời", require_explanation=True, proof_locale="vi",
        )
        minimum = make_session().submit(
            "KEY\nđây là lời giải", require_explanation=True, proof_locale="vi",
        )
        maximum = make_session().submit(
            "KEY\nđây là lời giải thích ngắn", require_explanation=True, proof_locale="vi",
        )
        too_long = make_session().submit(
            "KEY\nđây là lời giải thích ngắn thêm", require_explanation=True, proof_locale="vi",
        )

        self.assertFalse(too_short["correct"])
        self.assertTrue(minimum["correct"])
        self.assertTrue(maximum["correct"])
        self.assertFalse(too_long["correct"])

    def test_proof_budgets_cover_english_hindi_korean_and_cjk_locales(self):
        def make_session():
            session = build_session("raid", "initiate", "multilingual-proof-budget")
            updated = []
            for encounter in session.encounters:
                metadata = dict(encounter.metadata)
                metadata.update({
                    "requires_explanation": True,
                    "minimum_explanation_words": 4,
                    "max_explanation_words": 6,
                })
                updated.append(replace(
                    encounter,
                    answer="KEY",
                    options=("KEY", "ALPHA", "BETA"),
                    metadata=metadata,
                ))
            session.encounters = tuple(updated)
            return session

        whitespace_cases = {
            "en": ("this is valid proof", "this is far too long proof text"),
            "hi": ("यह एक छोटा प्रमाण है", "यह एक बहुत लंबा और अतिरिक्त प्रमाण वाक्य है"),
            "ko": ("이것은 간단한 증명 문장입니다", "이것은 아주 길고 추가 내용이 포함된 증명 문장입니다"),
        }
        for locale, (valid_body, long_body) in whitespace_cases.items():
            with self.subTest(locale=locale):
                valid = make_session().submit(
                    "KEY\n" + valid_body, require_explanation=True, proof_locale=locale,
                )
                too_long = make_session().submit(
                    "KEY\n" + long_body, require_explanation=True, proof_locale=locale,
                )
                too_short = make_session().submit(
                    "KEY\nshort proof", require_explanation=True, proof_locale=locale,
                )
                self.assertTrue(valid["correct"])
                self.assertFalse(too_long["correct"])
                self.assertFalse(too_short["correct"])

        cjk_cases = {
            "ja": ("これは証明の文章です", "これは証明の文章です追加文字列です", "証明"),
            "zh-CN": ("这是一个简短的证明文本内容", "这是一个简短的证明文本内容并且内容更多", "这是证明"),
        }
        for locale, (valid_body, long_body, short_body) in cjk_cases.items():
            with self.subTest(locale=locale):
                valid = make_session().submit(
                    "KEY\n" + valid_body, require_explanation=True, proof_locale=locale,
                )
                too_long = make_session().submit(
                    "KEY\n" + long_body, require_explanation=True, proof_locale=locale,
                )
                too_short = make_session().submit(
                    "KEY\n" + short_body, require_explanation=True, proof_locale=locale,
                )
                self.assertTrue(valid["correct"])
                self.assertFalse(too_long["correct"])
                self.assertFalse(too_short["correct"])

    def test_fracture_prompt_contains_all_load_and_bus_cap_readings_at_every_tier(self):
        for rank, tier in enumerate(DIFFICULTY_ENCOUNTERS):
            with self.subTest(tier=tier):
                encounter = generate_fracture_encounter(
                    f"visible-fracture-evidence-{tier}", 0, tier
                )
                expected_option_count = (
                    2
                    if rank == 0 and encounter.metadata.get("task_form") == "single_link_check"
                    else 3 if rank == 0
                    else 3 + rank
                )
                self.assertEqual(len(encounter.options), expected_option_count)
                self.assertIn("ACTIVE LINK TELEMETRY", encounter.prompt)
                telemetry_rows = encounter.metadata["telemetry_rows"]
                for row in telemetry_rows:
                    self.assertIn(f"\n{row}\n", encounter.prompt)
                self.assertEqual(
                    encounter.prompt.count(" · LOAD "),
                    len(telemetry_rows),
                    "Every generated link must appear exactly once in the player-facing prompt.",
                )
                if tier == "nightmare":
                    self.assertEqual(len(encounter.options), 7)
                if tier == "impossible":
                    self.assertEqual(len(encounter.options), 8)

    def test_eight_question_types_are_assigned_and_localized_for_all_games(self):
        all_types = set()
        sessions = {}
        for game in ("paradox", "fracture", "cipher", "raid"):
            encounter = build_session(game, "initiate", f"question-taxonomy-{game}").current
            expected = question_taxonomy(game)
            self.assertEqual(encounter.metadata["question_type"], expected["question_type"])
            self.assertEqual(encounter.metadata["question_type_tags"], expected["question_type_tags"])
            self.assertIn(encounter.metadata["question_type"], QUESTION_TYPE_CATALOG)
            all_types.update(encounter.metadata["question_type_tags"])
            sessions[game] = encounter
        self.assertEqual(all_types, set(QUESTION_TYPE_CATALOG))
        self.assertEqual(set(GAME_QUESTION_TYPES), {"paradox", "fracture", "cipher", "raid"})

        locale_headings = {
            "en": "QUESTION TYPES · HOW TO PLAY",
            "vi": "CÁC DẠNG CÂU HỎI · CÁCH CHƠI",
            "ja": "問題形式・プレイ方法",
            "zh-CN": "题目类型 · 玩法说明",
            "hi": "प्रश्न के प्रकार · खेलने का तरीका",
            "ko": "문제 유형 · 풀이 방법",
        }
        locale_open_ended = {
            "en": "Open-ended",
            "vi": "Tự luận",
            "ja": "自由記述",
            "zh-CN": "开放作答",
            "hi": "खुला उत्तर",
            "ko": "서술형",
        }
        for locale in locale_headings:
            with self.subTest(locale=locale):
                guide = question_type_guide(locale, sessions["fracture"].metadata)
                self.assertIn(locale_headings[locale], guide)
                self.assertIn(locale_open_ended[locale], guide)
                self.assertEqual(
                    sum(" — " in line for line in guide.splitlines()),
                    8,
                    "The Rules guide must show all eight types, each with a how-to-play cue.",
                )
                summary = question_type_summary(locale, sessions["fracture"].metadata)
                self.assertTrue(summary.strip())
                self.assertIn("mathematics", summary.lower()) if locale == "en" else None

    def test_live_arcade_prompt_language_and_action_guides_cover_all_player_locales(self):
        locales = ("en", "vi", "ja", "zh-CN", "hi", "ko")
        headings = {
            "en": "HOW TO PLAY",
            "vi": "CÁCH CHƠI",
            "ja": "遊び方",
            "zh-CN": "玩法说明",
            "hi": "कैसे खेलें",
            "ko": "플레이 방법",
        }
        rules_buttons = {
            "en": "Rules",
            "vi": "Luật chơi",
            "ja": "ルール",
            "zh-CN": "玩法",
            "hi": "नियम",
            "ko": "규칙",
        }
        observation_labels = {
            "en": "Observation",
            "vi": "Quan sát",
            "ja": "観察",
            "zh-CN": "观察",
            "hi": "अवलोकन",
            "ko": "관찰",
        }
        for locale in locales:
            with self.subTest(locale=locale):
                localized_prompt = localize_arcade_text(locale, "ACTIVE LINK TELEMETRY")
                if locale == "en":
                    self.assertEqual(localized_prompt, "ACTIVE LINK TELEMETRY")
                else:
                    self.assertNotEqual(localized_prompt, "ACTIVE LINK TELEMETRY")
                self.assertEqual(arcade_button_label(locale, "Rules"), rules_buttons[locale])
                self.assertEqual(arcade_hint_label(locale, "observation"), observation_labels[locale])

                guides = (
                    arcade_action_guide(locale, "memory", {"reasoning_archetype": "origin_node_identification"}),
                    arcade_action_guide(locale, "memory", {"reasoning_archetype": "claim_audit"}),
                    arcade_action_guide(locale, "fracture", {"tier_rank": 0, "task_form": "overload_scan"}),
                    arcade_action_guide(locale, "fracture", {"tier_rank": 0, "task_form": "single_link_check"}),
                    arcade_action_guide(locale, "fracture", {"tier_rank": 3, "reasoning_archetype": "minimum_cut"}),
                    arcade_action_guide(locale, "fracture", {"tier_rank": 3, "reasoning_archetype": "capacity_audit"}, phone_mode=False),
                    arcade_action_guide(locale, "fracture", {"tier_rank": 3, "reasoning_archetype": "capacity_audit"}, phone_mode=True),
                    arcade_action_guide(locale, "cipher", {"tier_rank": 0}),
                    arcade_action_guide(locale, "cipher", {"tier_rank": 3}, phone_mode=False),
                    arcade_action_guide(locale, "cipher", {"tier_rank": 3}, phone_mode=True),
                    arcade_action_guide(locale, "raid", {"tier_rank": 0}),
                    arcade_action_guide(locale, "raid", {"tier_rank": 3}),
                )
                for guide in guides:
                    self.assertIn(headings[locale], guide)
                    self.assertIn("1.", guide)
                if locale != "en":
                    self.assertNotIn("HOW TO PLAY", "\n".join(guides))

    def test_live_arcade_embed_keeps_action_guide_and_budgets_long_prompt(self):
        session = build_session("cipher", "impossible", "live-guide-long-embed")
        session.encounters = (
            replace(session.current, prompt="LONG-PROMPT " * 1000),
            *session.encounters[1:],
        )
        view = ArcadeSessionView(
            ArcadeDiscordViewTests.FakeCog(), 123, "vi", "cipher", session,
            reward=30, reward_eligible=True, phone_mode=True,
        )
        embed = view._embed()
        self.assertLessEqual(len(embed.description), 4096)
        self.assertLess(len(embed.description), 3000)
        self.assertIn("CÁCH CHƠI — ASTRAL CIPHER", embed.description)
        self.assertIn("LONG-PROMPT", embed.description)
        self.assertTrue(embed.description.endswith("…"))

    def test_raid_guides_use_the_localized_beginner_response_key(self):
        expected = {
            "vi": ("bảng phản ứng", "Tấn công"),
            "ja": ("初心者向け対応表", "攻撃"),
            "zh-CN": ("入门应对表", "攻击"),
            "hi": ("शुरुआती प्रतिक्रिया कुंजी", "आक्रमण"),
            "ko": ("초보자 대응표", "공격"),
        }
        for locale, phrases in expected.items():
            guide = arcade_action_guide(locale, "raid", {"tier_rank": 0})
            with self.subTest(locale=locale):
                self.assertIn(phrases[0], guide)
                self.assertIn(phrases[1], guide)
                self.assertNotIn("BEGINNER KEY", guide)

    def test_live_arcade_prompt_wrapper_keeps_generated_prompt_copy_localized(self):
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                session = build_session("fracture", "initiate", f"live-localization-{locale}")
                translated = localize_arcade_text(locale, session.current.prompt)
                self.assertNotIn("ACTIVE LINK TELEMETRY", translated)
                self.assertIn("→", translated)

    def test_paradox_direct_answer_button_and_submit_gate_use_the_same_archetype_set(self):
        source = inspect.getsource(ArcadeSessionView._open_answer_modal)
        self.assertIn("not in _PARADOX_DIRECT_ANSWER_ARCHETYPES", source)
        self.assertNotIn('get("reasoning_archetype") != "causal_intervention"', source)

    def test_legacy_checkpoint_migrates_fracture_evidence_and_question_taxonomy_without_regeneration(self):
        session = build_session("fracture", "adept", "legacy-question-taxonomy")
        checkpoint = session.to_checkpoint()
        checkpoint["generator_version"] = 3
        checkpoint["answer_contract_version"] = 3
        legacy_prompts = []
        for encounter in checkpoint["encounters"]:
            encounter["metadata"].pop("question_type", None)
            encounter["metadata"].pop("question_type_tags", None)
            encounter["metadata"].pop("required_first_line", None)
            encounter["prompt"] = re.sub(
                r"(?m)^ACTIVE LINK TELEMETRY\n"
                r"(?:^LINK [A-Z] → [A-Z] · LOAD \d+ / BUS CAP \d+(?: · PHASE [A-C])?\n)+",
                "",
                encounter["prompt"],
            )
            legacy_prompts.append(encounter["prompt"])
            self.assertNotIn("ACTIVE LINK TELEMETRY", encounter["prompt"])

        restored = ArcadeSession.from_checkpoint(checkpoint)
        self.assertEqual(restored.generator_version, 3)
        self.assertEqual(restored.answer_contract_version, 3)
        self.assertEqual(restored.current.answer, checkpoint["encounters"][0]["answer"])
        self.assertIn("constraint_challenge", restored.current.metadata["question_type_tags"])
        self.assertEqual(restored.current.metadata["question_type"], "constraint_challenge")
        letter = chr(65 + restored.current.metadata["overloaded_index"])
        self.assertEqual(restored.current.metadata["required_first_line"], f"LINK {letter} IS OVERLOADED")
        self.assertIn("ACTIVE LINK TELEMETRY", restored.current.prompt)
        for row in restored.current.options:
            self.assertIn(f"\n{row}\n", restored.current.prompt)
        self.assertNotEqual(restored.current.prompt, legacy_prompts[0])

    def test_ai_hint_allowance_is_two_per_session_one_per_encounter_and_checkpointed(self):
        encounters = tuple(
            generate_cipher_encounter("ai-hint-budget", index, "expert")
            for index in range(5)
        )
        session = ArcadeSession("cipher", "expert", "ai-hint-budget", encounters)
        self.assertTrue(session.claim_ai_assist())
        self.assertFalse(session.claim_ai_assist())

        checkpoint = session.to_checkpoint()
        restored = ArcadeSession.from_checkpoint(checkpoint)
        self.assertEqual(restored.ai_assist_count, 1)
        self.assertEqual(restored.ai_assist_encounters, [0])
        self.assertFalse(restored.claim_ai_assist())

        self.assertTrue(restored.submit(restored.current.answer)["correct"])
        self.assertTrue(restored.claim_ai_assist())
        self.assertFalse(restored.claim_ai_assist())
        self.assertEqual(restored.ai_assist_count, 2)
        second_checkpoint = ArcadeSession.from_checkpoint(restored.to_checkpoint())
        self.assertFalse(second_checkpoint.claim_ai_assist())

    def test_rule_mix_profiles_are_explicit_and_fracture_sessions_cover_both_families(self):
        paradox = generate_paradox_encounter("rule-mix-profile", 0, "expert")
        fracture = generate_fracture_encounter("rule-mix-profile", 0, "expert")
        cipher = generate_cipher_encounter("rule-mix-profile", 0, "impossible")
        raid = generate_raid_encounter("rule-mix-profile", 0, "impossible")

        for encounter in (paradox, fracture, cipher, raid):
            expected_version = 3 if encounter.game == "fracture" else 2
            self.assertEqual(encounter.metadata.get("rule_mix_version"), expected_version)
            self.assertTrue(encounter.metadata.get("rule_mix"))
        self.assertIn(fracture.metadata["task_form"], fracture.metadata["rule_mix"])

        self.assertIn("branching_causal_graph", paradox.metadata["rule_mix"])
        self.assertIn("weighted_relay_window", paradox.metadata["rule_mix"])
        self.assertIn("phase_interference", fracture.metadata["rule_mix"])
        self.assertIn("vigenere", cipher.metadata["rule_mix"])
        self.assertIn("caesar", cipher.metadata["rule_mix"])
        self.assertIn("key_alignment", cipher.metadata["rule_mix"])
        self.assertIn("numeric_suffix", cipher.metadata["rule_mix"])
        self.assertIn("response_exchange", raid.metadata["rule_mix"])
        self.assertIn("encoded_doctrine", raid.metadata["rule_mix"])

        session = build_session("fracture", "expert", "fracture-mix-profile-coverage")
        profiles = {item.metadata["variant"] for item in session.encounters}
        self.assertEqual(profiles, {"global_reactor_limit", "dual_capacity_bus"})

        paradox_session = build_session("paradox", "expert", "paradox-profile-coverage")
        paradox_profiles = {
            "source_reliability_filter" in item.metadata.get("rule_mix", [])
            for item in paradox_session.encounters
        }
        self.assertEqual(paradox_profiles, {False, True})

        cipher_session = build_session("cipher", "master", "cipher-profile-coverage")
        cipher_profiles = {bool(item.metadata.get("rail_fence_rails")) for item in cipher_session.encounters}
        self.assertEqual(cipher_profiles, {False, True})

        raid_session = build_session("raid", "expert", "raid-profile-coverage")
        raid_profiles = {item.metadata.get("energy_rule") == "interrupt_refund" for item in raid_session.encounters}
        self.assertEqual(raid_profiles, {False, True})

    def test_phase_interference_is_solvable_and_localized_in_all_five_languages(self):
        encounter = generate_fracture_encounter("phase-interference-proof", 0, "expert")
        metadata = encounter.metadata
        self.assertGreater(metadata["phase_surcharge"], 0)
        self.assertIn(metadata["active_phase"], {"A", "B", "C"})
        self.assertEqual(len(metadata["phases"]), len(metadata["loads"]))
        self.assertEqual(
            metadata["effective_loads"],
            [
                raw + (
                    metadata["phase_surcharge"]
                    if phase == metadata["active_phase"] else 0
                )
                for raw, phase in zip(metadata["loads"], metadata["phases"])
            ],
        )
        self.assertEqual(
            sum(
                effective > min(metadata["capacity"], cap)
                for effective, cap in zip(metadata["effective_loads"], metadata["bus_caps"])
            ),
            1,
        )
        self.assertEqual(metadata["boundary_effective_loads"], [
            metadata["capacity"], metadata["capacity"] - 1,
        ])
        self.assertTrue(all(
            f" · PHASE {phase}" in option
            for option, phase in zip(encounter.options, metadata["phases"])
        ))

        localized_header = {
            "vi": "PHA:",
            "ja": "位相：",
            "zh-CN": "相位：",
            "hi": "चरण:",
            "ko": "위상:",
        }
        localized_rows = {
            "vi": "PHA",
            "ja": "位相",
            "zh-CN": "相位",
            "hi": "चरण",
            "ko": "위상",
        }
        localized_proof = {
            "vi": "Giải thích trong",
            "ja": "文字で説明してください",
            "zh-CN": "字内说明",
            "hi": "शब्दों में समझाएँ",
            "ko": "단어로 설명하세요",
        }
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                prompt = localize_arcade_prompt(locale, encounter.prompt)
                option = localize_arcade_prompt(locale, encounter.options[0])
                self.assertIn(localized_header[locale], prompt)
                self.assertIn(localized_rows[locale], option)
                self.assertNotIn(localized_proof[locale], prompt)
                for untranslated in (
                    "PHASE INTERFERENCE", "ACTIVE PHASE", "BUS CAP",
                    "Effective load =", "matching links gain", "Write a ",
                    "raw load", "phase surcharge",
                ):
                    self.assertNotIn(untranslated, prompt)
                for number in re.findall(r"\d+", encounter.options[0]):
                    self.assertIn(number, option)

        diagnostic_labels = {
            "vi": ("Tải gốc:", "Pha kích hoạt:", "Pha liên kết:", "Phụ tải cộng thêm theo pha:", "Tải hiệu dụng:"),
            "ja": ("元の負荷：", "アクティブ位相：", "リンク位相：", "位相加算負荷：", "実効負荷："),
            "zh-CN": ("原始负载：", "当前相位：", "链路相位：", "相位附加负载：", "有效负载："),
            "hi": ("मूल लोड:", "सक्रिय चरण:", "लिंक चरण:", "चरण अधिभार:", "प्रभावी लोड:"),
            "ko": ("기본 부하:", "활성 위상:", "링크 위상:", "위상 추가 부하:", "유효 부하:"),
        }
        for locale, labels in diagnostic_labels.items():
            rendered = build_text(
                locale,
                "Raw load: 82" + chr(10) + "Active phase: B" + chr(10)
                + "Link phase: B" + chr(10) + "Phase surcharge: 7" + chr(10)
                + "Effective load: 89",
            )
            for label in labels:
                self.assertIn(label, rendered)

    def test_fracture_telemetry_rows_localize_without_losing_values(self):
        encounter = generate_fracture_encounter("localized-visible-fracture", 0, "nightmare")
        heading = {
            "vi": "SỐ LIỆU TỪNG LIÊN KẾT",
            "ja": "各リンクの計測値",
            "zh-CN": "各链路遥测数据",
            "hi": "हर लिंक का टेलीमेट्री डेटा",
            "ko": "링크별 계측 데이터",
        }
        for locale, expected_heading in heading.items():
            with self.subTest(locale=locale):
                localized = localize_arcade_prompt(locale, encounter.prompt)
                self.assertIn(expected_heading, localized)
                self.assertEqual(localized.count("→"), len(encounter.options))
                self.assertNotIn("ACTIVE LINK TELEMETRY", localized)
                self.assertNotIn("BUS CAP", localized)
                self.assertNotIn("LOAD", localized)
                for source_row in encounter.options:
                    numbers = re.findall(r"\d+", source_row)
                    self.assertTrue(numbers)
                    for number in numbers:
                        self.assertIn(number, localized)

    def test_dual_limit_fracture_prompt_options_and_proof_budgets_are_localized(self):
        encounter = next(
            generate_fracture_encounter(seed, 0, "expert")
            for seed in range(1000)
            if generate_fracture_encounter(seed, 0, "expert").metadata["variant"] == "dual_capacity_bus"
        )
        source_option = encounter.options[0]
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                prompt = localize_arcade_prompt(locale, encounter.prompt)
                option = localize_arcade_prompt(locale, source_option)

                self.assertNotIn("DUAL-LIMIT", prompt)
                self.assertNotIn("Global reactor limit:", prompt)
                self.assertNotIn("Every row includes a separate local capacity reading.", prompt)
                self.assertNotIn("BUS CAP", option)
                self.assertIn("LOAD", option) if locale == "en" else self.assertNotIn("LOAD", option)

                proof_phrases = {
                    "vi": "bus cap cục bộ",
                    "ja": "ローカルバス上限",
                    "zh-CN": "本地母线容量",
                    "hi": "स्थानीय बस कैप",
                    "ko": "로컬 버스 용량",
                }
                self.assertIn(proof_phrases[locale], prompt)
                self.assertNotIn("Write a ", prompt)

    def test_vietnamese_arcade_prompts_explain_the_proof_counting_unit(self):
        paradox = localize_arcade_prompt(
            "vi", generate_paradox_encounter("vi-proof-copy", 0, "impossible").prompt,
        )
        fracture = localize_arcade_prompt(
            "vi", generate_fracture_encounter("vi-proof-copy", 0, "expert").prompt,
        )
        cipher = localize_arcade_prompt(
            "vi", generate_cipher_encounter("vi-proof-copy", 0, "master").prompt,
        )

        for prompt in (paradox, fracture, cipher):
            with self.subTest(prompt=prompt[:40]):
                self.assertNotIn("80–140 từ", prompt)
                self.assertNotIn("80–140 words", prompt)

    def test_paradox_answer_first_accepts_the_core_answer_without_forced_proof(self):
        encounters = (
            generate_paradox_encounter("written-alias", 0, "initiate"),
            generate_paradox_encounter("written-alias", 1, "initiate"),
            generate_paradox_encounter("written-alias", 2, "initiate"),
        )
        session = ArcadeSession("paradox", "initiate", "written-alias", encounters)
        self.assertTrue(session.submit(encounters[0].answer)["correct"])

    def test_fracture_initiate_task_forms_are_answer_first(self):
        session = build_session("fracture", "initiate", "written-fracture-answer")
        task_forms = {item.metadata["task_form"] for item in session.encounters}
        self.assertEqual(len(task_forms), 2)
        self.assertEqual(task_forms, {"overload_scan", "single_link_check"})
        for encounter in session.encounters:
            self.assertFalse(encounter.metadata["requires_explanation"])
            self.assertEqual(encounter.metadata["minimum_explanation_words"], 0)
            self.assertTrue(session.submit(encounter.answer)["correct"])


    def test_higher_tier_answer_is_answer_first_and_proof_remains_optional(self):
        encounters = tuple(
            generate_paradox_encounter("reasoning-required", index, "expert")
            for index in range(5)
        )
        answer_session = ArcadeSession("paradox", "expert", "reasoning-required-answer", encounters)
        self.assertTrue(answer_session.submit(encounters[0].answer, require_explanation=False)["correct"])

        proof_session = ArcadeSession("paradox", "expert", "reasoning-required-proof", encounters)
        intermediate = encounters[0].metadata["required_intermediate_events"][0]
        filler = " ".join(["because"] * 45)
        proof = (
            f"{encounters[0].answer}\nThe verified chain passes through {intermediate}, "
            f"which establishes the opposite causal direction. {filler}"
        )
        self.assertTrue(proof_session.submit(proof, require_explanation=False)["correct"])

    def test_impossible_paradox_requires_the_complete_transitive_chain(self):
        encounter = generate_paradox_encounter("complete-proof", 0, "impossible")
        events = encounter.metadata["required_intermediate_events"]
        self.assertGreaterEqual(len(events), 6)
        encounters = (
            encounter,
            *(generate_paradox_encounter("complete-proof", index, "impossible")
              for index in range(1, 8)),
        )
        session = ArcadeSession("paradox", "impossible", "complete-proof", encounters)
        filler = " ".join(f"reasoning{index}" for index in range(50))
        incomplete = f"{encounter.answer}\nThe proof only mentions {events[0]}. {filler}"
        self.assertFalse(session.submit(incomplete, require_explanation=True)["correct"])
        certificate = "PATH: " + " > ".join(encounter.metadata["proof_path"])
        tampered = certificate.replace(encounter.metadata["proof_path"][0], "E-99")
        self.assertFalse(session.submit(
            f"{encounter.answer}\n{tampered}\n{filler}", require_explanation=True
        )["correct"])
        complete = f"{encounter.answer}\nEvery adjacent constraint establishes the causal order through {' '.join(events)}. {filler}\n{certificate}"
        self.assertTrue(session.submit(complete, require_explanation=True)["correct"])

    def test_cjk_locales_use_character_budgets_for_written_proofs(self):
        for locale, body in (
            ("ja", "因果関係を記録から検証し、各リンクが示す順序を確認する。" * 4),
            ("zh-CN", "根据档案记录核对因果顺序，逐一验证每条连接所证明的关系。" * 5),
        ):
            with self.subTest(locale=locale):
                encounter = generate_paradox_encounter(f"cjk-proof-{locale}", 0, "impossible")
                events = encounter.metadata["required_intermediate_events"]
                proof = body + " " + " ".join(events)
                certificate = "PATH: " + " > ".join(encounter.metadata["proof_path"])
                encounters = (
                    encounter,
                    *(generate_paradox_encounter(f"cjk-proof-{locale}", index, "impossible")
                      for index in range(1, 8)),
                )
                session = ArcadeSession("paradox", "impossible", f"cjk-proof-{locale}", encounters)
                result = session.submit(
                    f"{encounter.answer}\n{proof}\n{certificate}",
                    require_explanation=True,
                    proof_locale=locale,
                )
                self.assertTrue(result["correct"])

    def test_fracture_adept_governing_limit_task_accepts_answer_first_proof(self):
        for source in ("local_bus", "reactor"):
            seed = f"governing-proof-{source}"
            candidates = [
                generate_fracture_encounter(seed, index, "adept")
                for index in range(64)
            ]
            encounter = next(
                item for item in candidates
                if item.metadata["task_form"] == "governing_limit"
                and item.metadata["overload_source"] == source
            )
            session_encounters = (
                encounter, *[item for item in candidates if item is not encounter][:3]
            )
            session = ArcadeSession("fracture", "adept", seed, session_encounters)
            result = session.submit(
                _valid_submission(encounter), require_explanation=True,
            )
            self.assertTrue(result["correct"], (source, encounter.answer, encounter.metadata))


    def test_fracture_adept_boundary_task_accepts_overload_and_boundary_proof(self):
        seed = "fracture-adept-boundary-proof"
        candidates = [
            generate_fracture_encounter(seed, index, "adept")
            for index in range(64)
        ]
        encounter = next(
            item for item in candidates
            if item.metadata["task_form"] == "boundary_link_scan"
        )
        session_encounters = (
            encounter, *[item for item in candidates if item is not encounter][:3]
        )
        session = ArcadeSession("fracture", "adept", seed, session_encounters)
        result = session.submit(_valid_submission(encounter), require_explanation=True)
        self.assertTrue(result["correct"], (encounter.answer, encounter.metadata))

    def test_impossible_fracture_requires_all_dual_limit_evidence_and_audit(self):
        encounter = generate_fracture_encounter("complete-fracture-proof", 0, "impossible")
        letter = chr(65 + encounter.metadata["overloaded_index"])
        load, effective_load, global_limit, bus_cap = encounter.metadata["required_evidence"]
        encounters = (
            encounter,
            *(generate_fracture_encounter("complete-fracture-proof", index, "impossible")
              for index in range(1, 8)),
        )
        session = ArcadeSession("fracture", "impossible", "complete-fracture-proof", encounters)
        filler = " ".join(["analysis"] * 35)
        incomplete_explanation = (
            f"LINK {letter} IS OVERLOADED\n"
            f"Raw load {load} plus phase surcharge {int(effective_load) - int(load)} "
            f"gives effective load {effective_load}, violating global reactor limit "
            f"{global_limit}; this proof omits the local bus cap. {filler}"
        )
        self.assertFalse(session.submit(
            incomplete_explanation, require_explanation=True,
        )["correct"])

        audit = "AUDIT: " + "; ".join(
            f"{label}={value}/{encounter.metadata['proof_limits'][label]}"
            for label, value in sorted(encounter.metadata["proof_loads"].items())
        )
        certificate = f"{audit}\nOVERLOAD: {letter}"
        missing_audit_pair = (
            f"AUDIT: {letter}={load}/{bus_cap}\nOVERLOAD: {letter}"
        )
        self.assertFalse(session.submit(
            f"LINK {letter} IS OVERLOADED.\n{missing_audit_pair}\n{filler}",
            require_explanation=True,
        )["correct"])
        explanation = (
            f"LINK {letter} IS OVERLOADED\n"
            f"Raw load {load} plus phase surcharge {int(effective_load) - int(load)} "
            f"gives effective load {effective_load}, exceeding local bus cap {bus_cap}; "
            f"global reactor limit {global_limit}. "
            f"The effective threshold is {min(int(global_limit), int(bus_cap))}. "
            f"{filler}"
        )
        self.assertTrue(session.submit(
            f"{explanation}\n{certificate}",
            require_explanation=True,
        )["correct"])
    def test_impossible_cipher_requires_key_and_shift_in_written_proof(self):
        encounter = generate_cipher_encounter("complete-cipher-proof", 0, "impossible")
        key, shift, alignment_position = encounter.metadata["required_evidence"]
        encounters = (
            encounter,
            *(generate_cipher_encounter("complete-cipher-proof", index, "impossible")
              for index in range(1, 8)),
        )
        session = ArcadeSession("cipher", "impossible", "complete-cipher-proof", encounters)
        filler = " ".join(["derivation"] * 40)
        self.assertFalse(session.submit(
            f"{encounter.answer}\nThe recovered key is {key}, but this explanation omits the Caesar shift. {filler}",
            require_explanation=True,
        )["correct"])
        intermediate = encounter.metadata["intermediate"]
        certificate = (
            f"DECRYPTION: KEY={key}; SHIFT={shift}; KEY_OFFSET={int(encounter.metadata['key_offset']) + 1}; "
            f"INTERMEDIATE={intermediate}; PLAINTEXT={encounter.metadata['plaintext']}"
        )
        self.assertFalse(session.submit(
            f"{encounter.answer}\nThe recovered key {key} and Caesar shift {shift} reverse the two layers. {filler}\n"
            f"DECRYPTION: KEY={key}; SHIFT={shift}; KEY_OFFSET={int(encounter.metadata['key_offset']) + 1}; INTERMEDIATE=FAKE; PLAINTEXT={encounter.metadata['plaintext']}",
            require_explanation=True,
        )["correct"])
        self.assertFalse(session.submit(
            f"{encounter.answer}\nThe recovered key {key} and Caesar shift {shift} reverse the two layers. {filler}\n{certificate}",
            require_explanation=True,
        )["correct"])
        self.assertTrue(session.submit(
            f"{encounter.answer}\nThe recovered key {key} starts at alignment position {int(encounter.metadata['key_offset']) + 1}; "
            f"Caesar shift {shift} reverses the final layer. {filler}\n{certificate}",
            require_explanation=True,
        )["correct"])

    def test_higher_tier_fracture_requires_load_global_limit_and_bus_cap_evidence(self):
        encounter = generate_fracture_encounter("fracture-evidence", 0, "expert")
        index = int(encounter.metadata["overloaded_index"])
        letter = chr(65 + index)
        load = int(encounter.metadata["loads"][index])
        effective_load = int(encounter.metadata["effective_loads"][index])
        surcharge = effective_load - load
        global_limit = int(encounter.metadata["capacity"])
        bus_cap = int(encounter.metadata["bus_caps"][index])
        encounters = (
            encounter,
            *(generate_fracture_encounter("fracture-evidence", index, "expert")
              for index in range(1, 5)),
        )
        session = ArcadeSession("fracture", "expert", "fracture-evidence", encounters)
        filler = " ".join(["therefore"] * 30)
        result = session.submit(
            f"LINK {letter} IS OVERLOADED\nRaw load {load} plus phase surcharge "
            f"{surcharge} gives effective load {effective_load}; global reactor limit "
            f"{global_limit} and local bus cap {bus_cap} establish the governing "
            f"threshold {min(global_limit, bus_cap)}. {filler}",
            require_explanation=False,
        )
        self.assertTrue(result["correct"])
    def test_dynamic_event_counts_and_precedence_relations_are_localized(self):
        sample = "14 events · 13 verified links\n• E-69 precedes E-22"
        expected = {
            "vi": ("14 sự kiện", "E-69 xảy ra trước E-22"),
            "ja": ("14件のイベント", "E-69 は E-22 より前に発生"),
            "zh-CN": ("14 个事件", "E-69 发生在 E-22 之前"),
            "hi": ("14 घटनाएँ", "E-69, E-22 से पहले घटित हुआ"),
            "ko": ("사건 14개", "E-69는 E-22보다 먼저 발생"),
        }
        for locale, (count_text, relation_text) in expected.items():
            with self.subTest(locale=locale):
                translated = build_text(locale, sample)
                self.assertIn(count_text, translated)
                self.assertIn(relation_text, translated)
                self.assertNotIn("verified links", translated)
                self.assertNotIn("precedes", translated)

    def test_localized_paradox_and_fracture_first_lines_normalize_for_validation(self):
        paradox = {
            "vi": "E-69 xảy ra trước E-22",
            "ja": "E-69 は E-22 より前に発生",
            "zh-CN": "E-69 发生在 E-22 之前",
            "hi": "E-69, E-22 से पहले घटित हुआ",
            "ko": "E-69는 E-22보다 먼저 발생",
        }
        fracture = {
            "vi": "LIÊN KẾT C BỊ QUÁ TẢI",
            "ja": "リンクCが過負荷",
            "zh-CN": "链路C过载",
            "hi": "लिंक C ओवरलोड है",
            "ko": "링크 C 과부하",
        }
        for locale in paradox:
            with self.subTest(locale=locale, game="paradox"):
                self.assertEqual(
                    normalize_localized_arcade_answer(locale, paradox[locale] + "\nproof"),
                    "E-69 occurred before E-22\nproof",
                )
            with self.subTest(locale=locale, game="fracture"):
                self.assertEqual(
                    normalize_localized_arcade_answer(locale, fracture[locale] + "\nproof"),
                    "LINK C IS OVERLOADED\nproof",
                )

    def test_phone_raid_offers_choices_without_revealing_the_doctrine_answer(self):
        session = build_session("raid", "expert", "phone-raid-fairness")
        view = ArcadeSessionView(
            SimpleNamespace(), 123, "en", "raid", session,
            reward=50, reward_eligible=True, phone_mode=True,
        )
        labels = {item.label for item in view.children if isinstance(item, discord.ui.Button)}
        self.assertTrue({"Attack", "Defend", "Skill", "Interrupt"}.issubset(labels))
        self.assertNotIn("Scout", labels)
        for item in view.children:
            if isinstance(item, discord.ui.Button) and item.label in {"Attack", "Defend", "Skill", "Interrupt"}:
                if item.label == "Attack" and session.current.metadata["intents"][0] != "GUARD":
                    self.assertTrue(item.disabled)

    def test_arcade_view_checkpoint_restores_game_specific_state(self):
        session = build_session("fracture", "impossible", "view-checkpoint")
        view = ArcadeSessionView(
            SimpleNamespace(), 456, "vi", "expedition", session,
            reward=50, reward_eligible=True, phone_mode=True,
        )
        view.fracture_selected_index = 2
        view.fracture_connected = {0, 1, 3}
        view.fracture_isolated_index = 4
        view.fracture_angles[2] = 150
        view.fracture_history = [{
            "connected": {0, 1}, "isolated": 4, "angles": [120, 120, 90],
            "passed": False, "stabilized": False,
        }]
        view.fracture_simulation_passed = True
        view.fracture_stabilized = True
        checkpoint = view.to_checkpoint()
        restored = ArcadeSessionView.from_checkpoint(SimpleNamespace(), checkpoint)
        self.assertEqual(restored.run_id, view.run_id)
        self.assertEqual(restored.session.progress, view.session.progress)
        self.assertEqual(restored.fracture_connected, view.fracture_connected)
        self.assertEqual(restored.fracture_isolated_index, view.fracture_isolated_index)
        self.assertEqual(restored.fracture_angles, view.fracture_angles)
        self.assertEqual(restored.fracture_history, view.fracture_history)
        self.assertTrue(restored.fracture_simulation_passed)
        self.assertTrue(restored.fracture_stabilized)

    def test_impossible_prompts_default_to_answer_only(self):
        paradox = generate_paradox_encounter("answer-format", 0, "impossible")
        self.assertIn("Enter only: E-XX occurred before E-YY", paradox.prompt)
        self.assertNotIn("Explain in", paradox.prompt)
        self.assertNotIn("REQUIRED PATH", paradox.prompt)
        fracture = generate_fracture_encounter("answer-format", 0, "impossible")
        self.assertIn("Answer with the overloaded link only", fracture.prompt)
        self.assertNotIn("AUDIT:", fracture.prompt)
        self.assertNotIn("words", fracture.prompt.lower())
        cipher = generate_cipher_encounter("answer-format", 0, "impossible")
        self.assertIn("enter the exact decoded phrase only", cipher.prompt)
        self.assertNotIn("DECRYPTION:", cipher.prompt)
        self.assertNotIn("words", cipher.prompt.lower())

    def test_answer_only_submissions_work_for_every_generated_engine_and_tier(self):
        generators = (
            ("paradox", generate_paradox_encounter),
            ("fracture", generate_fracture_encounter),
            ("cipher", generate_cipher_encounter),
        )
        for game, generator in generators:
            for tier in DIFFICULTY_ENCOUNTERS:
                with self.subTest(game=game, tier=tier):
                    session = build_session(game, tier, f"answer-only-{game}-{tier}")
                    result = session.submit(session.current.answer)
                    self.assertTrue(result["correct"], result)

    def test_spanish_french_german_generated_prompts_translate_core_instructions(self):
        generators = {
            "paradox": (generate_paradox_encounter, (
                "ASTRAL PARADOX / CAUSAL GRAPH INVESTIGATION",
                "DISPUTED CLAIMS:",
                "Find the single reversed claim",
                "occurred before",
            )),
            "fracture": (generate_fracture_encounter, (
                "FRACTURE / DUAL-LIMIT ROUTING",
                "ACTIVE LINK TELEMETRY",
                "Safe iff effective load",
                "Answer with the overloaded link only",
            )),
            "cipher": (generate_cipher_encounter, (
                "CIPHER WORKBENCH / LAYERED SIGNAL",
                "Ciphertext:",
                "Key clue:",
                "Reverse Vigenere first",
            )),
            "raid": (generate_raid_encounter, (
                "ASTRAL RAID / TACTICAL INCIDENT",
                "Environmental anomaly:",
                "Telegraphed sequence:",
                "Match each intent to the adjusted response",
            )),
        }
        for locale in ("es", "fr", "de"):
            for game, (generator, untranslated_fragments) in generators.items():
                with self.subTest(locale=locale, game=game):
                    prompt = build_text(locale, generator(f"locale-{locale}-{game}", 0, "impossible").prompt)
                    for fragment in untranslated_fragments:
                        self.assertNotIn(fragment, prompt)

    def test_spanish_french_german_paradox_answers_normalize_to_canonical_ids(self):
        cases = {
            "es": "E-12 ocurrió antes que E-04",
            "fr": "E-12 s’est produit avant E-04",
            "de": "E-12 trat vor E-04 auf",
        }
        for locale, answer in cases.items():
            with self.subTest(locale=locale):
                self.assertEqual(
                    normalize_localized_arcade_answer(locale, answer),
                    "E-12 occurred before E-04",
                )

    def test_answer_only_instruction_and_question_guide_cover_all_nine_locales(self):
        source = "Enter the answer only."
        expected = {"en": source}
        for locale in ("vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de"):
            with self.subTest(locale=locale):
                translated = build_text(locale, source)
                self.assertNotEqual(translated, source)
                guide = question_type_guide(locale)
                self.assertNotIn("QUESTION TYPES", guide)
                self.assertNotIn("Open-ended", guide)
                for label in ("Written Answer", "Submit Answer", "Your answer"):
                    self.assertNotEqual(ui_text(locale, label), label)

    def test_impossible_paradox_accepts_any_valid_alternative_graph_path(self):
        import random

        encounter = None
        alternate = None
        for seed_index in range(64):
            candidate = generate_paradox_encounter(
                f"alternate-proof-route-{seed_index}", 0, "impossible"
            )
            graph = candidate.metadata["graph"]
            witness = candidate.metadata["proof_path"]
            found = []

            delays = candidate.metadata["relay_delays"]
            window = candidate.metadata["relay_window"]

            def walk(node, path, total_delay):
                if node == witness[-1]:
                    if path != witness and total_delay <= window:
                        found.append(path)
                    return
                for neighbor in sorted(graph.get(node, ())):
                    next_delay = total_delay + delays[node][neighbor]
                    if neighbor not in path and next_delay <= window:
                        walk(neighbor, [*path, neighbor], next_delay)
                        if found:
                            return

            walk(witness[0], [witness[0]], 0)
            if found:
                encounter = candidate
                alternate = found[0]
                break

        self.assertIsNotNone(encounter, "Generated Paradox must expose multiple valid proof routes")
        self.assertNotEqual(alternate, encounter.metadata["proof_path"])
        sessions = (
            encounter,
            *(generate_paradox_encounter("alternate-proof-route-followup", index, "impossible")
              for index in range(1, 8)),
        )
        session = ArcadeSession("paradox", "impossible", "alternate-proof-route", sessions)
        prose = "The verified archive links establish the complete causal direction through " + " ".join(alternate[1:-1]) + "."
        prose += " " + " ".join(f"evidence{index}" for index in range(50))
        answer = (
            encounter.answer + "\n" + prose
            + "\nPATH: " + " > ".join(alternate)
        )
        self.assertTrue(session.submit(answer, require_explanation=True)["correct"])

    def test_impossible_paradox_rejects_proofs_over_the_word_limit(self):
        encounter = generate_paradox_encounter("proof-word-cap", 0, "impossible")
        events = encounter.metadata["required_intermediate_events"]
        certificate = "PATH: " + " > ".join(encounter.metadata["proof_path"])
        proof = (
            f"{encounter.answer}\n"
            f"The complete chain proves the direction through {' '.join(events)}. "
            + " ".join(f"reasoning{index}" for index in range(150))
        )
        session = ArcadeSession(
            "paradox", "impossible", "proof-word-cap",
            (encounter, *(generate_paradox_encounter("proof-word-cap", i, "impossible") for i in range(1, 8))),
        )
        result = session.submit(f"{proof}\n{certificate}", require_explanation=True)
        self.assertFalse(result["correct"])

class ArcadeLocalizationTests(unittest.TestCase):
    def test_generated_written_puzzles_are_localized(self):
        paradox = generate_paradox_encounter("locale-paradox", 0, "expert")
        translated = build_text("vi", paradox.prompt)
        self.assertIn("ĐIỀU TRA ĐỒ THỊ NHÂN QUẢ", translated)
        self.assertNotIn("TEMPORAL ORDER AUDIT", translated)

        fracture = generate_fracture_encounter("locale-fracture", 0, "expert")
        translated_fracture = build_text("ja", fracture.prompt)
        self.assertIn("二重上限エネルギー経路", translated_fracture)
        self.assertNotIn("ENERGY ROUTING", translated_fracture)

    def test_impossible_proof_prompts_and_raid_incident_code_are_localized(self):
        paradox = generate_paradox_encounter("locale-impossible", 0, "impossible")
        vi = build_text("vi", paradox.prompt)
        self.assertNotIn("IMPOSSIBLE:", vi)

        fracture = generate_fracture_encounter("locale-impossible", 0, "impossible")
        ja = build_text("ja", fracture.prompt)
        self.assertNotIn("IMPOSSIBLE:", ja)

        cipher = generate_cipher_encounter("locale-impossible", 0, "impossible")
        zh = build_text("zh-CN", cipher.prompt)
        self.assertNotIn("IMPOSSIBLE:", zh)

        hi = build_text("hi", cipher.prompt)
        self.assertNotIn("IMPOSSIBLE:", hi)

        ko = build_text("ko", cipher.prompt)
        self.assertNotIn("IMPOSSIBLE:", ko)

        raid = generate_raid_encounter("locale-impossible", 0, "impossible")
        hi = build_text("hi", raid.prompt)
        self.assertIn("घटना कोड", hi)
        self.assertNotIn("Incident ", hi)
        ko = build_text("ko", raid.prompt)
        self.assertIn("암호화된 교리 프로토콜", ko)
        self.assertNotIn("Encoded doctrine protocol", ko)

    def test_raid_doctrine_and_directive_are_localized_inside_template(self):
        raid = generate_raid_encounter("locale-raid", 0, "expert")
        translated = build_text("vi", raid.prompt)
        self.assertIn("Học thuyết:", translated)
        self.assertNotIn(raid.metadata["doctrine"], translated)
        self.assertNotIn(raid.metadata["solution"]["CHARGE"], translated)


class ArcadeProceduralSpaceTests(unittest.TestCase):
    def test_procedural_space_estimates_follow_actual_generator_choices(self):
        import math
        from museum.arcade_session import (
            _RAID_WARDENS, _RAID_ARENAS, _RAID_ANOMALIES, _RAID_DOCTRINES,
        )
        rank = tuple(DIFFICULTY_ENCOUNTERS).index("impossible")
        events = 4 + rank
        minimum_gap = 2 + rank
        pair_count = sum(events - gap for gap in range(minimum_gap, events))
        expected_paradox = (
            math.perm(99, events) * math.perm(pair_count, 3)
            * math.factorial(4) * 3 ** (3 * events + 2 * rank) * 2
        )
        self.assertEqual(question_space_estimate("paradox", "impossible"), expected_paradox)

        expected_raid = (
            900000 * len(_RAID_WARDENS) * len(_RAID_ARENAS)
            * len(_RAID_ANOMALIES) * len(_RAID_DOCTRINES)
            * math.factorial(3) * 3 * 3 * 8 * 2
        )
        self.assertEqual(question_space_estimate("raid", "impossible"), expected_raid)
        from museum.arcade_session import _cipher_key_pool, _cipher_phrase_pool
        self.assertEqual(
            question_space_estimate("cipher", "initiate"),
            len(_cipher_phrase_pool(0)) * (6 + len(_cipher_key_pool(0))),
        )
        expected_raid_initiate = (
            900000 * len(_RAID_WARDENS) * len(_RAID_ARENAS)
            * 2 * math.factorial(3)
        )
        self.assertEqual(
            question_space_estimate("raid", "initiate"), expected_raid_initiate
        )

    def test_all_impossible_games_have_billions_of_theoretical_variants(self):
        for game in ("paradox", "fracture", "cipher", "raid"):
            with self.subTest(game=game):
                self.assertGreater(question_space_estimate(game, "impossible"), 1_000_000_000)

    def test_impossible_tier_requires_longer_written_proofs(self):
        paradox = generate_paradox_encounter("proof-depth", 0, "impossible")
        fracture = generate_fracture_encounter("proof-depth", 0, "impossible")
        cipher = generate_cipher_encounter("proof-depth", 0, "impossible")
        self.assertGreaterEqual(paradox.metadata["minimum_explanation_words"], 50)
        self.assertGreaterEqual(fracture.metadata["minimum_explanation_words"], 58)
        self.assertTrue(cipher.metadata["requires_explanation"])
        self.assertEqual(len(cipher.answer.split("-")[-1]), 5)

        raid = generate_raid_encounter("proof-depth", 0, "impossible")
        action_names = {0: "attack", 1: "defend", 2: "skill", 3: "interrupt"}
        multiplier = raid.metadata["protocol_multiplier"]
        offset = raid.metadata["protocol_offset"]
        decoded = {
            intent: action_names[(multiplier * (value - offset)) % 4]
            for intent, value in raid.metadata["encoded_protocol"].items()
        }
        self.assertEqual(decoded, raid.metadata["base_solution"])
        override = raid.metadata["response_override"]
        decoded[override[0]], decoded[override[1]] = decoded[override[1]], decoded[override[0]]
        self.assertEqual(decoded, raid.metadata["solution"])
        self.assertIsNotNone(raid.metadata["incident_code"])


class ArcadeCausalGraphLocalizationTests(unittest.TestCase):
    def test_branching_paradox_instructions_are_localized_without_changing_ids(self):
        encounter = generate_paradox_encounter("locale-graph", 0, "impossible")
        for locale in ("vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de"):
            with self.subTest(locale=locale):
                prompt = localize_arcade_prompt(locale, encounter.prompt)
                self.assertNotIn("ASTRAL PARADOX / CAUSAL GRAPH INVESTIGATION", prompt)
                self.assertNotIn("TASK: Identify the single claim", prompt)
                self.assertNotIn("Find the single reversed claim", prompt)
                self.assertIn("E-", prompt)
                for event in encounter.metadata["events"]:
                    self.assertIn(event, prompt)
                self.assertNotIn("archive events", prompt)
                self.assertNotIn("DISPUTED CLAIMS:", prompt)

    def test_fracture_boundary_and_raid_protocol_instructions_are_localized(self):
        fracture = generate_fracture_encounter("localized-fracture", 0, "impossible")
        raid = generate_raid_encounter("localized-raid", 0, "impossible")
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                fracture_prompt = localize_arcade_prompt(locale, fracture.prompt)
                raid_prompt = localize_arcade_prompt(locale, raid.prompt)
                self.assertNotIn("Boundary rule:", fracture_prompt)
                self.assertNotIn("Encoded doctrine protocol:", raid_prompt)
                self.assertNotIn("Decode each value with x = ", raid_prompt)


class ArcadeDifficultyTests(unittest.TestCase):
    def test_six_tiers_have_progressively_larger_sessions(self):
        self.assertEqual(
            [encounter_count(tier) for tier in DIFFICULTY_ENCOUNTERS],
            [3, 4, 5, 6, 7, 8],
        )

    def test_legacy_difficulty_values_remain_compatible(self):
        self.assertEqual(normalize_difficulty("easy"), "initiate")
        self.assertEqual(normalize_difficulty("medium"), "adept")
        self.assertEqual(normalize_difficulty("hard"), "expert")
        self.assertEqual(normalize_difficulty("impossible"), "impossible")
        self.assertEqual(normalize_difficulty("unknown"), "adept")


class ArcadePuzzleValidationTests(unittest.TestCase):
    def test_paradox_has_one_false_claim_and_a_real_branching_proof(self):
        def reachable(graph, start, goal):
            pending = [start]
            seen = set()
            while pending:
                node = pending.pop()
                if node == goal:
                    return True
                if node in seen:
                    continue
                seen.add(node)
                pending.extend(graph.get(node, ()))
            return False

        for seed in range(250):
            encounter = generate_paradox_encounter(seed, seed % 8)
            encounter.validate()
            self.assertEqual(len(encounter.options), 4)
            self.assertNotIn("\nEVENT INDEX:", encounter.prompt)
            for event in encounter.metadata["events"]:
                self.assertIn(event, encounter.prompt)
            graph = encounter.metadata["graph"]
            involved = set(graph)
            for targets in graph.values():
                involved.update(targets)
            self.assertEqual(involved, set(encounter.metadata["events"]))
            false_claims = []
            for statement in encounter.options:
                left, right = statement.replace(" occurred before ", "|").split("|")
                if reachable(graph, right, left):
                    false_claims.append(statement)
                else:
                    self.assertTrue(reachable(graph, left, right))
            self.assertEqual(false_claims, [encounter.answer])
            path = encounter.metadata["proof_path"]
            self.assertGreaterEqual(len(path), 3)
            self.assertEqual(encounter.answer, f"{path[-1]} occurred before {path[0]}")
            self.assertTrue(all(right in graph[left] for left, right in zip(path, path[1:])))
            self.assertTrue(set(path[1:-1]).issubset(set(encounter.metadata["required_intermediate_events"])))
            self.assertEqual(encounter.metadata["variant"], "branching_dag")

    def test_fracture_has_exactly_one_overload_across_both_limit_variants(self):
        seen_variants = set()
        for seed in range(500):
            encounter = generate_fracture_encounter(seed, seed % 8, "expert")
            encounter.validate()
            metadata = encounter.metadata
            capacity = int(metadata["capacity"])
            loads = metadata["loads"]
            bus_caps = metadata["bus_caps"]
            effective_limits = [
                min(capacity, int(bus_cap)) for bus_cap in bus_caps
            ]
            effective_loads = metadata["effective_loads"]
            self.assertEqual(
                sum(load > limit for load, limit in zip(effective_loads, effective_limits)),
                1,
            )
            self.assertEqual(len(encounter.options), 5)
            self.assertEqual(len(loads), 5)
            self.assertEqual(len(bus_caps), 5)
            self.assertIn(capacity, loads, "global-limit equality must be a safe boundary trap")
            self.assertIn(capacity - 1, loads, "one-below-global must remain safe")
            self.assertIn(metadata["variant"], {"dual_capacity_bus", "global_reactor_limit"})
            self.assertEqual(metadata["proof_contract_version"], 6)
            seen_variants.add(metadata["variant"])

            overload = int(metadata["overloaded_index"])
            if metadata["variant"] == "dual_capacity_bus":
                self.assertGreater(effective_loads[overload], bus_caps[overload])
                self.assertLessEqual(effective_loads[overload], capacity)
                self.assertTrue(any(
                    int(bus_caps[pos]) < capacity
                    for pos in range(len(bus_caps)) if pos != overload
                ))
            else:
                self.assertGreater(effective_loads[overload], capacity)
                self.assertEqual(bus_caps[overload], capacity)

            self.assertEqual(
                sum(option == encounter.answer for option in encounter.options),
                1,
            )
        self.assertEqual(seen_variants, {"dual_capacity_bus", "global_reactor_limit"})
    def test_paradox_and_fracture_complexity_scale_with_all_six_tiers(self):
        for rank, tier in enumerate(DIFFICULTY_ENCOUNTERS):
            paradox = generate_paradox_encounter("tier-scale", rank, tier)
            fracture = generate_fracture_encounter("tier-scale", rank, tier)
            self.assertEqual(len(paradox.metadata["events"]), 4 + rank)
            self.assertEqual(paradox.metadata["witness_depth"], 2 + rank)
            self.assertEqual(paradox.metadata["variant"], "branching_dag")
            expected_fracture_links = 3 + rank
            self.assertEqual(len(fracture.metadata["loads"]), expected_fracture_links)
            expected_options = (
                2
                if rank == 0 and fracture.metadata.get("task_form") == "single_link_check"
                else expected_fracture_links
            )
            self.assertEqual(len(fracture.options), expected_options)
            self.assertEqual(len(fracture.metadata["bus_caps"]), expected_fracture_links)
            self.assertEqual(
                sum(
                    load > min(fracture.metadata["capacity"], bus_cap)
                    for load, bus_cap in zip(
                        fracture.metadata["effective_loads"], fracture.metadata["bus_caps"],
                    )
                ),
                1,
            )
            self.assertEqual(fracture.metadata["proof_contract_version"], 6)

    def test_cipher_varies_shift_direction_without_breaking_reversibility(self):
        signs = set()
        for seed in range(100):
            encounter = generate_cipher_encounter(seed, seed % 8, "impossible")
            signs.add(encounter.metadata["caesar_shift"] > 0)
            self.assertEqual(
                decrypt_cipher_signal(
                    encounter.metadata["ciphertext"],
                    encounter.metadata["key"],
                    encounter.metadata["caesar_shift"],
                    encounter.metadata.get("key_offset", 0),
                    encounter.metadata.get("rail_fence_rails", 0),
                ),
                encounter.metadata["plaintext"],
            )
        self.assertEqual(signs, {True, False})

    def test_cipher_is_deterministic_and_has_a_layered_reversible_signal(self):
        for tier in DIFFICULTY_ENCOUNTERS:
            for seed in range(50):
                encounter = generate_cipher_encounter(seed, seed % 8, tier)
                encounter.validate()
                self.assertEqual(encounter.mechanic, "layered_vigenere_caesar")
                self.assertEqual(len(encounter.metadata["key"]), encounter.metadata["key_length"])
                rank = tuple(DIFFICULTY_ENCOUNTERS).index(tier)
                cipher_mode = encounter.metadata.get("cipher_mode")
                if cipher_mode == "caesar_only":
                    self.assertEqual(encounter.metadata["key"], "A")
                else:
                    self.assertGreaterEqual(len(encounter.metadata["key"]), 3 + rank)
                answer_letters = sum(char.isalpha() for char in encounter.answer)
                minimum_letters = (4, 8, 12, 13, 15, 17)[rank]
                maximum_letters = (7, 12, 20, 24, 28, 32)[rank]
                self.assertGreaterEqual(answer_letters, minimum_letters)
                self.assertLessEqual(answer_letters, maximum_letters)
                if rank == 0 and cipher_mode == "vigenere_only":
                    self.assertTrue(encounter.metadata["key_disclosed"])
                self.assertEqual(
                    decrypt_cipher_signal(
                        encounter.metadata["ciphertext"],
                        encounter.metadata["key"],
                        encounter.metadata["caesar_shift"],
                        encounter.metadata.get("key_offset", 0),
                        encounter.metadata.get("rail_fence_rails", 0),
                    ),
                    encounter.answer,
                )
                self.assertIn(encounter.answer, encounter.options)
                self.assertEqual(
                    generate_cipher_encounter(seed, seed % 8, tier),
                    encounter,
                )

    def test_cipher_alignment_modifier_scales_and_localizes_in_all_six_languages(self):
        locales = {
            "vi": ("Khóa bắt đầu tại vị trí", "Hãy nêu vị trí bắt đầu của khóa trong phần chứng minh."),
            "ja": ("鍵の開始位置：", "証明では鍵の開始位置も明記してください。"),
            "zh-CN": ("密钥起始位置：", "请在证明中说明密钥的起始位置。"),
            "hi": ("कुंजी का आरंभिक स्थान:", "प्रमाण में कुंजी का आरंभिक स्थान भी बताएँ।"),
            "ko": ("키 시작 위치:", "증명에 키의 시작 위치도 명시하세요."),
        }
        for rank, tier in enumerate(DIFFICULTY_ENCOUNTERS):
            encounter = generate_cipher_encounter("alignment-locale-sweep", rank, tier)
            offset = int(encounter.metadata["key_offset"])
            self.assertEqual(offset, 0 if rank < 2 else offset % len(encounter.metadata["key"]))
            self.assertEqual(
                decrypt_cipher_signal(
                    encounter.metadata["ciphertext"], encounter.metadata["key"],
                    encounter.metadata["caesar_shift"], offset,
                    encounter.metadata.get("rail_fence_rails", 0),
                ),
                encounter.answer,
            )
            if rank >= 2:
                self.assertIn(f"position {offset + 1}", encounter.prompt)
                for locale, (translated_label, translated_proof_rule) in locales.items():
                    localized = localize_arcade_prompt(locale, encounter.prompt)
                    self.assertIn(translated_label, localized)
                    if rank >= 3:
                        self.assertNotIn(translated_proof_rule, localized)
                        self.assertNotIn("State the key alignment position", localized)
                    self.assertIn(str(offset + 1), localized)
                    self.assertNotIn("Key alignment", localized)
                    self.assertNotIn("wrap through the key", localized)
        impossible = generate_cipher_encounter("alignment-certificate-locale", 0, "impossible")
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            localized = localize_arcade_prompt(locale, impossible.prompt)
            self.assertNotIn("KEY_OFFSET=...", localized)
            self.assertNotIn("On a separate line", localized)

    def test_entry_tier_is_genuinely_introductory_across_all_four_engines(self):
        paradox = generate_paradox_encounter("tier-contract", 0, "initiate")
        fracture = generate_fracture_encounter("tier-contract", 0, "initiate")
        cipher = generate_cipher_encounter("tier-contract", 0, "initiate")
        raid = generate_raid_encounter("tier-contract", 0, "initiate")

        self.assertFalse(paradox.metadata["requires_explanation"])
        self.assertEqual(paradox.metadata["minimum_explanation_words"], 0)
        if fracture.metadata.get("task_form") == "single_link_check":
            self.assertEqual(fracture.options, ("SAFE", "OVERLOADED"))
        else:
            self.assertEqual(len(fracture.options), 3)
        self.assertEqual(fracture.metadata["variant"], "global_reactor_limit")
        self.assertFalse(fracture.metadata["requires_explanation"])
        self.assertEqual(fracture.metadata["minimum_explanation_words"], 0)
        if fracture.metadata.get("task_form") == "single_link_check":
            self.assertIn("Check the marked link only.", fracture.prompt)
        else:
            self.assertTrue(
                "compare LOAD with that one limit" in fracture.prompt
                or "how many links have LOAD" in fracture.prompt
            )
        easy_fracture_session = build_session("fracture", "initiate", "tier-contract")
        self.assertTrue(easy_fracture_session.submit(easy_fracture_session.current.answer)["correct"])
        self.assertIn(cipher.metadata["cipher_mode"], {"caesar_only", "vigenere_only"})
        self.assertEqual(cipher.metadata["rail_fence_rails"], 0)
        self.assertEqual(cipher.metadata.get("key_offset", 0), 0)
        cipher_letters = sum(char.isalpha() for char in cipher.metadata["plaintext"])
        self.assertGreaterEqual(cipher_letters, 4)
        self.assertLessEqual(cipher_letters, 7)
        if cipher.metadata["cipher_mode"] == "vigenere_only":
            self.assertTrue(cipher.metadata["key_disclosed"])
        self.assertNotIn("Environmental anomaly:", raid.prompt)
        self.assertIsNone(raid.metadata["anomaly"])
        self.assertIn(raid.metadata["doctrine"], {"Fortress Counter", "Disruption Breach"})
        self.assertIn("BEGINNER KEY:", raid.prompt)
        self.assertEqual(raid.metadata["boss_hp"], 56)
        self.assertEqual(raid.metadata["turns"], 3)

    def test_initiate_remains_beginner_friendly_across_a_seed_matrix(self):
        for seed in range(32):
            with self.subTest(seed=seed):
                paradox = generate_paradox_encounter(f"easy-matrix-{seed}", 0, "initiate")
                self.assertEqual(len(paradox.metadata["events"]), 4)
                self.assertEqual(paradox.metadata["witness_depth"], 2)
                self.assertLessEqual(paradox.metadata["edge_count"], 3)
                self.assertFalse(paradox.metadata.get("unverified_reports"))
                self.assertIsNone(paradox.metadata.get("relay_window"))
                self.assertFalse(paradox.metadata["requires_explanation"])

                fracture = generate_fracture_encounter(f"easy-matrix-{seed}", 0, "initiate")
                self.assertEqual(len(fracture.metadata["loads"]), 3)
                self.assertIn(fracture.metadata["task_form"], {"overload_scan", "single_link_check"})
                self.assertIsNone(fracture.metadata["boundary_index"])
                self.assertEqual(fracture.metadata["phase_surcharge"], 0)
                self.assertEqual(fracture.metadata["bus_caps"], [fracture.metadata["capacity"]] * 3)
                overload = fracture.metadata["overloaded_index"]
                for index, effective_load in enumerate(fracture.metadata["effective_loads"]):
                    if index == overload:
                        self.assertGreater(effective_load, fracture.metadata["capacity"] + 3)
                    else:
                        self.assertLessEqual(effective_load, fracture.metadata["capacity"] - 10)
                self.assertFalse(fracture.metadata["requires_explanation"])

                cipher = generate_cipher_encounter(f"easy-matrix-{seed}", 0, "initiate")
                self.assertIn(cipher.metadata["cipher_mode"], {"caesar_only", "vigenere_only"})
                self.assertEqual(cipher.metadata["rail_fence_rails"], 0)
                letters = sum(char.isalpha() for char in cipher.metadata["plaintext"])
                self.assertGreaterEqual(letters, 4)
                self.assertLessEqual(letters, 7)
                self.assertLessEqual(abs(cipher.metadata["caesar_shift"]), 3)
                if cipher.metadata["cipher_mode"] == "vigenere_only":
                    self.assertTrue(cipher.metadata["key_disclosed"])
                self.assertFalse(cipher.metadata["requires_explanation"])

                raid = generate_raid_encounter(f"easy-matrix-{seed}", 0, "initiate")
                self.assertIn(raid.metadata["doctrine"], {"Fortress Counter", "Disruption Breach"})
                self.assertEqual(raid.metadata["boss_hp"], 56)
                self.assertEqual(raid.metadata["required_correct_strikes"], 2)
                self.assertIsNone(raid.metadata["response_override"])
                self.assertIsNone(raid.metadata["encoded_protocol"])
                self.assertNotIn("Environmental anomaly:", raid.prompt)
                self.assertIsNone(raid.metadata["anomaly"])
                expected_key = (
                    f"BEGINNER KEY: CHARGE → {raid.metadata['solution']['CHARGE'].upper()}; "
                    f"GUARD → {raid.metadata['solution']['GUARD'].upper()}; "
                    f"CHANNEL → {raid.metadata['solution']['CHANNEL'].upper()}."
                )
                self.assertIn(expected_key, raid.prompt)
                state = {
                    "turn": 0, "boss_hp": raid.metadata["boss_hp"],
                    "player_hp": raid.metadata["player_hp"],
                    "energy": raid.metadata["energy"],
                    "coordinate_bonus": False, "log": [],
                }
                for intent in raid.metadata["intents"][:2]:
                    action = raid.metadata["solution"][intent]
                    state = resolve_raid_turn(
                        raid, state, action, targeted=(action == "attack"),
                    )
                self.assertTrue(state["victory"])
                self.assertEqual(state["turn"], 2)

    def test_initiate_guidance_and_raid_key_are_localized_in_all_core_languages(self):
        locales = ("vi", "ja", "zh-CN", "hi", "ko")
        fracture = generate_fracture_encounter("easy-localized-hints", 0, "initiate")
        hint_texts = (
            fracture.observation_hint,
            fracture.reasoning_hint,
            fracture.guidance_hint,
        )
        for locale in locales:
            with self.subTest(locale=locale):
                for english in hint_texts:
                    self.assertNotEqual(localize_arcade_prompt(locale, english), english)

        found_keys = set()
        for seed in range(128):
            raid = generate_raid_encounter(f"easy-localized-raid-{seed}", 0, "initiate")
            key = next(line for line in raid.prompt.splitlines() if line.startswith("BEGINNER KEY:"))
            found_keys.add(key)
            for locale in locales:
                localized = localize_arcade_prompt(locale, key)
                self.assertNotEqual(localized, key, (locale, key))
            if len(found_keys) == 2:
                break
        self.assertEqual(len(found_keys), 2)

    def test_initiate_does_not_escalate_with_optional_adaptive_stretch(self):
        session = build_session("paradox", "initiate", "initiate-no-stretch")
        for _ in range(2):
            self.assertIsNotNone(session.current)
            self.assertTrue(session.submit(session.current.answer)["correct"])
            self.assertEqual(session.adaptive_mode, "steady")
        self.assertEqual(session.adaptive_first_try_streak, 2)

    def test_difficulty_growth_is_gradual_and_solver_safe_for_all_engines(self):
        tiers = tuple(DIFFICULTY_ENCOUNTERS)
        paradox = [generate_paradox_encounter("tier-growth", i, tier) for i, tier in enumerate(tiers)]
        fracture = [generate_fracture_encounter("tier-growth", i, tier) for i, tier in enumerate(tiers)]
        cipher = [generate_cipher_encounter("tier-growth", i, tier) for i, tier in enumerate(tiers)]
        raid = [generate_raid_encounter("tier-growth", i, tier) for i, tier in enumerate(tiers)]

        self.assertEqual([len(item.metadata["events"]) for item in paradox],
                         sorted(len(item.metadata["events"]) for item in paradox))
        expected_fracture_options = [
            2 if fracture[0].metadata.get("task_form") == "single_link_check" else 3,
            4, 5, 6, 7, 8,
        ]
        self.assertEqual(
            [len(item.options) for item in fracture], expected_fracture_options
        )
        self.assertEqual(
            [item.metadata["minimum_plaintext_letters"] for item in cipher],
            sorted(item.metadata["minimum_plaintext_letters"] for item in cipher),
        )
        self.assertEqual(
            [item.metadata["maximum_plaintext_letters"] for item in cipher],
            [7, 12, 20, 24, 28, 32],
        )
        self.assertEqual(
            [item.metadata["minimum_plaintext_letters"] for item in cipher],
            [4, 8, 12, 13, 15, 17],
        )
        self.assertEqual([item.metadata["tier_rank"] for item in raid], list(range(6)))
        for item in (*paradox, *fracture, *cipher, *raid):
            item.validate()
        for item in cipher:
            self.assertEqual(
                decrypt_cipher_signal(
                    item.metadata["ciphertext"], item.metadata["key"],
                    item.metadata["caesar_shift"], item.metadata.get("key_offset", 0),
                    item.metadata.get("rail_fence_rails", 0),
                ),
                item.metadata["plaintext"],
            )

    def test_entry_tier_does_not_require_written_proofs_or_hidden_rules(self):
        paradox = generate_paradox_encounter("easy-contract", 0, "initiate")
        fracture = generate_fracture_encounter("easy-contract", 0, "initiate")
        self.assertFalse(paradox.metadata["requires_explanation"])
        self.assertFalse(fracture.metadata["requires_explanation"])
        self.assertNotIn("RELAY WINDOW", paradox.prompt)
        self.assertNotIn("UNVERIFIED REPORTS", paradox.prompt)
        self.assertNotIn("PHASE:", fracture.prompt)
        self.assertIn("INITIATE RULE", fracture.prompt)

    def test_raid_question_seeds_cover_multiple_doctrine_families(self):
        doctrines = {
            generate_raid_encounter(seed, seed % 8, "expert").metadata["doctrine"]
            for seed in range(100)
        }
        self.assertGreaterEqual(len(doctrines), 3)

    def test_adept_raid_requires_all_three_correct_responses(self):
        for seed in range(64):
            with self.subTest(seed=seed):
                encounter = generate_raid_encounter(f"adept-three-hit-{seed}", 0, "adept")
                state = {
                    "turn": 0, "boss_hp": encounter.metadata["boss_hp"],
                    "player_hp": encounter.metadata["player_hp"],
                    "energy": encounter.metadata["energy"],
                    "coordinate_bonus": False, "log": [],
                }
                for intent in encounter.metadata["intents"][:2]:
                    action = encounter.metadata["solution"][intent]
                    state = resolve_raid_turn(
                        encounter, state, action, targeted=(action == "attack"),
                    )
                self.assertFalse(state["victory"])
                self.assertGreater(state["boss_hp"], 0)
                intent = encounter.metadata["intents"][2]
                action = encounter.metadata["solution"][intent]
                state = resolve_raid_turn(
                    encounter, state, action, targeted=(action == "attack"),
                )
                self.assertTrue(state["victory"])

    def test_raid_has_a_solvable_three_intent_cycle(self):
        for tier in DIFFICULTY_ENCOUNTERS:
            for seed in range(100):
                encounter = generate_raid_encounter(seed, seed % 8, tier)
                encounter.validate()
                self.assertEqual(set(encounter.metadata["intents"]), {"CHARGE", "GUARD", "CHANNEL"})
                if tier == "initiate":
                    self.assertEqual(encounter.metadata["boss_hp"], 56)
                    self.assertEqual(encounter.metadata["required_correct_strikes"], 2)
                else:
                    self.assertGreater(encounter.metadata["boss_hp"], 38 + 34)
                    self.assertLessEqual(encounter.metadata["boss_hp"], 96 + 5 * 2 + 2)
                    self.assertEqual(encounter.metadata["required_correct_strikes"], 3)
                self.assertEqual(encounter.metadata["turns"], 3)
                self.assertIn(encounter.metadata["doctrine"], {
                    "Fortress Counter", "Disruption Breach",
                    "Overload Reversal", "Precision Guard",
                })
                self.assertEqual(set(encounter.metadata["solution"]), {"CHARGE", "GUARD", "CHANNEL"})
                self.assertEqual(list(encounter.metadata["solution"].values()).count("skill"), 1)
                if tuple(DIFFICULTY_ENCOUNTERS).index(tier) >= 2:
                    pair = encounter.metadata["response_override"]
                    self.assertEqual(len(pair), 2)
                    adjusted = dict(encounter.metadata["base_solution"])
                    adjusted[pair[0]], adjusted[pair[1]] = adjusted[pair[1]], adjusted[pair[0]]
                    self.assertEqual(adjusted, encounter.metadata["solution"])
                    self.assertEqual(encounter.metadata["rule_modifier"], "response_exchange")
                else:
                    self.assertIsNone(encounter.metadata["response_override"])
                    self.assertEqual(encounter.metadata["base_solution"], encounter.metadata["solution"])

    def test_every_raid_phase_has_a_valid_three_turn_winning_strategy(self):
        for tier in DIFFICULTY_ENCOUNTERS:
            for seed in range(100):
                encounter = generate_raid_encounter(seed, seed % 8, tier)
                state = {
                    "boss_hp": encounter.metadata["boss_hp"],
                    "player_hp": encounter.metadata["player_hp"],
                    "energy": encounter.metadata["energy"],
                    "turn": 0,
                    "coordinate_bonus": False,
                    "log": [],
                }
                for intent in encounter.metadata["intents"]:
                    action = encounter.metadata["solution"][intent]
                    state = resolve_raid_turn(
                        encounter, state, action, targeted=(action == "attack"),
                    )
                    if state["finished"]:
                        break
                self.assertTrue(state["victory"], (tier, seed, encounter.metadata, state))

    def test_raid_initiate_can_defeat_the_warden_after_two_correct_strikes(self):
        for seed in range(100):
            encounter = generate_raid_encounter(seed, seed % 8, "initiate")
            state = {
                "boss_hp": encounter.metadata["boss_hp"],
                "player_hp": encounter.metadata["player_hp"],
                "energy": encounter.metadata["energy"],
                "turn": 0,
                "coordinate_bonus": False,
                "log": [],
            }
            for intent in encounter.metadata["intents"][:2]:
                action = encounter.metadata["solution"][intent]
                state = resolve_raid_turn(
                    encounter, state, action, targeted=(action == "attack"),
                )
            self.assertTrue(state["victory"], (seed, encounter.metadata, state))
            self.assertEqual(state["turn"], 2)

    def test_phone_raid_has_a_winning_route_at_every_tier(self):
        for tier in DIFFICULTY_ENCOUNTERS:
            for seed in range(100):
                encounter = generate_raid_encounter(seed, seed % 8, tier)
                state = {
                    "boss_hp": encounter.metadata["boss_hp"],
                    "player_hp": encounter.metadata["player_hp"],
                    "energy": encounter.metadata["energy"],
                    "turn": 0,
                    "coordinate_bonus": True,
                    "log": [],
                }
                for intent in encounter.metadata["intents"]:
                    action = encounter.metadata["solution"][intent]
                    state = resolve_raid_turn(
                        encounter,
                        state,
                        action,
                        targeted=(action == "attack"),
                    )
                    if state["finished"]:
                        break
                self.assertTrue(state["victory"], (tier, seed, encounter.metadata, state))

    def test_raid_missed_telegraph_damage_scales_by_tier(self):
        for rank, tier in enumerate(DIFFICULTY_ENCOUNTERS):
            encounter = generate_raid_encounter("raid-punishment", rank, tier)
            turn = encounter.metadata["intents"].index("CHARGE")
            state = {
                "boss_hp": 200,
                "player_hp": 100,
                "energy": 2,
                "turn": turn,
                "coordinate_bonus": False,
                "log": [],
            }
            wrong_action = next(
                action for action in ("attack", "defend", "skill", "interrupt")
                if action != encounter.metadata["solution"]["CHARGE"]
            )
            result = resolve_raid_turn(
                encounter, state, wrong_action, targeted=(wrong_action == "attack"),
            )
            self.assertEqual(result["player_hp"], 100 - (25 + rank * 4))

    def test_raid_coordinate_bonus_applies_once_to_the_next_strike(self):
        encounter = generate_raid_encounter("coordinate-bonus", 0, "expert")
        guard_turn = encounter.metadata["intents"].index("GUARD")
        state = {
            "boss_hp": 100,
            "player_hp": 100,
            "energy": 2,
            "turn": guard_turn,
            "coordinate_bonus": True,
            "log": [],
        }
        action = encounter.metadata["solution"]["GUARD"]
        result = resolve_raid_turn(
            encounter, state, action, targeted=(action == "attack"),
        )
        base_damage = {"attack": 40, "defend": 28, "skill": 46, "interrupt": 36}[action]
        self.assertEqual(result["boss_hp"], 100 - base_damage - 8)
        self.assertFalse(result["coordinate_bonus"])

    def test_raid_resolver_rejects_invalid_or_unsafe_actions(self):
        encounter = generate_raid_encounter("raid-invalid", 0, "adept")
        state = {
            "boss_hp": encounter.metadata["boss_hp"],
            "player_hp": encounter.metadata["player_hp"],
            "energy": 0,
            "turn": 0,
            "coordinate_bonus": False,
            "log": [],
        }
        with self.assertRaises(ValueError):
            resolve_raid_turn(encounter, state, "attack", targeted=False)
        with self.assertRaises(ValueError):
            resolve_raid_turn(encounter, state, "skill", targeted=True)

    def test_seeded_generation_is_reproducible(self):
        self.assertEqual(
            generate_paradox_encounter("stable", 2),
            generate_paradox_encounter("stable", 2),
        )
        self.assertEqual(
            generate_fracture_encounter("stable", 2),
            generate_fracture_encounter("stable", 2),
        )


class ArcadeCheckpointContractVersionTests(unittest.TestCase):
    def test_new_sessions_checkpoint_both_contract_versions(self):
        session = build_session("fracture", "expert", "contract-version-current")
        checkpoint = session.to_checkpoint()

        self.assertEqual(session.generator_version, ARCADE_GENERATOR_VERSION)
        self.assertEqual(session.answer_contract_version, ARCADE_ANSWER_CONTRACT_VERSION)
        self.assertEqual(checkpoint["generator_version"], ARCADE_GENERATOR_VERSION)
        self.assertEqual(checkpoint["answer_contract_version"], ARCADE_ANSWER_CONTRACT_VERSION)

    def test_legacy_session_checkpoint_defaults_to_v1_without_regenerating_encounters(self):
        session = build_session("cipher", "master", "contract-version-legacy")
        checkpoint = session.to_checkpoint()
        expected_prompts = [item.prompt for item in session.encounters]
        checkpoint.pop("generator_version")
        checkpoint.pop("answer_contract_version")

        restored = ArcadeSession.from_checkpoint(checkpoint)

        self.assertEqual(restored.generator_version, 1)
        self.assertEqual(restored.answer_contract_version, 1)
        self.assertEqual([item.prompt for item in restored.encounters], expected_prompts)
        self.assertEqual(restored.to_checkpoint()["generator_version"], 1)
        self.assertEqual(restored.to_checkpoint()["answer_contract_version"], 1)

    def test_unknown_future_contract_versions_fail_closed(self):
        session = build_session("raid", "expert", "contract-version-future")
        checkpoint = session.to_checkpoint()
        checkpoint["generator_version"] = ARCADE_GENERATOR_VERSION + 1
        with self.assertRaisesRegex(ValueError, "generator version"):
            ArcadeSession.from_checkpoint(checkpoint)

        checkpoint = session.to_checkpoint()
        checkpoint["answer_contract_version"] = ARCADE_ANSWER_CONTRACT_VERSION + 1
        with self.assertRaisesRegex(ValueError, "answer contract version"):
            ArcadeSession.from_checkpoint(checkpoint)

    def test_view_checkpoint_carries_contract_versions_and_rejects_mismatches(self):
        view = ArcadeSessionView(
            SimpleNamespace(), 123, "en", "raid",
            build_session("raid", "expert", "view-contract-version"),
            reward=30, reward_eligible=True,
        )
        checkpoint = view.to_checkpoint()
        self.assertEqual(checkpoint["generator_version"], ARCADE_GENERATOR_VERSION)
        self.assertEqual(checkpoint["answer_contract_version"], ARCADE_ANSWER_CONTRACT_VERSION)

        mismatched = dict(checkpoint)
        mismatched["answer_contract_version"] = 1
        with self.assertRaisesRegex(ValueError, "answer_contract_version mismatch"):
            ArcadeSessionView.from_checkpoint(SimpleNamespace(), mismatched)

    def test_raid_carryover_damage_survives_view_checkpoint_roundtrip(self):
        view = ArcadeSessionView(
            SimpleNamespace(), 123, "en", "raid",
            build_session("raid", "expert", "raid-carryover-checkpoint"),
            reward=30, reward_eligible=True,
        )
        view.raid_pending_damage = 12
        checkpoint = view.to_checkpoint()
        restored = ArcadeSessionView.from_checkpoint(SimpleNamespace(), checkpoint)
        self.assertEqual(restored.raid_pending_damage, 12)
        self.assertIn("12", restored._state_detail(restored.session.current))

    def test_legacy_view_checkpoint_without_version_fields_remains_resumable(self):
        view = ArcadeSessionView(
            SimpleNamespace(), 123, "en", "raid",
            build_session("raid", "expert", "view-contract-version-legacy"),
            reward=30, reward_eligible=True,
        )
        checkpoint = view.to_checkpoint()
        checkpoint.pop("generator_version")
        checkpoint.pop("answer_contract_version")
        checkpoint["session"].pop("generator_version")
        checkpoint["session"].pop("answer_contract_version")

        restored = ArcadeSessionView.from_checkpoint(SimpleNamespace(), checkpoint)

        self.assertEqual(restored.session.generator_version, 1)
        self.assertEqual(restored.session.answer_contract_version, 1)
        self.assertEqual(restored.session.current.prompt, view.session.current.prompt)


class ArcadeSessionStateTests(unittest.TestCase):
    def test_session_requires_the_correct_encounter_count(self):
        encounters = tuple(generate_paradox_encounter("count", i) for i in range(3))
        ArcadeSession("paradox", "initiate", "count", encounters)
        with self.assertRaises(ValueError):
            ArcadeSession("paradox", "adept", "count", encounters)

    def test_wrong_answer_does_not_advance_and_correct_answer_does(self):
        session = build_session("paradox", "initiate", "progress")
        first = session.current
        wrong = next(option for option in first.options if option != first.answer)
        result = session.submit(wrong)
        self.assertFalse(result["correct"])
        self.assertEqual(session.current_index, 0)
        self.assertEqual(session.wrong_answers, 1)

        result = session.submit(_valid_submission(first))
        self.assertTrue(result["correct"])
        self.assertEqual(session.current_index, 1)
        self.assertFalse(session.finished)

    def test_hint_tiers_reduce_performance_score_but_not_the_ap_reward_basis(self):
        session = build_session("paradox", "initiate", "hint-score-penalty")
        base = session.summary()
        self.assertEqual(base["performance_score"], base["encounters_total"] * 1000)

        for tier, penalty in (("observation", 25), ("reasoning", 50), ("guidance", 100)):
            result = session.use_hint(tier)
            self.assertTrue(result["accepted"])
            self.assertEqual(
                session.summary()["performance_score"],
                base["performance_score"] - sum((25, 50, 100)[:("observation", "reasoning", "guidance").index(tier) + 1]),
            )
        self.assertEqual(session.summary()["hint_penalty"], 175)
        # AP is computed from completed correct encounters in ArcadeSessionView,
        # not from performance_score or hint_penalty.
        self.assertEqual(session.summary()["correct_answers"], 0)
        self.assertEqual(session.summary()["performance_score"], base["performance_score"] - 175)

    def test_hint_tiers_are_once_per_encounter_not_once_per_session(self):
        session = build_session("fracture", "initiate", "hints")
        first = session.use_hint("observation")
        self.assertTrue(first["accepted"])
        self.assertEqual(session.use_hint("observation")["reason"], "hint_already_used")
        session.submit(_valid_submission(session.current))
        second = session.use_hint("observation")
        self.assertTrue(second["accepted"])
        self.assertEqual(session.summary()["hints_used"], 2)

    def test_final_correct_answer_finishes_session_and_locks_further_input(self):
        session = build_session("paradox", "initiate", "finish")
        for _ in range(3):
            self.assertIsNotNone(session.current)
            session.submit(_valid_submission(session.current))
        self.assertTrue(session.finished)
        self.assertIsNone(session.current)
        self.assertEqual(
            session.submit("anything")["reason"],
            "session_finished",
        )

    def test_cipher_and_raid_sessions_use_their_dedicated_engines(self):
        for game in ("cipher", "raid"):
            session = build_session(game, "master", f"{game}-seed")
            self.assertEqual(len(session.encounters), 6)
            self.assertTrue(all(item.game == game for item in session.encounters))
            self.assertTrue(all(item.answer in item.options for item in session.encounters))
            expected = "layered_vigenere_caesar" if game == "cipher" else "three_turn_boss_phase"
            self.assertTrue(all(item.mechanic == expected for item in session.encounters))


class ArcadeDiscordViewTests(unittest.TestCase):
    class FakeCog:
        async def _interaction_allowed(self, interaction):
            return True

        async def _activity_file_async(self, *args, **kwargs):
            return None

    class FakeResponse:
        def __init__(self):
            self.sent = []
            self.done = False

        def is_done(self):
            return self.done

        async def send_message(self, content, **kwargs):
            self.sent.append((content, kwargs))
            self.done = True

        async def defer(self, **kwargs):
            self.done = True

    def _interaction(self, user_id):
        async def edit_original_response(**kwargs):
            return None

        return SimpleNamespace(
            user=SimpleNamespace(id=user_id),
            response=self.FakeResponse(),
            edit_original_response=edit_original_response,
        )

    def test_arcade_embed_keeps_a_readable_question_fallback_on_pc_and_phone(self):
        cases = (
            ("paradox", "memory"),
            ("fracture", "expedition"),
            ("cipher", "cipher"),
            ("raid", "raid"),
        )
        for game, record_key in cases:
            session = build_session(game, "initiate", f"embed-fallback-{game}")
            expected_first_line = build_text("vi", session.current.prompt).splitlines()[0]
            for phone_mode in (False, True):
                with self.subTest(game=game, phone_mode=phone_mode):
                    view = ArcadeSessionView(
                        self.FakeCog(), 123, "vi", record_key, session,
                        reward=30, reward_eligible=True, phone_mode=phone_mode,
                    )
                    embed = view._embed()
                    self.assertIsNotNone(embed.description)
                    self.assertIn(expected_first_line, embed.description)
                    self.assertLessEqual(len(embed.description), 4096)


    def test_arcade_embed_clips_extremely_long_question_without_breaking_fallback(self):
        session = build_session("cipher", "impossible", "long-embed-fallback")
        session.encounters = (
            replace(session.current, prompt="LONG-PROMPT " * 1000),
            *session.encounters[1:],
        )
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "cipher", session,
            reward=30, reward_eligible=True, phone_mode=True,
        )
        embed = view._embed()
        self.assertLessEqual(len(embed.description), 4096)
        self.assertIn("LONG-PROMPT", embed.description)
        self.assertTrue(embed.description.endswith("…") or len(embed.description) < 3000)


    def test_image_banner_replaces_embed_fallback_without_duplicate_text(self):
        embed = discord.Embed(title="ASTRAL ARCADE", description="Question fallback")
        ArcadeSessionView._attach_visual(embed, object())
        self.assertIsNone(embed.description)
        self.assertEqual(embed.image.url, "attachment://astral_arcade.png")
        ArcadeSessionView._attach_visual(embed, None)
        self.assertIsNone(embed.description)
        self.assertEqual(embed.image.url, "attachment://astral_arcade.png")


    def test_arcade_view_rejects_non_owner_interactions(self):
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "memory",
            build_session("paradox", "initiate", "owner-check"),
            reward=10, phone_mode=True,
        )
        interaction = self._interaction(999)
        self.assertFalse(asyncio.run(view._authorized(interaction)))
        self.assertEqual(len(interaction.response.sent), 1)
        self.assertTrue(interaction.response.sent[0][1]["ephemeral"])

    def test_paradox_origin_scan_uses_direct_written_answer_on_pc_and_phone(self):
        session = None
        for seed_index in range(128):
            candidate = build_session(
                "paradox", "initiate", f"paradox-origin-ui-{seed_index}"
            )
            origin_index = next((
                index for index, item in enumerate(candidate.encounters)
                if item.metadata.get("reasoning_archetype") == "origin_node_identification"
            ), None)
            if origin_index is not None:
                encounters = list(candidate.encounters)
                encounters[0], encounters[origin_index] = encounters[origin_index], encounters[0]
                candidate.encounters = tuple(encounters)
                candidate.current_index = 0
                candidate.correct_answers = 0
                candidate.results = []
                session = candidate
                break
        self.assertIsNotNone(session, "seed sweep should expose an origin-node task")
        self.assertFalse(session.current.metadata["requires_explanation"])

        for phone_mode in (False, True):
            with self.subTest(phone_mode=phone_mode):
                view = ArcadeSessionView(
                    self.FakeCog(), 123, "en", "memory", session,
                    reward=30, reward_eligible=True, phone_mode=phone_mode,
                )
                buttons = {
                    item.label: item for item in view.children
                    if isinstance(item, discord.ui.Button)
                }
                self.assertIn("Written Answer", buttons)
                self.assertFalse(buttons["Written Answer"].disabled)
                self.assertFalse(any(
                    isinstance(item, discord.ui.Select) for item in view.children
                ))
                self.assertNotIn("Compare Pinned", buttons)
                self.assertNotIn("Pin Claim", buttons)


    def test_paradox_origin_scan_can_submit_without_claim_comparison(self):
        session = None
        for seed_index in range(128):
            candidate = build_session(
                "paradox", "initiate", f"paradox-origin-submit-{seed_index}"
            )
            origin_index = next((
                index for index, item in enumerate(candidate.encounters)
                if item.metadata.get("reasoning_archetype") == "origin_node_identification"
            ), None)
            if origin_index is not None:
                encounters = list(candidate.encounters)
                encounters[0], encounters[origin_index] = encounters[origin_index], encounters[0]
                candidate.encounters = tuple(encounters)
                candidate.current_index = 0
                candidate.correct_answers = 0
                candidate.results = []
                session = candidate
                break
        self.assertIsNotNone(session, "seed sweep should expose an origin-node task")
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "memory", session,
            reward=30, reward_eligible=True, phone_mode=True,
        )
        interaction = self._interaction(123)
        asyncio.run(view.submit_answer(interaction, session.current.answer))
        self.assertEqual(session.attempts, 1)
        self.assertEqual(session.correct_answers, 1)
        self.assertFalse(view.paradox_compared)
        self.assertEqual(session.current_index, 1)


    def test_paradox_server_rejects_stale_or_uncompared_written_submissions(self):
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "memory",
            build_session("paradox", "initiate", "paradox-server-proof-gate"),
            reward=30, reward_eligible=True, phone_mode=True,
        )
        interaction = self._interaction(123)
        asyncio.run(view.submit_answer(interaction, _valid_submission(view.session.current)))
        self.assertEqual(view.session.attempts, 0)
        self.assertEqual(len(interaction.response.sent), 1)
        self.assertTrue(interaction.response.sent[0][1]["ephemeral"])

    def test_stale_answer_modal_cannot_submit_into_a_new_run(self):
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "cipher",
            build_session("cipher", "initiate", "stale-modal"),
            reward=10, phone_mode=True,
        )
        modal = ArcadeAnswerModal(view)
        view.run_id = "replacement-run"
        interaction = self._interaction(123)
        modal.answer._value = "NOVA"
        asyncio.run(modal.on_submit(interaction))
        self.assertEqual(view.session.current_index, 0)
        self.assertEqual(len(interaction.response.sent), 1)

    def test_duplicate_arcade_submission_is_rejected_before_scoring(self):
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "memory",
            build_session("paradox", "initiate", "duplicate-submit"),
            reward=10, phone_mode=True,
        )
        view._resolving = True
        interaction = self._interaction(123)
        asyncio.run(view.submit_answer(interaction, view.session.current.answer))
        self.assertEqual(view.session.current_index, 0)
        self.assertEqual(view.session.attempts, 0)
        self.assertEqual(len(interaction.response.sent), 1)

    def test_normal_session_uses_claim_inspection_and_written_proof_controls(self):
        session = build_session("paradox", "expert", "discord-view")
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "memory", session, reward=30,
            reward_eligible=True, phone_mode=False,
        )
        selects = [item for item in view.children if isinstance(item, discord.ui.Select)]
        buttons = [item for item in view.children if isinstance(item, discord.ui.Button)]
        self.assertEqual(len(selects), 1)
        self.assertEqual(selects[0].placeholder, "Select Disputed Claim")
        self.assertEqual(len(selects[0].options), 4)
        self.assertEqual(
            {item.label for item in buttons},
            {"Written Answer", "Timeline", "Inspect Claim", "Pin Claim",
             "Compare Pinned", "Hint", "Rules", "Back to Hub"},
        )
        by_label = {item.label: item for item in buttons}
        self.assertTrue(by_label["Written Answer"].disabled)
        self.assertTrue(by_label["Pin Claim"].disabled)
        self.assertTrue(by_label["Compare Pinned"].disabled)
        row_counts = {}
        for item in view.children:
            row_counts[item.row] = row_counts.get(item.row, 0) + 1
        self.assertLessEqual(max(row_counts.values()), 5)
        self.assertLessEqual(len(view.children), 40)

    def test_fracture_initiate_uses_a_direct_answer_control(self):
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "expedition",
            build_session("fracture", "initiate", "fracture-entry-direct-answer"),
            reward=20, reward_eligible=True, phone_mode=False,
        )
        buttons = {
            item.label: item for item in view.children
            if isinstance(item, discord.ui.Button)
        }
        self.assertIn("Written Diagnosis", buttons)
        self.assertFalse(buttons["Written Diagnosis"].disabled)
        self.assertNotIn("Inspect Crystal", buttons)
        self.assertNotIn("Simulate", buttons)
        self.assertNotIn("Stabilize", buttons)

    def test_fracture_written_diagnosis_requires_a_successful_simulation_on_pc_and_phone(self):
        for phone_mode in (False, True):
            with self.subTest(phone_mode=phone_mode):
                view = ArcadeSessionView(
                    self.FakeCog(), 123, "en", "expedition",
                    build_session("fracture", "adept", f"fracture-proof-gate-{phone_mode}"),
                    reward=30, reward_eligible=True, phone_mode=phone_mode,
                )
                buttons = {
                    item.label: item for item in view.children
                    if isinstance(item, discord.ui.Button)
                }
                self.assertIn("Inspect Crystal", buttons)
                self.assertIn("Written Diagnosis", buttons)
                self.assertTrue(buttons["Written Diagnosis"].disabled)
                self.assertNotIn("Execute", buttons)

                view.fracture_simulation_passed = True
                view._build_controls()
                buttons = {
                    item.label: item for item in view.children
                    if isinstance(item, discord.ui.Button)
                }
                self.assertFalse(buttons["Written Diagnosis"].disabled)

    def test_fracture_server_rejects_written_answer_before_simulation(self):
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "expedition",
            build_session("fracture", "adept", "fracture-server-proof-gate"),
            reward=30, reward_eligible=True, phone_mode=True,
        )
        interaction = self._interaction(123)
        asyncio.run(view.submit_answer(
            interaction,
            "LINK A IS OVERLOADED\nThe link violates the global and local limits.",
        ))
        self.assertEqual(view.session.attempts, 0)
        self.assertEqual(len(interaction.response.sent), 1)
        self.assertTrue(interaction.response.sent[0][1]["ephemeral"])

    def test_hint_control_hides_after_all_tiers_and_returns_for_next_encounter(self):
        for phone_mode in (False, True):
            session = build_session("paradox", "initiate", f"hint-visibility-{phone_mode}")
            view = ArcadeSessionView(
                self.FakeCog(), 123, "en", "memory", session, reward=30,
                reward_eligible=True, phone_mode=phone_mode,
            )
            session.hint_usage[session.current_index] = [
                "observation", "reasoning", "guidance",
            ]
            view._build_controls()
            labels = {item.label for item in view.children if isinstance(item, discord.ui.Button)}
            self.assertNotIn("Hint", labels)

            result = session.submit(_valid_submission(session.current))
            self.assertTrue(result["correct"])
            view._reset_encounter_state()
            view._build_controls()
            labels = {item.label for item in view.children if isinstance(item, discord.ui.Button)}
            self.assertIn("Hint", labels)

    def test_pc_paradox_selects_claims_but_never_submits_them_as_answers(self):
        session = build_session("paradox", "expert", "paradox-pc-gate")
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "memory", session, reward=30,
            reward_eligible=True, phone_mode=False,
        )
        labels = {item.label: item for item in view.children if isinstance(item, discord.ui.Button)}
        selects = [item for item in view.children if isinstance(item, discord.ui.Select)]
        self.assertEqual(len(selects), 1)
        self.assertEqual(selects[0].placeholder, "Select Disputed Claim")
        self.assertIn("Written Answer", labels)
        self.assertTrue(labels["Written Answer"].disabled)
        self.assertIn("Inspect Claim", labels)
        self.assertIn("Compare Pinned", labels)
        description = view._embed().description
        self.assertIn("DISPUTED CLAIMS:", description)
        for claim in session.current.options:
            self.assertIn(claim, description)
        self.assertNotIn("CORRECT ANSWER:", description.upper())

    def test_cipher_view_exposes_a_workbench_not_a_multiple_choice_answer(self):
        session = build_session("cipher", "master", "cipher-ui")
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "cipher", session, reward=30,
            reward_eligible=True, phone_mode=False,
        )
        labels = {item.label for item in view.children if isinstance(item, discord.ui.Button)}
        self.assertTrue({"Key Lab", "Frequency", "Pattern", "Transform", "Compare", "Validate", "Submit"} <= labels)
        self.assertFalse(any(isinstance(item, discord.ui.Select) for item in view.children))
        self.assertTrue(any(item.label == "Submit" and item.disabled for item in view.children))
        modal = __import__("museum.arcade_discord", fromlist=["CipherKeyModal"]).CipherKeyModal(view)
        self.assertEqual(sum(isinstance(item, discord.ui.Label) for item in modal.children), 1)
        self.assertIsNone(modal.route_count)

    def test_cipher_single_layer_initiate_uses_direct_transform_on_pc_and_phone(self):
        from unittest.mock import AsyncMock, patch

        for mode in ("caesar_only", "vigenere_only"):
            encounter = next(
                generated
                for seed in range(256)
                for generated in (generate_cipher_encounter(
                    f"cipher-single-layer-{mode}-{seed}", 0, "initiate"
                ),)
                if generated.metadata["cipher_mode"] == mode
            )
            if mode == "caesar_only":
                self.assertEqual(encounter.metadata["key"], "A")
            else:
                self.assertTrue(encounter.metadata["key_disclosed"])
            for phone_mode in (False, True):
                with self.subTest(mode=mode, phone_mode=phone_mode):
                    session = build_session("cipher", "initiate", f"single-layer-view-{mode}-{phone_mode}")
                    encounters = list(session.encounters)
                    encounters[0] = encounter
                    session.encounters = tuple(encounters)
                    view = ArcadeSessionView(
                        self.FakeCog(), 123, "en", "cipher", session,
                        reward=20, reward_eligible=True, phone_mode=phone_mode,
                    )
                    labels = {
                        item.label for item in view.children
                        if isinstance(item, discord.ui.Button)
                    }
                    self.assertNotIn("Key Lab", labels)
                    self.assertIn("Transform", labels)
                    self.assertIn("Validate", labels)
                    self.assertIn("Submit", labels)
                    if phone_mode:
                        self.assertNotIn("Frequency", labels)
                        self.assertNotIn("Pattern", labels)
                    else:
                        self.assertIn("Frequency", labels)
                        self.assertIn("Pattern", labels)

                    view.cipher_candidate_key = ""
                    view.cipher_transformed_text = ""
                    view.cipher_transform_ready = False
                    interaction = self._interaction(123)
                    interaction.followup = SimpleNamespace(send=AsyncMock())
                    interaction.edit_original_response = AsyncMock()
                    with patch("museum.arcade_discord.defer_interaction", new=AsyncMock()):
                        with patch.object(view, "_refresh_message", new=AsyncMock()):
                            asyncio.run(view._cipher_transform(interaction))
                    self.assertTrue(view.cipher_transform_ready)
                    self.assertEqual(view.cipher_transformed_text, encounter.metadata["plaintext"])
                    self.assertEqual(interaction.followup.send.await_count, 1)
                    output = interaction.followup.send.await_args.args[0]
                    self.assertIn(encounter.metadata["plaintext"], output)
                    self.assertNotIn("Vigenere intermediate", output)

    def test_cipher_key_lab_auto_transforms_single_layer_methods_without_fake_keys(self):
        sessions_by_mode = {}
        for seed_index in range(64):
            session = build_session("cipher", "initiate", f"keyless-key-lab-{seed_index}")
            mode = session.current.metadata.get("cipher_mode")
            if mode in {"caesar_only", "vigenere_only"} and mode not in sessions_by_mode:
                sessions_by_mode[mode] = session
            if len(sessions_by_mode) == 2:
                break
        self.assertEqual(set(sessions_by_mode), {"caesar_only", "vigenere_only"})

        for mode, session in sessions_by_mode.items():
            for phone_mode in (False, True):
                with self.subTest(mode=mode, phone_mode=phone_mode):
                    view = ArcadeSessionView(
                        self.FakeCog(), 123, "en", "cipher", session,
                        reward=30, reward_eligible=True, phone_mode=phone_mode,
                    )
                    calls = {}

                    async def fake_transform(interaction, *, authorized=False):
                        calls["interaction"] = interaction
                        calls["authorized"] = authorized
                        return "transformed"

                    view._cipher_transform = fake_transform
                    interaction = self._interaction(123)
                    result = asyncio.run(view._open_cipher_key_lab(interaction))
                    self.assertEqual(result, "transformed")
                    self.assertEqual(view.cipher_candidate_key, session.current.metadata["key"])
                    self.assertTrue(calls["authorized"])
                    self.assertIs(calls["interaction"], interaction)
                    self.assertEqual(interaction.response.sent, [])
                    self.assertNotIn("Vigenere intermediate", view._cipher_output_message())


    def test_cipher_route_recovery_key_lab_requires_route_input_on_both_layouts(self):
        session = build_session("cipher", "nightmare", "cipher-route-key-lab-ui")
        route_index = next(
            index for index, item in enumerate(session.encounters)
            if item.metadata.get("reasoning_archetype") == "rail_fence_route_recovery"
        )
        encounters = list(session.encounters)
        encounters[0], encounters[route_index] = encounters[route_index], encounters[0]
        session.encounters = tuple(encounters)
        modal_type = __import__("museum.arcade_discord", fromlist=["CipherKeyModal"]).CipherKeyModal
        for phone_mode in (False, True):
            with self.subTest(phone_mode=phone_mode):
                view = ArcadeSessionView(
                    self.FakeCog(), 123, "en", "cipher", session,
                    reward=30, reward_eligible=True, phone_mode=phone_mode,
                )
                modal = modal_type(view)
                self.assertIsNotNone(modal.route_count)
                self.assertEqual(sum(isinstance(item, discord.ui.Label) for item in modal.children), 2)
                view.cipher_candidate_rails = 3
                checkpoint = view.to_checkpoint()
                self.assertEqual(checkpoint["view_state"]["cipher_candidate_rails"], 3)
                restored = ArcadeSessionView.from_checkpoint(self.FakeCog(), checkpoint)
                self.assertEqual(restored.cipher_candidate_rails, 3)

    def test_cipher_route_key_lab_controls_are_localized_in_all_eight_languages(self):
        for locale in ("vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de"):
            with self.subTest(locale=locale):
                self.assertNotEqual(ui_text(locale, "Candidate rail count"), "Candidate rail count")
                self.assertNotEqual(ui_text(locale, "Enter 2, 3, or 4"), "Enter 2, 3, or 4")
                self.assertNotEqual(ui_text(locale, "ROUTE REJECTED"), "ROUTE REJECTED")
                self.assertNotEqual(ui_text(locale, "KEY AND ROUTE ACCEPTED"), "KEY AND ROUTE ACCEPTED")

    def test_cipher_route_transform_rejects_wrong_rail_count_without_revealing_output(self):
        session = build_session("cipher", "nightmare", "cipher-route-transform-gate")
        route_index = next(
            index for index, item in enumerate(session.encounters)
            if item.metadata.get("reasoning_archetype") == "rail_fence_route_recovery"
        )
        session.current_index = route_index
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "cipher", session,
            reward=30, reward_eligible=True, phone_mode=False,
        )
        metadata = session.current.metadata
        view.cipher_candidate_key = metadata["key"]
        view.cipher_candidate_rails = 2
        interaction = self._interaction(123)
        asyncio.run(view._cipher_transform(interaction))
        self.assertFalse(view.cipher_transform_ready)
        self.assertEqual(view.cipher_transformed_text, "")
        self.assertEqual(len(interaction.response.sent), 1)
        self.assertIn("does not restore the crib", interaction.response.sent[0][0])

    def test_raid_view_exposes_tactical_turn_controls(self):
        session = build_session("raid", "nightmare", "raid-ui")
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "raid", session, reward=20,
            reward_eligible=True, phone_mode=False,
        )
        labels = {item.label for item in view.children if isinstance(item, discord.ui.Button)}
        intent = session.current.metadata["intents"][0]
        self.assertTrue({"Scout", "Attack", "Defend", "Skill", "Coordinate", "Confirm Turn"} <= labels)
        self.assertEqual("Target" in labels, intent == "GUARD")
        solution = session.current.metadata["solution"]
        self.assertIn("Interrupt", labels)
        self.assertFalse(any(
            item.label == "Interrupt" and item.disabled
            for item in view.children
            if isinstance(item, discord.ui.Button)
        ))
        self.assertTrue(next(item for item in view.children if item.label == "Confirm Turn").disabled)
        row_counts = {}
        for item in view.children:
            row_counts[item.row] = row_counts.get(item.row, 0) + 1
        self.assertLessEqual(max(row_counts.values()), 5)
        self.assertLessEqual(len(view.children), 40)

    def test_pc_raid_action_controls_do_not_leak_doctrine_solution_across_seeds(self):
        action_labels = {"Attack", "Defend", "Skill", "Interrupt"}
        for seed in range(48):
            session = build_session("raid", "expert", f"raid-doctrine-control-{seed}")
            view = ArcadeSessionView(
                self.FakeCog(), 123, "en", "raid", session, reward=20,
                reward_eligible=True, phone_mode=False,
            )
            buttons = {
                item.label: item for item in view.children
                if isinstance(item, discord.ui.Button)
            }
            self.assertTrue(action_labels.issubset(buttons))
            self.assertEqual(
                buttons["Attack"].disabled,
                session.current.metadata["intents"][0] != "GUARD",
            )
            self.assertFalse(buttons["Interrupt"].disabled)
            self.assertLessEqual(max(
                sum(item.row == row for item in view.children)
                for row in range(5)
            ), 5)

    def test_impossible_raid_does_not_reveal_correct_actions_or_scout_hints(self):
        for phone_mode in (False, True):
            session = build_session("raid", "impossible", f"raid-impossible-controls-{phone_mode}")
            view = ArcadeSessionView(
                self.FakeCog(), 123, "en", "raid", session, reward=100,
                reward_eligible=True, phone_mode=phone_mode,
            )
            labels = {item.label for item in view.children if isinstance(item, discord.ui.Button)}
            self.assertTrue({"Attack", "Defend", "Skill", "Interrupt"} <= labels)
            self.assertNotIn("Scout", labels)
            self.assertNotIn("Hint", labels)

    def test_pc_raid_target_is_only_available_during_guard(self):
        session = build_session("raid", "expert", "raid-pc-target-context")
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "raid", session, reward=20,
            reward_eligible=True, phone_mode=False,
        )
        for turn, intent in enumerate(session.current.metadata["intents"]):
            view.raid_turn = turn
            view._build_controls()
            labels = {item.label for item in view.children if isinstance(item, discord.ui.Button)}
            self.assertEqual("Target" in labels, intent == "GUARD")
            solution = session.current.metadata["solution"]
            self.assertIn("Interrupt", labels)
            self.assertEqual("Scout" in labels, turn == 0)

    def test_phone_paradox_places_utility_controls_immediately_after_actions(self):
        session = build_session("paradox", "expert", "paradox-phone-rows")
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "memory", session, reward=30,
            reward_eligible=True, phone_mode=True,
        )
        rows = {item.label: item.row for item in view.children if isinstance(item, discord.ui.Button)}
        self.assertEqual({rows[name] for name in ("Hint", "Rules", "Back to Hub")}, {3})

    def test_phone_cipher_uses_the_compact_modal_flow(self):
        session = build_session("cipher", "expert", "cipher-phone-ui")
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "cipher", session, reward=30,
            reward_eligible=True, phone_mode=True,
        )
        labels = {item.label for item in view.children if isinstance(item, discord.ui.Button)}
        self.assertTrue({"Key Lab", "Validate", "Submit"} <= labels)
        self.assertFalse({"Frequency", "Pattern", "Transform", "Compare"} & labels)
        view.cipher_transformed_text = session.current.metadata["plaintext"]
        output = view._cipher_output_message(include_checksum=True)
        self.assertIn(session.current.metadata["intermediate"], output)
        self.assertIn(session.current.metadata["plaintext"], output)
        self.assertIn("MATCH", output)

    def test_cipher_output_labels_are_localized_in_all_six_languages(self):
        translations = {
            "vi": ("KẾT QUẢ GIẢI MÃ", "Văn bản trung gian Vigenère", "Cụm từ đã giải mã"),
            "ja": ("暗号変換結果", "ヴィジュネル逆変換後の中間テキスト", "復号されたフレーズ"),
            "zh-CN": ("密码变换结果", "维吉尼亚逆变换后的中间文本", "解出的短语"),
            "hi": ("कूट रूपांतरण परिणाम", "Vigenere उलटने के बाद का मध्यवर्ती पाठ", "प्राप्त वाक्यांश"),
            "ko": ("암호 변환 결과", "비제네르 역변환 후 중간 텍스트", "복호화된 문구"),
        }
        for locale, expected in translations.items():
            with self.subTest(locale=locale):
                actual = (
                    ui_text(locale, "CIPHER TRANSFORM OUTPUT"),
                    ui_text(locale, "Vigenere intermediate"),
                    ui_text(locale, "Recovered phrase"),
                )
                self.assertEqual(actual, expected)

    def test_phone_raid_preserves_all_tactical_choices_without_revealing_the_answer(self):
        session = build_session("raid", "expert", "raid-phone-ui")
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "raid", session, reward=20,
            reward_eligible=True, phone_mode=True,
        )
        action_labels = {"Attack", "Defend", "Skill", "Interrupt"}
        for turn, intent in enumerate(session.current.metadata["intents"]):
            view.raid_turn = turn
            view._build_controls()
            buttons = [item for item in view.children if isinstance(item, discord.ui.Button)]
            labels = {item.label for item in buttons}
            actions = {item.label: item for item in buttons if item.label in action_labels}
            self.assertEqual(set(actions), action_labels)
            self.assertEqual(actions["Attack"].disabled, intent != "GUARD")
            self.assertIn("Coordinate", labels)
            self.assertIn("Confirm Turn", labels)
            self.assertEqual("Target" in labels, intent == "GUARD")
            self.assertNotIn("Scout", labels)

    def test_phone_paradox_uses_compare_as_the_final_action(self):
        session = build_session("paradox", "expert", "paradox-phone-ui")
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "memory", session, reward=30,
            reward_eligible=True, phone_mode=True,
        )
        labels = {item.label for item in view.children if isinstance(item, discord.ui.Button)}
        self.assertTrue({"Written Answer", "Timeline", "Hint", "Rules", "Back to Hub"} <= labels)
        self.assertNotIn("Submit", labels)

    def test_pc_fracture_keeps_the_full_engineering_sequence(self):
        session = build_session("fracture", "expert", "fracture-pc-ui")
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "expedition", session, reward=20,
            reward_eligible=True, phone_mode=False,
        )
        labels = {item.label for item in view.children if isinstance(item, discord.ui.Button)}
        self.assertTrue({"Inspect Crystal", "Rotate", "Connect", "Isolate", "Undo", "Stabilize", "Simulate"} <= labels)
        self.assertNotIn("Execute", labels)

    def test_fracture_view_has_stabilize_gate(self):
        session = build_session("fracture", "expert", "fracture-ui")
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "expedition", session, reward=20,
            reward_eligible=True, phone_mode=True,
        )
        labels = {item.label for item in view.children if isinstance(item, discord.ui.Button)}
        self.assertIn("Simulate", labels)
        selector = next(item for item in view.children if isinstance(item, discord.ui.Select))
        self.assertEqual(len(selector.options), 5)
        self.assertNotIn("Stabilize", labels)
        self.assertIn("Inspect Crystal", labels)
        self.assertNotIn("Undo", labels)
        self.assertNotIn("Execute", labels)

    def test_impossible_mode_uses_modal_instead_of_multiple_choice(self):
        session = build_session("fracture", "impossible", "discord-modal")
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "expedition", session, reward=20,
            reward_eligible=True, phone_mode=True,
        )
        self.assertTrue(any(isinstance(item, discord.ui.Select) for item in view.children))
        self.assertFalse(any(
            isinstance(item, discord.ui.Button) and item.label == "Enter Answer"
            for item in view.children
        ))
        buttons = {item.label for item in view.children if isinstance(item, discord.ui.Button)}
        self.assertIn("Simulate", buttons)
        self.assertNotIn("Execute", buttons)
        modal = ArcadeAnswerModal(view)
        self.assertTrue(any(isinstance(item, discord.ui.Label) for item in modal.children))
        row_counts = {}
        for item in view.children:
            row_counts[item.row] = row_counts.get(item.row, 0) + 1
        self.assertLessEqual(max(row_counts.values()), 5)
        self.assertLessEqual(len(view.children), 40)



class HintVisibilityCallbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_final_hint_removes_hint_button_from_source_message(self):
        session = build_session("paradox", "initiate", "hint-final-callback")
        view = ArcadeSessionView(
            ArcadeDiscordViewTests.FakeCog(), 123, "en", "memory", session,
            reward=30, reward_eligible=True, phone_mode=True,
        )
        session.hint_usage[session.current_index] = ["observation", "reasoning"]

        class FakeMessage:
            def __init__(self):
                self.edited_view = None

            async def edit(self, *, view):
                self.edited_view = view

        message = FakeMessage()
        interaction = ArcadeDiscordViewTests()._interaction(123)
        interaction.message = message
        await view._show_hint(interaction)

        self.assertEqual(len(interaction.response.sent), 1)
        self.assertIs(message.edited_view, view)
        labels = {item.label for item in view.children if isinstance(item, discord.ui.Button)}
        self.assertNotIn("Hint", labels)


class ParadoxSubmitGuardTests(unittest.IsolatedAsyncioTestCase):
    class FakeCog:
        async def _interaction_allowed(self, interaction):
            return True

    class FakeResponse:
        def __init__(self):
            self.sent = []

        def is_done(self):
            return False

        async def send_message(self, content, **kwargs):
            self.sent.append((content, kwargs))

    async def test_direct_pc_submit_is_rejected_without_comparison(self):
        session = build_session("paradox", "adept", "paradox-submit-guard")
        view = ArcadeSessionView(
            self.FakeCog(), 123, "en", "memory", session, reward=30,
            reward_eligible=True, phone_mode=False,
        )
        view.selected_option_index = session.current.options.index(session.current.answer)
        interaction = SimpleNamespace(
            user=SimpleNamespace(id=123),
            response=self.FakeResponse(),
        )
        await view._submit_selected(interaction)
        self.assertEqual(session.attempts, 0)
        self.assertEqual(len(interaction.response.sent), 1)
        self.assertTrue(interaction.response.sent[0][1]["ephemeral"])





class ParadoxFreeResponseTests(unittest.TestCase):
    def test_written_response_is_available_on_phone_and_pc(self):
        for phone_mode in (False, True):
            view = ArcadeSessionView(
                SimpleNamespace(), 123, "en", "memory",
                build_session("paradox", "initiate", f"written-{phone_mode}"),
                reward=30, reward_eligible=True, phone_mode=phone_mode,
            )
            labels = {item.label for item in view.children if isinstance(item, discord.ui.Button)}
            self.assertIn("Written Answer", labels)


class ArcadeResultRewardSeparationTests(unittest.IsolatedAsyncioTestCase):
    class FakeCog:
        def __init__(self):
            self.recorded = None

        async def record_result(self, *args, **kwargs):
            self.recorded = (args, kwargs)
            return "AP reward recorded."

        async def _activity_file_async(self, *args, **kwargs):
            return None

    async def test_hint_penalty_changes_performance_score_not_ap_reward(self):
        session = build_session("paradox", "initiate", "hint-does-not-reduce-ap")
        cog = self.FakeCog()
        view = ArcadeSessionView(
            cog, 123, "en", "memory", session, reward=30,
            reward_eligible=True, phone_mode=True,
        )
        session.use_hint("observation")
        for encounter in session.encounters:
            session.submit(_valid_submission(encounter))

        interaction = SimpleNamespace(
            user=SimpleNamespace(id=123),
            guild_id=456,
        )

        async def edit_original_response(**kwargs):
            interaction.edited = kwargs

        interaction.edit_original_response = edit_original_response
        await view._finish(interaction)

        self.assertEqual(cog.recorded[0][2], 30)
        description = interaction.edited["embed"].description
        self.assertIn("Performance Score", description)
        self.assertIn("Hint Penalty", description)
        self.assertIn("AP rewards are unchanged", description)
        self.assertEqual(session.summary()["hint_penalty"], 25)




class ArcadeCheckpointWriteFailureTests(unittest.IsolatedAsyncioTestCase):
    async def test_checkpoint_persistence_reports_false_and_exceptions(self):
        class FalseSaver:
            async def save_arcade_checkpoint(self, _view):
                return False

        class RaisingSaver:
            async def save_arcade_checkpoint(self, _view):
                raise OSError("database write failed")

        class SuccessfulSaver:
            async def save_arcade_checkpoint(self, _view):
                return None

        self.assertFalse(await ArcadeSessionView._persist_checkpoint(
            SimpleNamespace(cog=FalseSaver())
        ))
        self.assertFalse(await ArcadeSessionView._persist_checkpoint(
            SimpleNamespace(cog=RaisingSaver())
        ))
        self.assertTrue(await ArcadeSessionView._persist_checkpoint(
            SimpleNamespace(cog=SuccessfulSaver())
        ))
        self.assertTrue(await ArcadeSessionView._persist_checkpoint(
            SimpleNamespace(cog=SimpleNamespace())
        ))

    async def test_checkpoint_failure_pauses_view_and_releases_resume_claim(self):
        class FakeCog:
            def __init__(self):
                self.released_run = None

            async def release_arcade_resume_claim(self, view):
                self.released_run = view.run_id

        class FakeMessage:
            def __init__(self):
                self.updated_view = None

            async def edit(self, **kwargs):
                self.updated_view = kwargs.get("view")

        class FakeFollowup:
            def __init__(self):
                self.sent = []

            async def send(self, content, **kwargs):
                self.sent.append((content, kwargs))

        cog = FakeCog()
        view = ArcadeSessionView(
            cog, 42, "vi", "raid",
            build_session("raid", "initiate", "checkpoint-failure-pause"),
            reward=20,
        )
        message = FakeMessage()
        view.message = message
        followup = FakeFollowup()
        interaction = SimpleNamespace(followup=followup)

        await view._pause_after_checkpoint_failure(interaction)

        self.assertTrue(view.finished)
        self.assertTrue(view.is_finished())
        self.assertEqual(cog.released_run, view.run_id)
        self.assertIs(message.updated_view, view)
        self.assertTrue(all(item.disabled for item in view.children))
        self.assertEqual(len(followup.sent), 1)
        self.assertIn("Không thể lưu tiến trình Arcade", followup.sent[0][0])
        self.assertTrue(followup.sent[0][1]["ephemeral"])

    def test_checkpoint_failure_notice_is_localized_for_all_core_locales(self):
        source = (
            "Arcade progress could not be saved. This challenge has been paused; "
            "return to the hub to resume if a checkpoint is available, or start a new challenge."
        )
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                self.assertNotEqual(ui_text(locale, source), source)



class ArcadeDiscordViewMethodCollisionTests(unittest.TestCase):
    def test_custom_message_refresh_does_not_override_discord_view_refresh(self):
        # discord.py calls View._refresh internally while dispatching component
        # interactions. Keep ASTRIX's async message editor under a distinct name.
        self.assertIs(ArcadeSessionView._refresh, discord.ui.View._refresh)
        self.assertTrue(inspect.iscoroutinefunction(ArcadeSessionView._refresh_message))


class ArcadeCompactRuleMixTests(unittest.TestCase):
    def test_paradox_relay_windows_are_weighted_and_certificate_checked(self):
        for tier in ("expert", "master", "nightmare", "impossible"):
            with self.subTest(tier=tier):
                encounter = generate_paradox_encounter("relay-window-audit", 0, tier)
                metadata = encounter.metadata
                self.assertEqual(metadata["rule_modifier"], "bounded_relay_window")
                self.assertIsNotNone(metadata["relay_window"])
                start, end = metadata["proof_path"][0], metadata["proof_path"][-1]
                path = _weighted_causal_path(
                    metadata["graph"], metadata["relay_delays"], start, end,
                    max_cost=metadata["relay_window"],
                )
                self.assertIsNotNone(path)
                self.assertLessEqual(path[1], metadata["relay_window"])
                certificate = "PATH: " + " > ".join(metadata["proof_path"])
                self.assertEqual(
                    _paradox_certificate_path(encounter, certificate),
                    metadata["proof_path"],
                )
                reverse = _weighted_causal_path(
                    metadata["graph"], metadata["relay_delays"], end, start,
                    max_cost=metadata["relay_window"],
                )
                self.assertIsNone(reverse)

    def test_paradox_unverified_reports_are_incomparable_decoys(self):
        found = None
        for seed_index in range(80):
            candidate = generate_paradox_encounter(f"source-filter-{seed_index}", 0, "expert")
            if candidate.metadata.get("unverified_reports"):
                found = candidate
                break
        self.assertIsNotNone(found)
        graph = found.metadata["graph"]
        delays = found.metadata["relay_delays"]
        window = found.metadata["relay_window"]
        for left, right in found.metadata["unverified_reports"]:
            self.assertIsNone(_weighted_causal_path(graph, delays, left, right, max_cost=window))
            self.assertIsNotNone(_weighted_causal_path(graph, delays, right, left, max_cost=window))
        self.assertIn("source_reliability_filter", found.metadata["rule_mix"])
        self.assertIn("UNVERIFIED REPORTS", found.prompt)
        locale_heading = {
            "vi": "BÁO CÁO CHƯA XÁC MINH",
            "ja": "未検証レポート",
            "zh-CN": "未验证报告",
            "hi": "असत्यापित रिपोर्ट",
            "ko": "미검증 보고서",
            "es": "INFORMES NO VERIFICADOS",
            "fr": "RAPPORTS NON VÉRIFIÉS",
            "de": "UNBESTÄTIGTE MELDUNGEN",
        }
        for locale, heading in locale_heading.items():
            translated = localize_arcade_prompt(locale, found.prompt)
            self.assertIn(heading, translated)
            self.assertNotIn("UNVERIFIED REPORTS", translated)
            self.assertNotIn("Ignore these reports", translated)

    def test_rail_fence_cipher_is_reversible_and_changes_transform_order(self):
        samples = ("ASTRAL ARCHIVE", "CHRONOLOGICAL PARADOX-48291", "QUANTUM CONSTELLATION-00007")
        for rails in (2, 3, 4):
            for sample in samples:
                with self.subTest(rails=rails, sample=sample):
                    self.assertEqual(_rail_fence_decrypt(_rail_fence_encrypt(sample, rails), rails), sample)
        found = None
        for seed_index in range(100):
            candidate = generate_cipher_encounter(f"rail-fence-{seed_index}", 0, "master")
            if candidate.metadata.get("rail_fence_rails"):
                found = candidate
                break
        self.assertIsNotNone(found)
        meta = found.metadata
        self.assertEqual(
            decrypt_cipher_signal(meta["ciphertext"], meta["key"], meta["caesar_shift"],
                                  meta["key_offset"], meta["rail_fence_rails"]),
            meta["plaintext"],
        )
        self.assertIn("rail_fence_transposition", meta["rule_mix"])
        self.assertIn("Rail-fence layer", found.prompt)

    def test_raid_interrupt_refund_changes_live_turn_state(self):
        encounter = None
        for seed_index in range(100):
            candidate = generate_raid_encounter(f"interrupt-refund-{seed_index}", 0, "expert")
            if candidate.metadata.get("energy_rule") == "interrupt_refund":
                encounter = candidate
                break
        self.assertIsNotNone(encounter)
        intent = next(intent for intent, action in encounter.metadata["solution"].items() if action == "interrupt")
        turn = encounter.metadata["intents"].index(intent)
        state = {"turn": turn, "energy": 0, "boss_hp": 1000, "player_hp": 100,
                 "coordinate_bonus": False, "finished": False, "log": []}
        updated = resolve_raid_turn(encounter, state, "interrupt")
        self.assertEqual(updated["energy"], 1)
        self.assertTrue(any("restored 1 skill energy" in item for item in updated["log"]))
        self.assertIn("interrupt_energy_refund", encounter.metadata["rule_mix"])

    def test_raid_response_exchange_is_applied_before_impossible_encoding(self):
        for tier in ("expert", "master", "nightmare", "impossible"):
            encounter = generate_raid_encounter("response-exchange", 3, tier)
            metadata = encounter.metadata
            pair = metadata["response_override"]
            adjusted = dict(metadata["base_solution"])
            adjusted[pair[0]], adjusted[pair[1]] = adjusted[pair[1]], adjusted[pair[0]]
            self.assertEqual(adjusted, metadata["solution"])
            if tier == "impossible":
                action_names = {0: "attack", 1: "defend", 2: "skill", 3: "interrupt"}
                multiplier = metadata["protocol_multiplier"]
                offset = metadata["protocol_offset"]
                decoded = {
                    intent: action_names[(multiplier * (value - offset)) % 4]
                    for intent, value in metadata["encoded_protocol"].items()
                }
                self.assertEqual(decoded, metadata["base_solution"])
                decoded[pair[0]], decoded[pair[1]] = decoded[pair[1]], decoded[pair[0]]
                self.assertEqual(decoded, adjusted)

    def test_question_pages_stay_compact_and_translate_all_five_non_english_locales(self):
        generators = (
            generate_paradox_encounter,
            generate_fracture_encounter,
            generate_cipher_encounter,
            generate_raid_encounter,
        )
        for tier in DIFFICULTY_ENCOUNTERS:
            for generator in generators:
                encounter = generator("compact-pages-" + tier, 0, tier)
                with self.subTest(game=encounter.game, tier=tier, locale="en"):
                    self.assertLessEqual(len(encounter.prompt), 3200, encounter.game)
                    self.assertLessEqual(len(encounter.prompt.splitlines()), 24, encounter.game)
                for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
                    with self.subTest(game=encounter.game, tier=tier, locale=locale):
                        localized = build_text(locale, encounter.prompt)
                        self.assertLessEqual(len(localized), 3800)
                        self.assertLessEqual(len(localized.splitlines()), 24)
                        for untranslated in (
                            "RELAY WINDOW:", "RESPONSE OVERRIDE:", "ACTIVE LINK TELEMETRY",
                            "Safe iff", "Effective =", "Find the reversed claim",
                            "Explain in ", "Reverse Vigenere first",
                            "Match each intent to the adjusted response",
                            "IMPOSSIBLE: add ", "Reactor limit:", "Active links:",
                        ):
                            self.assertNotIn(untranslated, localized)

    def test_raid_intent_status_labels_are_localized(self):
        for locale in ("vi", "ja", "zh-CN", "hi", "ko"):
            with self.subTest(locale=locale):
                for token in ("CHARGE", "GUARD", "CHANNEL"):
                    self.assertNotEqual(ui_text(locale, token), token)




class ArcadeNineLocaleCompactnessTests(unittest.TestCase):
    def test_generated_pages_stay_readable_in_every_account_language(self):
        generators = (
            generate_paradox_encounter,
            generate_fracture_encounter,
            generate_cipher_encounter,
            generate_raid_encounter,
        )
        locales = ("en", "vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de")
        for tier in DIFFICULTY_ENCOUNTERS:
            for generator in generators:
                encounter = generator(f"nine-locale-compact-{tier}", 0, tier)
                for locale in locales:
                    with self.subTest(game=encounter.game, tier=tier, locale=locale):
                        prompt = build_text(locale, encounter.prompt)
                        self.assertLessEqual(len(prompt), 3800)
                        self.assertLessEqual(len(prompt.splitlines()), 24)
                        self.assertNotIn("Explain in", prompt)
                        self.assertNotIn("Write a ", prompt)
                        self.assertNotIn("required proof", prompt.lower())
                        if encounter.game in {"paradox", "fracture", "cipher"} and locale != "en":
                            self.assertNotIn("Enter the answer only.", build_text(locale, "Enter the answer only."))



if __name__ == "__main__":
    unittest.main()
