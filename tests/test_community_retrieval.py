import unittest

from museum.community_retrieval import build_knowledge_corpus, retrieve_repository_context


class RepositoryRetrievalTests(unittest.TestCase):
    def test_retrieves_geode_cost_from_authoritative_config(self):
        result = retrieve_repository_context("How much does Astral Geode Stone cost?", "en")
        self.assertIsNotNone(result)
        self.assertIn("1,800", result)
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

    def test_corpus_sources_are_explicit_and_unique(self):
        docs = build_knowledge_corpus()
        ids = [doc.id for doc in docs]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(doc.source for doc in docs))
        self.assertGreater(len(docs), 30)


if __name__ == "__main__":
    unittest.main()
