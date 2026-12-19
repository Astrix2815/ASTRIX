"""Regression tests for offline Arcade quality metrics and seed sweeps."""
import unittest
from types import SimpleNamespace
from museum.arcade_quality import (
    aggregate_player_analytics, cognitive_diversity_score, cognitive_signature,
    estimate_cognitive_load, run_calibration_matrix, run_seed_sweep,
)
from museum.arcade_session import (
    build_session, decrypt_cipher_signal, _rail_fence_decrypt, _cipher_structural_candidate_window,
    _cipher_structural_minimum_candidate_window, _select_structurally_novel_candidate,
    _cipher_candidate_search_is_saturated, _cipher_phrase_pool, _cipher_key_pool,
    _cipher_route_recovery_crib, _cipher_integrity_checksum, _cipher_pre_transposition,
    _letters_only, _apply_reasoning_archetype, _causal_topological_order, _minimum_cut,
    _weighted_causal_reachable, _weighted_causal_path, generate_paradox_encounter,
    generate_fracture_encounter, generate_cipher_encounter, generate_raid_encounter,
)
from museum.arcade_i18n import localize_arcade_prompt
from museum.arcade_structural import structural_fingerprint

def _without_generation_latency(report):
    """Copy deterministic calibration fields without non-repeatable wall-clock timings."""
    normalized = dict(report)
    normalized.pop("generation_latency_ms", None)
    if isinstance(normalized.get("cells"), list):
        normalized["cells"] = [
            {key: value for key, value in cell.items() if key != "generation_latency_ms"}
            for cell in normalized["cells"]
        ]
    return normalized


