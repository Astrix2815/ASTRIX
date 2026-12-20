import unittest
from museum.config import GEODE_STONES

from museum.community_retrieval import (
    build_knowledge_corpus,
    clear_retrieval_cache,
    retrieve_repository_context,
    retrieval_cache_stats,
)


class RepositoryRetrievalTests(unittest.TestCase):
    def test_retrieves_geode_cost_from_authoritative_config(self):
        result = retrieve_repository_context("How much does Astral Geode Stone cost?", "en")
        self.assertIsNotNone(result)
        self.assertIn(f"{GEODE_STONES['astral']['cost']:,}", result)
        self.assertIn("museum/config.py:GEODE_STONES.astral", result)

    def test_retrieves_shop_item_details(self):
        result = retrieve_repository_context("What does the AFK Expedition Radar do?", "en")
        self.assertIsNotNone(result)
        self.assertIn("AFK Expedition Radar", result)
        self.assertIn("36h", result)

    def test_retrieves_runtime_command_catalogue(self):
        catalog = ({
            "name": "timezone",
            "aliases": "tz",
            "signature": "set <iana_zone>",
            "description": "Set your preferred timezone for local time and date-based recaps.",
            "category": "MuseumGame",
        },)
        result = retrieve_repository_context(
            "How do I use the timezone command?",
            "en",
            command_catalog=catalog,
        )
        self.assertIsNotNone(result)
        self.assertIn("a timezone", result)
        self.assertIn("runtime command catalogue", result)

    def test_unsupported_general_question_does_not_return_random_repository_facts(self):
        self.assertIsNone(
            retrieve_repository_context("What is my favorite color?", "en")
        )

    def test_game_filter_excludes_unrelated_game_guides(self):
        result = retrieve_repository_context(
            "Genshin Impact character build archive",
            "en",
            game="hsr",
        )
        if result:
            self.assertNotIn("Genshin Impact", result)

    def test_multilingual_geode_aliases_retrieve_same_source(self):
        cases = {
            "en": "astral geode",
            "vi": "đá astral",
            "ja": "アストラルジオード",
            "zh-CN": "星界晶石",
            "ko": "아스트랄 지오드",
            "hi": "एस्ट्रल जियोड",
            "es": "geoda astral",
            "fr": "géode astrale",
            "de": "Astral-Geode",
        }
        for language, query in cases.items():
            with self.subTest(language=language):
                result = retrieve_repository_context(query, language)
                self.assertIsNotNone(result)
                self.assertIn("GEODE_STONES.astral", result)

    def test_mixed_language_queries_retrieve_authoritative_facts(self):
        cases = (
            ("cho minh biet astral geode cost bao nhieu", "en"),
            ("how much la astral geode vay", "vi"),
            ("cuanto cuesta astral geode rn", "es"),
            ("Astral Geode の price はいくら", "ja"),
        )
        for query, reply_locale in cases:
            with self.subTest(query=query, reply_locale=reply_locale):
                result = retrieve_repository_context(query, reply_locale)
                self.assertIsNotNone(result)
                self.assertIn("GEODE_STONES.astral", result)

    def test_mixed_language_tokenization_uses_input_and_ui_locale_views(self):
        from museum.community_retrieval import _tokens
        tokens = _tokens("cho minh biet astral geode cost bao nhieu", "en")
        self.assertIn("astral", tokens)
        self.assertIn("geode", tokens)
        self.assertIn("cost", tokens)
        # Alias expansion is deduplicated rather than multiplying BM25 term counts.
        self.assertEqual(tokens.count("geode"), 1)

    def test_bm25_document_index_is_reused_for_repeated_queries(self):
        clear_retrieval_cache()
        first = retrieve_repository_context("Astral Geode price", "en")
        after_first = retrieval_cache_stats()
        second = retrieve_repository_context("Astral Geode cost", "en")
        after_second = retrieval_cache_stats()
        self.assertIsNotNone(first)
        self.assertIsNotNone(second)
        self.assertEqual(after_first["misses"], 1)
        self.assertEqual(after_second["misses"], 1)
        self.assertGreaterEqual(after_second["hits"], 1)

    def test_bm25_cache_is_separated_by_language_and_command_corpus(self):
        clear_retrieval_cache()
        retrieve_repository_context("Astral Geode price", "en")
        retrieve_repository_context("Astral Geode price", "vi")
        catalog_a = ({
            "name": "timezone", "aliases": "tz", "signature": "set <zone>",
            "description": "Set timezone", "category": "utility",
        },)
        catalog_b = ({
            "name": "timezone", "aliases": "tz", "signature": "set <zone>",
            "description": "Set timezone and local recap language", "category": "utility",
        },)
        retrieve_repository_context("timezone command", "en", command_catalog=catalog_a)
        retrieve_repository_context("timezone command", "en", command_catalog=catalog_b)
        stats = retrieval_cache_stats()
        self.assertEqual(stats["misses"], 4)
        self.assertLessEqual(stats["size"], stats["max_size"])



    def test_query_tokens_are_cached_as_immutable_results(self):
        from museum.community_retrieval import _tokens
        clear_retrieval_cache()
        query = "What does Astral Geode cost?"
        first = _tokens(query, "en")
        first_stats = retrieval_cache_stats()
        second = _tokens(query, "en")
        second_stats = retrieval_cache_stats()
        self.assertEqual(first, second)
        self.assertGreaterEqual(second_stats["token_hits"], 1)
        self.assertEqual(first_stats["token_misses"], 1)
        self.assertLessEqual(second_stats["token_size"], 4096)


    def test_repository_query_results_are_cached_without_crossing_locale_or_catalogue(self):
        from museum.community_retrieval import retrieve_repository_documents
        clear_retrieval_cache()
        first = retrieve_repository_documents("Astral Geode price", "en")
        after_first = retrieval_cache_stats()
        second = retrieve_repository_documents("Astral Geode price", "en")
        after_second = retrieval_cache_stats()
        self.assertEqual(first, second)
        self.assertEqual(after_first["query_misses"], 1)
        self.assertGreaterEqual(after_second["query_hits"], 1)
        retrieve_repository_documents("Astral Geode price", "vi")
        after_locale = retrieval_cache_stats()
        self.assertEqual(after_locale["query_misses"], 2)
        catalog = ({
            "name": "timezone", "aliases": "tz", "signature": "set <zone>",
            "description": "Set timezone", "category": "utility",
        },)
        retrieve_repository_documents("timezone command", "en", command_catalog=catalog)
        after_catalog = retrieval_cache_stats()
        self.assertEqual(after_catalog["query_misses"], 3)

    def test_multilingual_normalization_views_are_cached_and_reused(self):
        from museum.community_retrieval import _normalization_views
        clear_retrieval_cache()
        query = "Astral Geode giá bao nhiêu?"
        first = _normalization_views(query, "vi")
        first_stats = retrieval_cache_stats()
        second = _normalization_views(query, "vi")
        second_stats = retrieval_cache_stats()
        self.assertEqual(first, second)
        self.assertGreaterEqual(second_stats["normalization_hits"], 1)
        self.assertEqual(first_stats["normalization_misses"], 1)
        self.assertLessEqual(second_stats["normalization_size"], 4096)

    def test_cross_language_price_terms_expand_to_shared_concept(self):
        from museum.community_retrieval import _tokens
        cases = (
            ("How much does Astral Geode cost?", "en"),
            ("đá Astral giá bao nhiêu", "vi"),
            ("Astral Geode いくら", "ja"),
            ("星界晶石 多少钱", "zh-CN"),
            ("아스트랄 지오드 얼마", "ko"),
            ("cuánto cuesta Astral Geode", "es"),
            ("combien coûte Astral Geode", "fr"),
            ("was kostet Astral Geode", "de"),
        )
        for query, language in cases:
            with self.subTest(query=query):
                self.assertIn("price", _tokens(query, language))

    def test_retrieval_exposes_source_provenance_and_freshness(self):
        result = retrieve_repository_context("Genshin Impact character build archive", "en")
        self.assertIsNotNone(result)
        self.assertIn("[SOURCE META]", result)
        self.assertIn("updated=", result)
        self.assertIn("group=curated-guide-index", result)
        self.assertRegex(result, r"freshness=(fresh|aging|stale)")
        self.assertRegex(result, r"updated=2026-\d{2}-\d{2}")

    def test_corpus_sources_are_explicit_and_unique(self):
        docs = build_knowledge_corpus()
        ids = [doc.id for doc in docs]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(doc.source for doc in docs))
        self.assertGreater(len(docs), 30)


if __name__ == "__main__":
    unittest.main()
