import unittest
from datetime import datetime, timezone

from museum.community_external_sources import compare_sources, normalize_url, page_fingerprint, page_freshness, _TextExtractor


class ExternalSourceSafetyTests(unittest.TestCase):
    def test_only_https_public_hostnames_and_standard_port_are_accepted(self):
        clean, host = normalize_url("https://example.com/path?q=1#fragment")
        self.assertEqual(host, "example.com")
        self.assertEqual(clean, "https://example.com/path?q=1")
        for url in (
            "http://example.com",
            "https://127.0.0.1/private",
            "https://localhost/",
            "https://example.com:8443/",
            "https://user:pass@example.com/",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                normalize_url(url)

    def test_html_extractor_ignores_script_and_navigation(self):
        parser = _TextExtractor()
        parser.feed(
            "<html><head><title>Official Guide</title><script>secret()</script></head>"
            "<body><nav>menu noise</nav><article><h1>Game rules</h1>"
            "<p>Mythic pity is 100 pulls.</p></article></body></html>"
        )
        visible = " ".join(parser.parts)
        self.assertIn("Mythic pity is 100 pulls.", visible)
        self.assertNotIn("secret", visible)
        self.assertNotIn("menu noise", visible)
        self.assertEqual(" ".join(parser.title_parts), "Official Guide")

    def test_comparison_flags_different_numbers_in_similar_claim_context(self):
        today = datetime.now(timezone.utc).date().isoformat()
        pages = [
            {"host": "official.example", "text": "The Mythic pity limit is 100 pulls for every banner.", "updated_at": today},
            {"host": "guide.example", "text": "The Mythic pity limit is 120 pulls for every banner.", "updated_at": today},
        ]
        result = compare_sources(pages, "What is the Mythic pity limit?")
        self.assertEqual(result["independent_domain_count"], 2)
        self.assertTrue(result["numeric_disagreement"])
        self.assertFalse(result["auto_approved"])
        self.assertTrue(result["human_review_required"])
        self.assertGreater(result["query_relevance"][0]["query_term_coverage"], 0)

    def test_unrelated_numbers_do_not_create_claim_conflict(self):
        pages = [
            {"host": "one.example", "text": "Mythic pity is 100 pulls. The shop sells 5 tokens.", "updated_at": None},
            {"host": "two.example", "text": "The museum has 12 rooms. A daily quest gives 3 coins.", "updated_at": None},
        ]
        result = compare_sources(pages)
        self.assertEqual(result["numeric_disagreement"], [])
        self.assertEqual(result["freshness"], "unknown")

    def test_fingerprint_ignores_whitespace_and_retrieval_metadata(self):
        first = {"text": "Official   Mythic Guide", "retrieved_at": "2026-12-01"}
        second = {"text": "official Mythic\nGuide", "retrieved_at": "2026-12-14"}
        self.assertEqual(page_fingerprint(first), page_fingerprint(second))
        self.assertNotEqual(
            page_fingerprint(first),
            page_fingerprint({"text": "Official Mythic Guide revised"}),
        )

    def test_page_freshness_never_assumes_unknown_or_future_dates_are_fresh(self):
        self.assertEqual(page_freshness(None), "unknown")
        self.assertEqual(page_freshness("2099-01-01"), "unknown")
        self.assertEqual(page_freshness("2020-01-01"), "stale")

    def test_duplicate_pages_from_same_domain_are_not_independent(self):
        pages = [
            {"host": "same.example", "text": "Mythic pity is 100 pulls.", "updated_at": None},
            {"host": "same.example", "text": "Mythic pity is 100 pulls.", "updated_at": None},
        ]
        result = compare_sources(pages)
        self.assertEqual(result["source_count"], 2)
        self.assertEqual(result["independent_domain_count"], 1)
        self.assertTrue(any("Only one independent domain" in warning for warning in result["warnings"]))


if __name__ == "__main__":
    unittest.main()