class ArcadeQualityMetricsTests(unittest.TestCase):
    def test_fracture_partition_min_cut_matches_exhaustive_reference(self):
        topology = (
            ("S", "A"), ("S", "B"), ("A", "C"), ("A", "D"),
            ("B", "C"), ("B", "D"), ("C", "T"), ("D", "T"),
        )

        def exhaustive_reference(edges, source, sink):
            best_cost = None
            best_cuts = set()
            for mask in range(1 << len(edges)):
                removed = frozenset(
                    index for index in range(len(edges))
                    if mask & (1 << index)
                )
                seen = {source}
                pending = [source]
                while pending:
                    node = pending.pop()
                    for index, (left, right, _capacity) in enumerate(edges):
                        if index not in removed and left == node and right not in seen:
                            seen.add(right)
                            pending.append(right)
                if sink in seen:
                    continue
                cost = sum(edges[index][2] for index in removed)
                if best_cost is None or cost < best_cost:
                    best_cost, best_cuts = cost, {removed}
                elif cost == best_cost:
                    best_cuts.add(removed)
            if best_cost is None or len(best_cuts) != 1:
                return None
            return best_cost, sorted(next(iter(best_cuts)))

        for seed in range(64):
            edges = [
                (left, right, ((seed * 13 + index * 17) % 31) + 1)
                for index, (left, right) in enumerate(topology)
            ]
            with self.subTest(seed=seed):
                self.assertEqual(
                    _minimum_cut(edges, "S", "T"),
                    exhaustive_reference(edges, "S", "T"),
                )

    def test_fracture_min_cut_preserves_tie_and_disconnected_semantics(self):
        tied = [("S", "A", 1), ("A", "T", 1)]
        self.assertIsNone(_minimum_cut(tied, "S", "T"))
        disconnected = [("A", "B", 5)]
        self.assertEqual(_minimum_cut(disconnected, "S", "T"), (0, []))

    def test_cipher_candidate_window_scales_with_tier_complexity(self):
        self.assertEqual(
            [_cipher_structural_candidate_window(rank) for rank in range(6)],
            [4, 4, 6, 6, 10, 12],
        )

    def test_weighted_causal_reachability_matches_pairwise_dijkstra(self):
        for difficulty in ("expert", "nightmare", "impossible"):
            for seed in range(12):
                encounter = generate_paradox_encounter(
                    f"reachability-equivalence:{difficulty}:{seed}", 0, difficulty
                )
                graph = encounter.metadata["graph"]
                delays = encounter.metadata["relay_delays"]
                window = encounter.metadata["relay_window"]
                topological_order = _causal_topological_order(graph)
                self.assertIsNotNone(topological_order)
                positions = {
                    node: index for index, node in enumerate(topological_order)
                }
                self.assertTrue(all(
                    positions[left] < positions[right]
                    for left, targets in graph.items()
                    for right in targets
                ))
                for source in graph:
                    expected = {
                        target for target in graph
                        if target != source and _weighted_causal_path(
                            graph, delays, source, target, max_cost=window
                        ) is not None
                    }
                    dijkstra = _weighted_causal_reachable(
                        graph, delays, source, max_cost=window
                    )
                    dag_dynamic = _weighted_causal_reachable(
                        graph, delays, source, max_cost=window,
                        topological_order=topological_order,
                    )
                    self.assertEqual(dijkstra, expected)
                    self.assertEqual(dag_dynamic, expected)

    def test_cipher_search_uses_small_floor_with_larger_safety_cap(self):
        self.assertEqual(
            [_cipher_structural_minimum_candidate_window(rank) for rank in range(6)],
            [4, 4, 6, 6, 4, 6],
        )

    def test_quality_diversity_selector_balances_profiles_after_structure(self):
        candidates = [
            ("same-structure", 0, object(), "often-used", "seen-signature", set()),
            ("same-structure", 1, object(), "rare-profile", "new-signature", set()),
        ]
        chosen = _select_structurally_novel_candidate(
            candidates,
            {"same-structure": 0},
            {"often-used": 3, "rare-profile": 1},
            {"seen-signature": 1},
        )
        self.assertEqual(chosen[1], 1)

    def test_quality_diversity_early_stop_requires_global_lower_bound(self):
        pool = [("new-structure", 2, object(), "new-profile", "new-signature", set())]
        self.assertTrue(_cipher_candidate_search_is_saturated(pool, {}, {}, {}, 0))
        self.assertFalse(_cipher_candidate_search_is_saturated(
            pool, {"new-structure": 1}, {}, {}, 0
        ))
        self.assertFalse(_cipher_candidate_search_is_saturated(
            pool, {}, {"new-profile": 2}, {"new-signature": 1}, 1
        ))

    def test_cipher_pools_are_cached_immutable_and_tier_specific(self):
        nightmare_first = _cipher_phrase_pool(4)
        nightmare_second = _cipher_phrase_pool(4)
        impossible = _cipher_phrase_pool(5)
        self.assertIs(nightmare_first, nightmare_second)
        self.assertIsInstance(nightmare_first, tuple)
        self.assertNotEqual(nightmare_first, impossible)
        self.assertIs(_cipher_key_pool(4), _cipher_key_pool(4))
        self.assertIsInstance(_cipher_key_pool(5), tuple)

    def test_cipher_cached_route_crib_matches_reference_search(self):
        checked = False
        for seed in range(256):
            encounter = generate_cipher_encounter(seed, 2, "impossible")
            if int(encounter.metadata.get("rail_fence_rails", 0)) != 3:
                continue
            ciphertext = str(encounter.metadata["ciphertext"])
            base = _letters_only(_rail_fence_decrypt(ciphertext, 3))
            decoded = {
                rails: _letters_only(_rail_fence_decrypt(ciphertext, rails))
                for rails in (2, 3, 4)
            }
            expected = None
            for prefix_length in range(4, min(9, len(base) + 1)):
                candidate = base[:prefix_length]
                matching = [rails for rails, value in decoded.items() if value.startswith(candidate)]
                if matching == [3]:
                    expected = candidate
                    break
            self.assertEqual(_cipher_route_recovery_crib(ciphertext), expected)
            checked = True
            break
        self.assertTrue(checked, "deterministic seed range should include a 3-rail Cipher")

    def test_cipher_checksum_and_pretransposition_helpers_are_stable(self):
        plaintext, key, shift, offset = "ASTRAL ARCHIVE-01234", "ORION", -4, 2
        first = _cipher_pre_transposition(plaintext, key, shift, offset)
        self.assertEqual(first, _cipher_pre_transposition(plaintext, key, shift, offset))
        self.assertEqual(
            _cipher_integrity_checksum(plaintext),
            sum((position + 1) * ord(char) for position, char in enumerate(plaintext)) % 997,
        )

    def test_cipher_forced_profile_materialization_is_solver_backed(self):
        profiles = (
            "key_alignment_inference",
            "integrity_checksum_audit",
            "known_plaintext_checksum",
            "rail_fence_route_recovery",
        )
        for profile in profiles:
            materialized = False
            for seed in range(96):
                stable_seed = f"forced-profile:{profile}:{seed}"
                base = generate_cipher_encounter(
                    stable_seed, 1, "impossible", preferred_profile=profile
                )
                encounter = _apply_reasoning_archetype(
                    base, stable_seed, 1, "impossible", preferred_profile=profile
                )
                actual = encounter.metadata.get("reasoning_archetype") or "base_decode"
                if actual == profile:
                    materialized = True
                    self.assertEqual(encounter.game, "cipher")
                    self.assertTrue(encounter.prompt)
                    self.assertTrue(encounter.answer)
                    break
            self.assertTrue(materialized, f"could not materialize planned profile {profile}")

    def test_high_tier_cipher_profile_plan_is_deterministic_and_complete(self):
        for difficulty in ("nightmare", "impossible"):
            first = build_session("cipher", difficulty, f"profile-plan:{difficulty}")
            second = build_session("cipher", difficulty, f"profile-plan:{difficulty}")
            first_profiles = [
                item.metadata.get("reasoning_archetype") or "base_decode"
                for item in first.encounters
            ]
            second_profiles = [
                item.metadata.get("reasoning_archetype") or "base_decode"
                for item in second.encounters
            ]
            self.assertEqual(first_profiles, second_profiles)
            self.assertEqual(
                len(set(first_profiles)), 4,
                f"{difficulty} should deterministically cover four planned methods",
            )
            self.assertEqual(first.encounters[0].metadata.get("reasoning_archetype"), None)

    def test_cognitive_diversity_reports_multiple_families(self):
        session = build_session("paradox", "expert", "quality-diversity")
        result = cognitive_diversity_score(session.encounters)
        self.assertGreaterEqual(result["unique_families"], 2)
        self.assertGreater(result["score"], 35)
        self.assertEqual(sum(result["distribution"].values()), len(session.encounters))

    def test_repeated_family_scores_below_mixed_family(self):
        session = build_session("cipher", "adept", "quality-entropy")
        repeated = [session.encounters[0]] * 4
        mixed = list(session.encounters)
        self.assertLess(cognitive_diversity_score(repeated)["score"],
                        cognitive_diversity_score(mixed)["score"])

    def test_seed_sweep_reports_in_process_generation_latency_percentiles(self):
        report = run_seed_sweep(
            "cipher", "impossible", ("latency-cipher-a", "latency-cipher-b")
        )
        timing = report["generation_latency_ms"]
        self.assertEqual(timing["sample_count"], 2)
        self.assertGreaterEqual(timing["min_ms"], 0)
        self.assertLessEqual(timing["min_ms"], timing["p50_ms"])
        self.assertLessEqual(timing["p50_ms"], timing["p95_ms"])
        self.assertLessEqual(timing["p95_ms"], timing["max_ms"])

    def test_calibration_matrix_aggregates_session_generation_latency(self):
        report = run_calibration_matrix(
            games=("fracture",),
            difficulties=("initiate",),
            seeds=("latency-matrix-a", "latency-matrix-b"),
        )
        self.assertEqual(report["generation_latency_ms"]["sample_count"], 2)
        self.assertEqual(
            report["cells"][0]["generation_latency_ms"]["sample_count"], 2
        )
        self.assertNotIn("_generation_latency_samples_ms", report["cells"][0])

    def test_composite_signature_keeps_secondary_reasoning_families(self):
        encounter = SimpleNamespace(
            metadata={
                "reasoning_archetype": "causal_intervention",
                "rule_mix": ["causal_intervention", "source_reliability_filter"],
            },
            mechanic="graph_reasoning",
        )
        self.assertEqual(
            cognitive_signature(encounter),
            "causal_intervention+evidence_provenance",
        )

    def test_raid_signature_does_not_discard_doctrine_when_exchange_is_first(self):
        encounter = SimpleNamespace(
            metadata={"rule_mix": ["response_exchange", "direct_doctrine", "interrupt_energy_refund"]},
            mechanic="three_turn_boss_phase",
        )
        signature = cognitive_signature(encounter)
        self.assertIn("response_adaptation", signature)
        self.assertIn("tactical_mapping", signature)
        self.assertIn("resource_management", signature)

    def test_diversity_coverage_does_not_shrink_when_seed_sample_grows(self):
        session = build_session("paradox", "expert", "quality-coverage")
        small = cognitive_diversity_score(session.encounters[:3])
        repeated_sample = list(session.encounters[:3]) * 20
        large = cognitive_diversity_score(repeated_sample)
        self.assertEqual(small["unique_families"], large["unique_families"])
        self.assertEqual(large["coverage_score"], small["coverage_score"])
        self.assertEqual(large["encounter_count"], len(repeated_sample))

    def test_initiate_raid_session_uses_multiple_doctrines_without_adjacent_repeat(self):
        session = build_session("raid", "initiate", "raid-doctrine-mix")
        doctrines = [item.metadata["doctrine"] for item in session.encounters]
        self.assertGreaterEqual(len(set(doctrines)), 2)
        self.assertTrue(all(left != right for left, right in zip(doctrines, doctrines[1:])))

    def test_initiate_fracture_uses_one_limit_and_adept_introduces_dual_capacity(self):
        initiate = build_session("fracture", "initiate", "fracture-capacity-mix")
        initiate_variants = {item.metadata["variant"] for item in initiate.encounters}
        self.assertEqual(initiate_variants, {"global_reactor_limit"})
        adept = build_session("fracture", "adept", "fracture-capacity-mix")
        adept_variants = {item.metadata["variant"] for item in adept.encounters}
        self.assertEqual(adept_variants, {"dual_capacity_bus"})

    def test_paradox_initiate_mixes_causal_origins_and_claim_audits(self):
        session = build_session("paradox", "initiate", "paradox-initiate-profile-mix")
        profiles = {
            item.metadata.get("reasoning_archetype") or "verified_records_only"
            for item in session.encounters
        }
        self.assertGreaterEqual(len(profiles), 2)
        origin_items = [
            item for item in session.encounters
            if item.metadata.get("reasoning_archetype") == "origin_node_identification"
        ]
        self.assertTrue(origin_items)
        for item in origin_items:
            graph = item.metadata["graph"]
            incoming = {node: 0 for node in graph}
            for targets in graph.values():
                for target in targets:
                    incoming[target] += 1
            expected = sorted(node for node, degree in incoming.items() if degree == 0)
            self.assertEqual(item.metadata["origin_events"], expected)
            self.assertEqual(item.answer, " ".join(expected))
            self.assertFalse(item.metadata["requires_explanation"])

    def test_fracture_initiate_uses_only_the_single_global_capacity_model(self):
        sessions = [
            build_session("fracture", "initiate", f"fracture-initiate-profile-mix:{seed}")
            for seed in range(32)
        ]
        variants = {item.metadata["variant"] for session in sessions for item in session.encounters}
        task_forms = {item.metadata["task_form"] for session in sessions for item in session.encounters}
        self.assertEqual(variants, {"global_reactor_limit"})
        self.assertEqual(task_forms, {"overload_scan", "single_link_check"})
        for session in sessions:
            self.assertEqual(len(session.encounters), 3)
            self.assertEqual(
                {item.metadata["task_form"] for item in session.encounters},
                {"overload_scan", "single_link_check"},
            )
        for item in (item for session in sessions for item in session.encounters):
            metadata = item.metadata
            loads = metadata["effective_loads"]
            limits = [
                min(metadata["capacity"], cap)
                for cap in metadata["bus_caps"]
            ]
            overloads = [index for index, (load, limit) in enumerate(zip(loads, limits)) if load > limit]
            self.assertEqual(overloads, [metadata["overloaded_index"]])
            self.assertIsNone(metadata["boundary_index"])
            self.assertTrue(all(
                load <= metadata["capacity"] - 10
                for index, load in enumerate(loads)
                if index != metadata["overloaded_index"]
            ))

    def test_cipher_initiate_uses_distinct_reversible_decoding_modes(self):
        session = build_session("cipher", "initiate", "cipher-initiate-mode-mix")
        modes = [item.metadata["cipher_mode"] for item in session.encounters]
        self.assertGreaterEqual(len(set(modes)), 2)
        self.assertTrue(all(left != right for left, right in zip(modes, modes[1:])))
        for encounter in session.encounters:
            metadata = encounter.metadata
            self.assertEqual(
                decrypt_cipher_signal(
                    metadata["ciphertext"], metadata["key"],
                    metadata["caesar_shift"], metadata.get("key_offset", 0),
                    metadata.get("rail_fence_rails", 0),
                ),
                metadata["plaintext"],
            )

    def test_cipher_initiate_seed_sweep_exposes_only_beginner_methods(self):
        from museum.arcade_session import generate_cipher_encounter
        modes = {
            generate_cipher_encounter(f"cipher-initiate-{seed}", 0, "initiate").metadata["cipher_mode"]
            for seed in range(64)
        }
        self.assertEqual(modes, {"caesar_only", "vigenere_only"})

    def test_cipher_nightmare_sessions_rotate_across_distinct_cryptanalytic_methods(self):
        sessions = [
            build_session("cipher", "nightmare", f"cipher-nightmare-method-coverage-{seed}")
            for seed in range(8)
        ]
        profile_sets = [
            {
                item.metadata.get("reasoning_archetype") or "base_decode"
                for item in session.encounters
            }
            for session in sessions
        ]
        expected_profiles = {
            "base_decode",
            "key_alignment_inference",
            "integrity_checksum_audit",
            "known_plaintext_checksum",
            "rail_fence_route_recovery",
        }
        self.assertTrue(all(len(profiles) >= 4 for profiles in profile_sets))
        self.assertTrue(expected_profiles.issubset(set().union(*profile_sets)))
        route_session_count = sum(
            "rail_fence_route_recovery" in profiles for profiles in profile_sets
        )
        self.assertGreaterEqual(route_session_count, 3)
        self.assertGreater(
            len({tuple(sorted(profiles)) for profiles in profile_sets}),
            1,
            "high-tier sessions should rotate which cryptanalytic method is omitted",
        )

        route_encounters = [
            item for session in sessions for item in session.encounters
            if item.metadata.get("reasoning_archetype") == "rail_fence_route_recovery"
        ]
        self.assertTrue(route_encounters)
        for item in route_encounters:
            metadata = item.metadata
            self.assertTrue(metadata["route_rails_inferred"])
            self.assertEqual(metadata["route_candidates"], [2, 3, 4])
            self.assertEqual(metadata["rail_fence_rails"], 3)
            matching_routes = [
                rails for rails in metadata["route_candidates"]
                if "".join(
                    char for char in _rail_fence_decrypt(metadata["ciphertext"], rails).upper()
                    if char.isalpha()
                ).startswith(metadata["route_crib"])
            ]
            self.assertEqual(matching_routes, [3])
            self.assertEqual(
                decrypt_cipher_signal(
                    metadata["ciphertext"], metadata["key"],
                    metadata["caesar_shift"], metadata["key_offset"],
                    metadata["rail_fence_rails"],
                ),
                metadata["plaintext"],
            )
            self.assertNotIn("Rail-fence layer: 3-rail", item.prompt)
            self.assertIn("ROUTE RECOVERY:", item.prompt)

        all_encounters = [item for session in sessions for item in session.encounters]
        for item in all_encounters:
            archetype = item.metadata.get("reasoning_archetype")
            if archetype in {
                "key_alignment_inference",
                "integrity_checksum_audit",
                "known_plaintext_checksum",
            }:
                checksum = f"{item.metadata['integrity_checksum']:03d}"
                self.assertIn(checksum, item.metadata["required_evidence"])
                self.assertIn(checksum, item.prompt)

        audit = next(
            item for item in all_encounters
            if item.metadata.get("reasoning_archetype") == "integrity_checksum_audit"
        )
        checksum = f"{audit.metadata['integrity_checksum']:03d}"
        self.assertIn(checksum, audit.metadata["required_evidence"])
        self.assertIn("INTEGRITY CHECK", audit.prompt)
        self.assertNotIn("KNOWN-PLAINTEXT CRIB", audit.prompt)

        locales = ("vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de")
        for locale in locales:
            with self.subTest(locale=locale):
                localized = localize_arcade_prompt(locale, audit.prompt)
                self.assertNotIn("INTEGRITY CHECK:", localized)
                self.assertNotIn("Formula: sum(", localized)

    def test_cipher_expert_does_not_receive_the_master_transposition_layer(self):
        expert = build_session("cipher", "expert", "cipher-expert-layer-gate")
        self.assertTrue(all(item.metadata["rail_fence_rails"] == 0 for item in expert.encounters))

    def test_cipher_adept_bridges_one_and_two_layer_decoding(self):
        session = build_session("cipher", "adept", "cipher-adept-bridge")
        modes = {item.metadata["cipher_mode"] for item in session.encounters}
        self.assertEqual(modes, {"vigenere_only", "classic_layers"})
        for encounter in session.encounters:
            self.assertEqual(encounter.metadata["rail_fence_rails"], 0)
            if encounter.metadata["cipher_mode"] == "vigenere_only":
                self.assertIn("Key clue:", encounter.prompt)
                self.assertNotIn("Second layer: Caesar", encounter.prompt)
            else:
                self.assertIn("Second layer: Caesar", encounter.prompt)
        mean_load = sum(estimate_cognitive_load(item)["score"] for item in session.encounters) / len(session.encounters)
        self.assertGreater(mean_load, 25)
        self.assertLess(mean_load, 45)

    def test_cipher_initiate_methods_are_measured_as_one_step(self):
        encounters = [
            generate_cipher_encounter(f"cipher-one-step-{seed}", 0, "initiate")
            for seed in range(64)
        ]
        for encounter in encounters:
            with self.subTest(mode=encounter.metadata["cipher_mode"]):
                load = estimate_cognitive_load(encounter)
                self.assertEqual(load["components"]["cipher_layers"], 1)
                self.assertEqual(load["components"]["alignment_step"], 0)
                self.assertEqual(load["band"], "introductory")
                self.assertLess(load["score"], 30)

    def test_cipher_initiate_prompts_only_describe_the_active_cipher_layers(self):
        encounters = [
            generate_cipher_encounter(f"cipher-prompt-{seed}", 0, "initiate")
            for seed in range(64)
        ]
        by_mode = {item.metadata["cipher_mode"]: item for item in encounters}
        self.assertEqual(set(by_mode), {"caesar_only", "vigenere_only"})

        caesar = by_mode["caesar_only"]
        self.assertIn("Method: Caesar shift", caesar.prompt)
        self.assertNotIn("Vigenere", caesar.prompt)
        self.assertNotIn("Key clue", caesar.prompt)
        self.assertNotIn("Key length", caesar.prompt)
        self.assertNotIn("Vigenere", caesar.explanation + caesar.reasoning_hint)

        vigenere = by_mode["vigenere_only"]
        self.assertIn("Method: repeating-key Vigenere", vigenere.prompt)
        self.assertIn("Key: ", vigenere.prompt)
        self.assertNotIn("Key clue", vigenere.prompt)
        self.assertNotIn("Caesar", vigenere.prompt)
        self.assertNotIn("Caesar", vigenere.explanation + vigenere.reasoning_hint)

        for encounter in encounters:
            self.assertEqual(encounter.metadata["rail_fence_rails"], 0)
            self.assertNotIn("2-rail fence transposition", encounter.prompt)

    def test_fracture_single_link_check_is_one_step_and_localized_in_all_eight_languages(self):
        encounter = next(
            generate_fracture_encounter("fracture-single-link-locale", index, "initiate")
            for index in range(512)
            if generate_fracture_encounter("fracture-single-link-locale", index, "initiate").metadata["task_form"] == "single_link_check"
        )
        self.assertIn(encounter.answer, {"SAFE", "OVERLOADED"})
        probe_index = encounter.metadata["probe_index"]
        self.assertIsNotNone(probe_index)
        expected_status = (
            "OVERLOADED"
            if encounter.metadata["effective_loads"][probe_index] > encounter.metadata["capacity"]
            else "SAFE"
        )
        self.assertEqual(encounter.answer, expected_status)
        self.assertEqual(encounter.options, ("SAFE", "OVERLOADED"))
        self.assertFalse(encounter.metadata["requires_explanation"])
        self.assertEqual(encounter.metadata["minimum_explanation_words"], 0)
        self.assertIn("PROBE LINK: LINK ", encounter.prompt)
        expected = {
            "vi": ("LIÊN KẾT KIỂM TRA:", "Chỉ kiểm tra liên kết được đánh dấu."),
            "ja": ("プローブリンク：", "マークされたリンクだけを確認してください。"),
            "zh-CN": ("探测链路：", "只检查标记的链路。"),
            "hi": ("जाँच लिंक:", "केवल चिह्नित लिंक जाँचें।"),
            "ko": ("검사 링크:", "표시된 링크만 확인하세요."),
            "es": ("ENLACE DE PRUEBA:", "Revisa solo el enlace marcado."),
            "fr": ("LIAISON TEST :", "Vérifiez uniquement la liaison marquée."),
            "de": ("PRÜFVERBINDUNG:", "Prüfe nur die markierte Verbindung."),
        }
        for locale, phrases in expected.items():
            with self.subTest(locale=locale):
                localized = localize_arcade_prompt(locale, encounter.prompt)
                self.assertIn(phrases[0], localized)
                self.assertIn(phrases[1], localized)
                self.assertNotIn("Check the marked link only.", localized)

    def test_fracture_initiate_single_limit_prompt_is_localized_in_all_eight_languages(self):
        encounter = generate_fracture_encounter("fracture-initiate-locales", 0, "initiate")
        expected = {
            "vi": "LUẬT INITIATE",
            "ja": "INITIATEルール",
            "zh-CN": "INITIATE规则",
            "hi": "INITIATE नियम",
            "ko": "INITIATE 규칙",
            "es": "REGLA INITIATE",
            "fr": "RÈGLE INITIATE",
            "de": "INITIATE-REGEL",
        }
        for locale, phrase in expected.items():
            with self.subTest(locale=locale):
                localized = localize_arcade_prompt(locale, encounter.prompt)
                self.assertIn(phrase, localized)
                self.assertNotIn("INITIATE RULE:", localized)
                self.assertNotIn("FRACTURE / SINGLE-LIMIT SCAN", localized)

    def test_fracture_task_forms_are_distinct_cognitive_signatures(self):
        forms = {
            "overload_scan",
            "safe_link_count",
            "boundary_link_scan",
            "single_link_check",
        }
        signatures = {
            cognitive_signature(SimpleNamespace(
                game="fracture",
                metadata={"task_form": form, "rule_mix": [form], "variant": "global_reactor_limit"},
                mechanic="dual_capacity_bus_isolation",
            ))
            for form in forms
        }
        self.assertEqual(len(signatures), len(forms))

    def test_fracture_single_link_fingerprint_preserves_probe_position(self):
        encounter = next(
            generate_fracture_encounter("fracture-probe-fingerprint", index, "initiate")
            for index in range(512)
            if generate_fracture_encounter("fracture-probe-fingerprint", index, "initiate").metadata["task_form"] == "single_link_check"
        )
        first = dict(encounter.metadata)
        second = dict(encounter.metadata)
        second["probe_index"] = (int(first["probe_index"]) + 1) % len(first["loads"])
        first_view = SimpleNamespace(game="fracture", metadata=first, mechanic=encounter.mechanic)
        second_view = SimpleNamespace(game="fracture", metadata=second, mechanic=encounter.mechanic)
        self.assertNotEqual(
            structural_fingerprint(first_view),
            structural_fingerprint(second_view),
        )

    def test_fracture_adept_mixes_local_and_global_bottlenecks(self):
        session = build_session("fracture", "adept", "fracture-adept-task-mix")
        sources = {item.metadata["overload_source"] for item in session.encounters}
        self.assertEqual(sources, {"local_bus", "reactor"})
        forms = {item.metadata["task_form"] for item in session.encounters}
        self.assertGreaterEqual(len(forms), 2)
        self.assertTrue(forms.issubset({
            "overload_scan", "governing_limit", "boundary_link_scan",
        }))
        combinations = {
            (item.metadata["task_form"], item.metadata["overload_source"])
            for item in session.encounters
        }
        self.assertEqual(len(combinations), 4)
        for encounter in session.encounters:
            self.assertEqual(encounter.metadata["variant"], "dual_capacity_bus")
            self.assertIn("Safe iff effective load", encounter.prompt)
            self.assertIn("local bus cap", encounter.prompt)
            self.assertTrue(encounter.metadata["requires_explanation"])
            self.assertGreater(encounter.metadata["minimum_explanation_words"], 0)
            if encounter.metadata["task_form"] == "governing_limit":
                self.assertIn("1 = local BUS CAP; 2 = global REACTOR LIMIT", encounter.prompt)
                self.assertEqual(encounter.options, tuple(encounter.metadata["telemetry_rows"]))
                self.assertIn(encounter.answer, encounter.options)
                expected_code = "1" if encounter.metadata["overload_source"] == "local_bus" else "2"
                self.assertEqual(encounter.metadata["governing_option"], expected_code)
                self.assertIn(expected_code, encounter.metadata["accepted_answers"])
                self.assertIn(encounter.metadata["required_first_line"], encounter.metadata["accepted_answers"])
                self.assertIn(f"OPTION {expected_code}", encounter.metadata["required_evidence"])
                self.assertTrue(encounter.metadata["required_first_line"])

    def test_fracture_adept_seed_pool_covers_boundary_task(self):
        encounters = [
            generate_fracture_encounter(f"fracture-adept-form-pool:{seed}", seed, "adept")
            for seed in range(64)
        ]
        self.assertEqual(
            {item.metadata["task_form"] for item in encounters},
            {"overload_scan", "governing_limit", "boundary_link_scan"},
        )
        boundary = next(
            item for item in encounters
            if item.metadata["task_form"] == "boundary_link_scan"
        )
        self.assertIn("equals the reactor limit", boundary.prompt)
        overloaded_letter = chr(65 + boundary.metadata["overloaded_index"])
        self.assertEqual(
            boundary.metadata["required_first_line"],
            f"LINK {boundary.metadata['boundary_letter']} IS AT THE LIMIT",
        )
        self.assertIn(boundary.metadata["boundary_letter"], boundary.answer)
        self.assertTrue(boundary.metadata["requires_explanation"])
        expected = {
            "vi": "Xác định liên kết có LOAD bằng giới hạn lò phản ứng.",
            "ja": "LOADがリアクター上限と等しい境界リンクを特定",
            "zh-CN": "找出LOAD恰好等于反应堆上限的边界链路",
            "hi": "उस सीमा लिंक की पहचान करें जिसका LOAD रिएक्टर सीमा के बराबर है",
            "ko": "LOAD가 원자로 한도와 같은 경계 링크를 찾으세요",
            "es": "Identifica el enlace cuyo LOAD es igual al límite del reactor",
            "fr": "Identifiez la liaison dont LOAD est égal à la limite du réacteur",
            "de": "Finde die Verbindung, deren LOAD der Reaktorgrenze entspricht",
        }
        for locale, phrase in expected.items():
            with self.subTest(locale=locale):
                self.assertIn(phrase, localize_arcade_prompt(locale, boundary.prompt))

    def test_fracture_adept_governing_limit_task_is_localized(self):
        encounter = next(
            generate_fracture_encounter("fracture-governing-limit-locales", index, "adept")
            for index in range(64)
            if generate_fracture_encounter("fracture-governing-limit-locales", index, "adept").metadata["task_form"] == "governing_limit"
        )
        expected = {
            "vi": "Giới hạn nào gây quá tải?",
            "ja": "過負荷の原因となる上限はどれですか？",
            "zh-CN": "哪个限制导致过载？",
            "hi": "ओवरलोड किस सीमा के कारण है?",
            "ko": "과부하를 일으키는 한도는 무엇인가요?",
            "es": "¿Qué límite causa la sobrecarga?",
            "fr": "Quelle limite provoque la surcharge ?",
            "de": "Welche Grenze verursacht die Überlastung?",
        }
        for locale, phrase in expected.items():
            with self.subTest(locale=locale):
                localized = localize_arcade_prompt(locale, encounter.prompt)
                self.assertIn(phrase, localized)
                self.assertNotIn("Which limit causes the overload", localized)

    def test_fracture_adept_dual_capacity_rule_is_localized(self):
        encounter = generate_fracture_encounter("fracture-adept-rule-locales", 0, "adept")
        expected = {
            "vi": "An toàn khi tải hiệu dụng",
            "ja": "実効負荷がリアクター上限とローカルバス上限",
            "zh-CN": "仅当有效负载同时不超过反应堆上限",
            "hi": "सुरक्षित तभी जब प्रभावी लोड रिएक्टर सीमा",
            "ko": "유효 부하가 원자로 한도와 로컬 버스 용량",
            "es": "Seguro si la carga efectiva",
            "fr": "Sûr si la charge effective",
            "de": "Sicher, wenn effektive Last",
        }
        for locale, phrase in expected.items():
            with self.subTest(locale=locale):
                localized = localize_arcade_prompt(locale, encounter.prompt)
                self.assertIn(phrase, localized)
                self.assertNotIn("Safe iff effective load", localized)

    def test_fracture_adept_boundary_scan_copy_is_localized(self):
        encounter = next(
            generate_fracture_encounter("fracture-boundary-locales", index, "adept")
            for index in range(128)
            if generate_fracture_encounter("fracture-boundary-locales", index, "adept").metadata["task_form"] == "boundary_link_scan"
        )
        expected = {
            "vi": "Xác định liên kết có LOAD bằng giới hạn lò phản ứng",
            "ja": "LOADがリアクター上限と等しい境界リンクを特定",
            "zh-CN": "找出LOAD恰好等于反应堆上限的边界链路",
            "hi": "उस सीमा लिंक की पहचान करें जिसका LOAD रिएक्टर सीमा के बराबर",
            "ko": "LOAD가 원자로 한도와 같은 경계 링크를 찾으세요",
            "es": "Identifica el enlace cuyo LOAD es igual al límite del reactor",
            "fr": "Identifiez la liaison dont LOAD est égal à la limite du réacteur",
            "de": "Finde die Verbindung, deren LOAD der Reaktorgrenze entspricht",
        }
        for locale, phrase in expected.items():
            with self.subTest(locale=locale):
                localized = localize_arcade_prompt(locale, encounter.prompt)
                self.assertIn(phrase, localized)
                self.assertNotIn("Identify the boundary link whose LOAD equals", localized)

    def test_fracture_initiate_overload_scan_copy_is_localized(self):
        encounter = next(
            generate_fracture_encounter("fracture-overload-locales", index, "initiate")
            for index in range(128)
            if generate_fracture_encounter("fracture-overload-locales", index, "initiate").metadata["task_form"] == "overload_scan"
        )
        expected = {
            "vi": "Tìm liên kết duy nhất có LOAD vượt giới hạn lò phản ứng",
            "ja": "LOADがリアクター上限を超える唯一のリンク",
            "zh-CN": "找出LOAD高于反应堆上限的唯一链路",
            "hi": "वह एकमात्र लिंक खोजें जिसका LOAD रिएक्टर सीमा से अधिक",
            "ko": "LOAD가 원자로 한도를 초과하는 링크 하나",
            "es": "Encuentra el único enlace cuyo LOAD supera",
            "fr": "Trouvez la seule liaison dont LOAD dépasse",
            "de": "Finde die einzige Verbindung, deren LOAD über",
        }
        for locale, phrase in expected.items():
            with self.subTest(locale=locale):
                localized = localize_arcade_prompt(locale, encounter.prompt)
                self.assertIn(phrase, localized)
                self.assertNotIn("Find the one link whose LOAD is above", localized)

    def test_cipher_initiate_mode_copy_is_localized_in_all_nine_languages(self):
        encounters = [
            generate_cipher_encounter(f"cipher-localization-{seed}", 0, "initiate")
            for seed in range(64)
        ]
        by_mode = {item.metadata["cipher_mode"]: item for item in encounters}
        locales = ("vi", "ja", "zh-CN", "hi", "ko", "es", "fr", "de")
        for locale in locales:
            caesar_prompt = localize_arcade_prompt(locale, by_mode["caesar_only"].prompt)
            vigenere_prompt = localize_arcade_prompt(locale, by_mode["vigenere_only"].prompt)
            self.assertNotIn("CIPHER WORKBENCH", caesar_prompt, locale)
            self.assertNotIn("Undo the Caesar shift", caesar_prompt, locale)
            self.assertNotIn("Repeating-key Vigenere", vigenere_prompt, locale)
            self.assertNotIn("Undo the repeating-key Vigenere", vigenere_prompt, locale)
            self.assertNotIn("Caesar shift by", caesar_prompt, locale)
            self.assertNotIn("2-rail fence transposition", caesar_prompt, locale)
            self.assertNotIn("2-rail fence transposition", vigenere_prompt, locale)
            self.assertNotIn("Key: ", vigenere_prompt, locale)

    def test_cipher_route_recovery_prompt_is_localized_in_all_eight_languages(self):
        session = build_session("cipher", "nightmare", "cipher-route-localization")
        encounter = next(
            item for item in session.encounters
            if item.metadata.get("reasoning_archetype") == "rail_fence_route_recovery"
        )
        expected = {
            "vi": "KHÔI PHỤC TUYẾN",
            "ja": "ルート復元",
            "zh-CN": "路线恢复",
            "hi": "रूट पुनर्प्राप्ति",
            "ko": "경로 복원",
            "es": "RECUPERACIÓN DE RUTA",
            "fr": "RÉCUPÉRATION DE PARCOURS",
            "de": "ROUTENWIEDERHERSTELLUNG",
        }
        for locale, phrase in expected.items():
            with self.subTest(locale=locale):
                localized = localize_arcade_prompt(locale, encounter.prompt)
                self.assertIn(phrase, localized)
                self.assertNotIn("ROUTE RECOVERY:", localized)
                self.assertNotIn("ROUTE CRIB:", localized)
                self.assertNotIn("Test 2-, 3-, and 4-rail routes", localized)
                self.assertNotIn("Reverse the route before the other cipher layers.", localized)

    def test_raid_initiate_two_strike_rule_is_localized_in_all_eight_languages(self):
        encounter = generate_raid_encounter("raid-initiate-locales", 0, "initiate")
        expected = {
            "vi": "Chọn phản ứng theo chiến thuật",
            "ja": "各意図に戦術どおり",
            "zh-CN": "根据战术应对每个意图",
            "hi": "हर इरादे के लिए रणनीति",
            "ko": "각 의도에 맞는 전술 대응",
            "es": "Elige la respuesta doctrinal",
            "fr": "Choisissez la réponse doctrinale",
            "de": "Wähle für jede Absicht",
        }
        for locale, phrase in expected.items():
            with self.subTest(locale=locale):
                localized = localize_arcade_prompt(locale, encounter.prompt)
                self.assertIn(phrase, localized)
                self.assertNotIn("Choose the doctrine response", localized)

    def test_fracture_adept_always_introduces_the_second_capacity_limit(self):
        encounters = [
            generate_fracture_encounter(f"fracture-adept-dual-{seed}", seed, "adept")
            for seed in range(64)
        ]
        self.assertTrue(all(item.metadata["variant"] == "dual_capacity_bus" for item in encounters))
        self.assertEqual(
            {item.metadata["overload_source"] for item in encounters},
            {"local_bus", "reactor"},
        )
        for item in encounters:
            load = estimate_cognitive_load(item)
            self.assertEqual(load["components"]["active_capacity_limits"], 2)

    def test_fracture_adept_session_exposes_both_overload_sources(self):
        session = build_session("fracture", "adept", "fracture-adept-source-mix")
        self.assertEqual(
            {item.metadata["overload_source"] for item in session.encounters},
            {"local_bus", "reactor"},
        )
        for item in session.encounters:
            self.assertEqual(item.metadata["variant"], "dual_capacity_bus")
            self.assertIn("BUS CAP", item.prompt)

    def test_fracture_load_estimate_scales_with_tier_for_same_seed(self):
        tiers = ("initiate", "adept", "expert", "master", "nightmare", "impossible")
        scores = [
            estimate_cognitive_load(build_session("fracture", tier, "fracture-load-progression").current)["score"]
            for tier in tiers
        ]
        self.assertEqual(scores, sorted(scores))
        self.assertGreater(scores[1], scores[0])
        self.assertGreater(scores[-1], scores[0])

    def test_raid_load_estimate_scales_with_tier_for_same_seed(self):
        tiers = ("initiate", "adept", "expert", "master", "nightmare", "impossible")
        scores = [
            estimate_cognitive_load(build_session("raid", tier, "raid-load-progression").current)["score"]
            for tier in tiers
        ]
        self.assertEqual(scores, sorted(scores))
        self.assertGreaterEqual(scores[1], 30)
        self.assertGreater(scores[-1], scores[0])

    def test_cipher_and_raid_load_scores_do_not_increase_from_tier_labels_alone(self):
        for game, tier in (("cipher", "expert"), ("raid", "expert")):
            encounter = build_session(game, tier, f"tier-label-neutrality:{game}").current
            low = dict(encounter.metadata)
            high = dict(encounter.metadata)
            low["tier_rank"] = 1
            high["tier_rank"] = 5
            low_score = estimate_cognitive_load(SimpleNamespace(
                game=game, metadata=low, mechanic=encounter.mechanic,
            ))["score"]
            high_score = estimate_cognitive_load(SimpleNamespace(
                game=game, metadata=high, mechanic=encounter.mechanic,
            ))["score"]
            self.assertEqual(
                low_score, high_score,
                f"{game} score must come from mechanics, not a tier-label bonus",
            )

        starter = generate_cipher_encounter(
            "tier-label-neutrality:disclosed", 0, "initiate"
        )
        disclosed_low = dict(starter.metadata)
        disclosed_high = dict(starter.metadata)
        disclosed_low["tier_rank"] = 0
        disclosed_high["tier_rank"] = 5
        self.assertEqual(
            estimate_cognitive_load(SimpleNamespace(
                game="cipher", metadata=disclosed_low, mechanic=starter.mechanic,
            ))["score"],
            estimate_cognitive_load(SimpleNamespace(
                game="cipher", metadata=disclosed_high, mechanic=starter.mechanic,
            ))["score"],
            "fully disclosed Cipher methods must not gain difficulty from tier_rank alone",
        )

    def test_raid_doctrines_are_distinct_cognitive_profiles(self):
        doctrines = ("Fortress Counter", "Disruption Breach", "Overload Reversal", "Precision Guard")
        profiles = {
            cognitive_signature(SimpleNamespace(metadata={"doctrine": doctrine}, mechanic="raid"))
            for doctrine in doctrines
        }
        self.assertEqual(len(profiles), 4)

    def test_initiate_raid_load_is_not_automatically_advanced(self):
        encounter = build_session("raid", "initiate", "quality-raid-load").current
        result = estimate_cognitive_load(encounter)
        self.assertEqual(result["band"], "introductory")
        self.assertEqual(result["components"]["required_correct_strikes"], 2)
        self.assertIn("distinct_responses", result["components"])
        self.assertIn("tactical_turns", result["components"])

    def test_every_engine_has_a_genuinely_easy_entry_tier_and_progressive_load(self):
        tiers = ("initiate", "adept", "expert", "master", "nightmare", "impossible")
        for game in ("paradox", "fracture", "cipher", "raid"):
            by_tier = {}
            for tier in tiers:
                encounters = [
                    encounter
                    for seed in range(8)
                    for encounter in build_session(
                        game, tier, f"balanced-difficulty:{game}:{seed}"
                    ).encounters
                ]
                by_tier[tier] = encounters
            for encounter in by_tier["initiate"]:
                load = estimate_cognitive_load(encounter)
                self.assertLess(
                    load["score"], 30,
                    f"{game} Initiate should stay introductory: {load}",
                )
                self.assertFalse(encounter.metadata.get("requires_explanation", False))
                self.assertEqual(encounter.metadata.get("minimum_explanation_words", 0), 0)
            mean_loads = [
                sum(estimate_cognitive_load(item)["score"] for item in by_tier[tier])
                / len(by_tier[tier])
                for tier in tiers
            ]
            self.assertEqual(
                mean_loads, sorted(mean_loads),
                f"{game} difficulty should rise progressively: {mean_loads}",
            )

    def test_load_estimate_is_bounded_for_every_engine(self):
        for game in ("paradox", "fracture", "cipher", "raid"):
            encounter = build_session(game, "expert", "quality-load-" + game).current
            result = estimate_cognitive_load(encounter)
            self.assertGreaterEqual(result["score"], 0)
            self.assertLessEqual(result["score"], 100)
            self.assertGreaterEqual(result["estimated_steps"], 1)
            self.assertIn(result["band"], {"introductory", "moderate", "challenging", "advanced"})

    def test_seed_sweep_is_reproducible_and_has_no_duplicate_fingerprints(self):
        first = run_seed_sweep("raid", "expert", range(8))
        second = run_seed_sweep("raid", "expert", range(8))
        self.assertEqual(_without_generation_latency(first), _without_generation_latency(second))
        self.assertEqual(first["seeds_checked"], 8)
        self.assertEqual(first["duplicate_question_count"], 0)
        self.assertEqual(first["encounters_checked"], first["unique_question_fingerprints"])

    def test_seed_sweep_reports_structural_repeats_separately(self):
        first = run_seed_sweep("cipher", "initiate", range(6))
        second = run_seed_sweep("cipher", "initiate", range(6))
        self.assertEqual(first["structural_repeat_count"], second["structural_repeat_count"])
        self.assertEqual(first["structural_profile_distribution"], second["structural_profile_distribution"])
        self.assertGreaterEqual(first["unique_structural_fingerprints"], 1)
        self.assertGreaterEqual(first["structural_repeat_rate"], 0.0)
        self.assertLessEqual(first["structural_repeat_rate"], 1.0)
        self.assertGreaterEqual(first["within_session_structural_repeat_count"], 0)
        self.assertGreaterEqual(first["within_session_unique_structures"], 1)
        self.assertGreaterEqual(first["mean_unique_structures_per_session"], 1.0)
        self.assertGreaterEqual(first["within_session_structural_repeat_rate"], 0.0)
        self.assertLessEqual(first["within_session_structural_repeat_rate"], 1.0)
        self.assertGreaterEqual(first["within_session_cognitive_repeat_count"], 0)
        self.assertGreaterEqual(first["mean_unique_cognitive_profiles_per_session"], 1.0)
        self.assertGreaterEqual(first["min_unique_cognitive_profiles_per_session"], 1)
        self.assertGreaterEqual(
            first["max_unique_cognitive_profiles_per_session"],
            first["min_unique_cognitive_profiles_per_session"],
        )

    def test_full_engine_tier_matrix_covers_all_cells_and_is_reproducible(self):
        games = ("paradox", "fracture", "cipher", "raid")
        tiers = ("initiate", "adept", "expert", "master", "nightmare", "impossible")
        first = run_calibration_matrix(games, tiers, range(3))
        second = run_calibration_matrix(games, tiers, range(3))
        self.assertEqual(_without_generation_latency(first), _without_generation_latency(second))
        self.assertEqual(first["matrix_cells"], 24)
        self.assertEqual(first["seeds_per_cell"], 3)
        self.assertEqual(len(first["cells"]), 24)
        self.assertEqual(first["encounters_checked"], 3 * sum(
            {"initiate": 3, "adept": 4, "expert": 5, "master": 6,
             "nightmare": 7, "impossible": 8}[tier] for _game in games for tier in tiers
        ))
        self.assertGreaterEqual(first["duplicate_rate"], 0.0)
        self.assertLessEqual(first["duplicate_rate"], 1.0)
        self.assertEqual(sum(first["load_distribution"].values()), first["encounters_checked"])
        self.assertGreaterEqual(first["unique_structural_fingerprints"], 1)
        self.assertEqual(
            first["structural_repeat_count"],
            sum(cell["structural_repeat_count"] for cell in first["cells"]),
        )
        self.assertEqual(
            first["unique_structural_fingerprints"],
            sum(cell["unique_structural_fingerprints"] for cell in first["cells"]),
        )
        self.assertEqual(
            first["cross_cell_structural_overlap_count"],
            first["unique_structural_fingerprints"]
            - first["unique_structural_profiles_across_matrix"],
        )
        self.assertGreaterEqual(first["unique_structural_profiles_across_matrix"], 1)
        self.assertGreaterEqual(first["cross_cell_structural_overlap_count"], 0)
        self.assertEqual(
            first["within_session_structural_repeat_count"],
            sum(cell["within_session_structural_repeat_count"] for cell in first["cells"]),
        )
        self.assertEqual(
            first["within_session_unique_structures"],
            sum(cell["within_session_unique_structures"] for cell in first["cells"]),
        )
        self.assertGreaterEqual(first["within_session_structural_repeat_rate"], 0.0)
        self.assertLessEqual(first["within_session_structural_repeat_rate"], 1.0)
        self.assertGreaterEqual(first["mean_unique_structures_per_session"], 1.0)

    def test_aggregate_analytics_and_empty_input(self):
        result = aggregate_player_analytics([
            {"finished": True, "attempts": 4, "correct_answers": 3, "wrong_answers": 1,
             "hints_used": 1, "encounters_total": 3, "first_try_solves": 2},
            {"finished": False, "attempts": 2, "correct_answers": 1, "wrong_answers": 1,
             "hints_used": 0, "encounters_total": 3, "first_try_solves": 1},
        ])
        self.assertEqual(result["sessions"], 2)
        self.assertEqual(result["completion_rate"], 0.5)
        self.assertEqual(result["answer_accuracy"], 0.6667)
        self.assertEqual(result["hint_rate"], 0.1667)
        self.assertEqual(aggregate_player_analytics([])["sessions"], 0)

    def test_session_summary_exposes_first_try_solves_without_raw_answers(self):
        session = build_session("raid", "initiate", "quality-first-try")
        session.submit("TACTICAL VICTORY")
        summary = session.summary()
        self.assertEqual(summary["first_try_solves"], 1)
        self.assertNotIn("answers", summary)
        self.assertNotIn("player_id", summary)


    def test_partial_outcomes_are_not_promoted_to_full_answers(self):
        cases = (
            ("raid", "expert", "quality-partial-raid", "WARDEN DEFEATED"),
            ("cipher", "expert", "quality-partial-cipher", "DECODED MESSAGE"),
            ("paradox", "expert", "quality-partial-paradox", "E-01 occurred"),
        )
        for game, tier, seed, partial in cases:
            with self.subTest(game=game):
                session = build_session(game, tier, seed)
                result = session.submit(partial)
                self.assertFalse(result["correct"])
                self.assertEqual(session.current_index, 0)


if __name__ == "__main__":
    unittest.main()
