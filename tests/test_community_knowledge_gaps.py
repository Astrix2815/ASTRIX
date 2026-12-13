import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from museum.community_knowledge_gaps import KnowledgeGapStore, is_knowledge_question


class KnowledgeGapStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "astrix-ai.sqlite3")
        self.store = KnowledgeGapStore(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_question_detection_ignores_casual_chat(self):
        self.assertTrue(is_knowledge_question("How does the Curio archive work?"))
        self.assertTrue(is_knowledge_question("Astral Geode giá bao nhiêu"))
        self.assertFalse(is_knowledge_question("hello, how are you doing today"))
        self.assertFalse(is_knowledge_question("That was a great pull"))

    def test_capture_is_disabled_until_guild_opt_in(self):
        self.assertFalse(self.store.capture(123, "How does the Curio archive work?", "en"))
        self.assertEqual(self.store.list_pending(123), [])
        self.assertTrue(self.store.enable(123))
        self.assertTrue(self.store.capture(123, "How does the Curio archive work?", "en"))
        self.assertEqual(len(self.store.list_pending(123)), 1)

    def test_repeated_questions_are_aggregated_without_author_or_channel_ids(self):
        self.store.enable(123)
        self.store.capture(123, "How does the Curio archive work?", "en", "hsr")
        self.store.capture(123, "How does the Curio archive work?", "en", "hsr")
        rows = self.store.list_pending(123)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["occurrences"], 2)
        with sqlite3.connect(self.path) as connection:
            columns = {
                row[1] for row in connection.execute("PRAGMA table_info(knowledge_gaps)")
            }
        self.assertNotIn("user_id", columns)
        self.assertNotIn("author_id", columns)
        self.assertNotIn("channel_id", columns)

    def test_pending_gaps_are_ranked_by_frequency_and_recency(self):
        self.store.enable(123)
        frequent = "How does the Curio archive work?"
        recent = "What is the Astral Geode exchange rate?"
        self.store.capture(123, frequent, "en", "hsr")
        for _ in range(4):
            self.store.capture(123, frequent, "en", "hsr")
        self.store.capture(123, recent, "en", "genshin")
        rows = self.store.list_pending(123)
        self.assertEqual(rows[0]["question"], frequent)
        self.assertIn(rows[0]["priority"], {"P1", "P2", "P3"})
        self.assertGreater(rows[0]["priority_score"], rows[1]["priority_score"])
        self.assertTrue(rows[0]["priority_reasons"])

    def test_research_recommendations_prioritize_missing_evidence(self):
        self.store.enable(123)
        self.store.capture(123, "How does the Curio archive work?", "en")
        self.store.capture(123, "What is the Astral Geode exchange rate?", "en")
        rows = self.store.list_pending(123)
        def fake_research(_guild, gap_id, _catalog):
            if gap_id == rows[0]["id"]:
                return {"sources": [], "reliability": {}}
            return {
                "sources": [{"score": 0.9}],
                "reliability": {"independent_source_count": 3, "freshness": "fresh"},
            }
        with patch.object(self.store, "research", side_effect=fake_research):
            recommendations = self.store.research_recommendations(123, (), limit=2)
        self.assertEqual(recommendations[0]["coverage"], "missing")
        self.assertIn("no matching local evidence", recommendations[0]["recommended_action"].lower())
        self.assertEqual(recommendations[1]["coverage"], "partial")

    def test_evidence_assessments_rewards_independent_fresh_sources(self):
        self.store.enable(123)
        self.store.capture(123, "How does the Curio archive work?", "en", "hsr")
        gap = self.store.list_pending(123)[0]
        entry_id = self.store.approve(123, gap["id"], "The Curio archive stores collection records.")
        now = __import__("time").time()
        with sqlite3.connect(self.path) as connection:
            for domain in ("one.example", "two.example"):
                url = f"https://{domain}/curio"
                connection.execute(
                    "INSERT INTO knowledge_external_sources(guild_id,url,domain,added_at) "
                    "VALUES(?,?,?,?)", (123, url, domain, now),
                )
                connection.execute(
                    "INSERT INTO knowledge_source_snapshots "
                    "(guild_id,url,content_hash,title,updated_at,freshness,last_checked) "
                    "VALUES(?,?,?,?,?,?,?)",
                    (123, url, "hash", "Curio", "2026-12-13", "fresh", now),
                )
                connection.execute(
                    "INSERT INTO knowledge_entry_source_links "
                    "(guild_id,entry_id,url,source_hash,linked_at,needs_review) "
                    "VALUES(?,?,?,?,?,0)",
                    (123, entry_id, url, "hash", now),
                )
            connection.commit()
        assessed = self.store.evidence_assessments(123)
        self.assertEqual(len(assessed), 1)
        self.assertEqual(assessed[0]["domain_count"], 2)
        self.assertGreaterEqual(assessed[0]["score"], 60)
        self.assertFalse(assessed[0]["needs_review"])

    def test_evidence_assessments_are_guild_scoped(self):
        self.store.enable(123)
        self.store.capture(123, "How does the Curio archive work?", "en")
        gap = self.store.list_pending(123)[0]
        self.store.approve(123, gap["id"], "The Curio archive stores collection records.")
        self.store.enable(456)
        self.store.enable(456)
        self.store.capture(456, "How does the Curio archive work?", "en")
        other = self.store.list_pending(456)[0]
        self.store.approve(456, other["id"], "The Curio archive stores collection records.")
        self.assertEqual(len(self.store.evidence_assessments(123)), 1)
        self.assertEqual(len(self.store.evidence_assessments(456)), 1)
        self.assertNotEqual(
            self.store.evidence_assessments(123)[0]["id"],
            self.store.evidence_assessments(456)[0]["id"],
        )

    def test_integrity_audit_flags_possible_conflicts_and_old_entries(self):
        self.store.enable(123)
        self.store.capture(123, "What is the Curio capacity?", "en", "hsr")
        first = self.store.list_pending(123)[0]
        first_id = self.store.approve(123, first["id"], "Curio capacity is 100 slots.")
        self.store.capture(123, "What is the Curio capacity limit?", "en", "hsr")
        second = next(row for row in self.store.list_pending(123) if row["id"] != first["id"])
        second_id = self.store.approve(123, second["id"], "Curio capacity is 120 slots.")
        report = self.store.integrity_audit(123)
        self.assertTrue(any(
            set(item["entry_ids"]) == {first_id, second_id}
            and "numeric" in item["reason"]
            for item in report["conflicts"]
        ))
        self.assertEqual(report["review"], [])

    def test_integrity_audit_is_guild_scoped_and_flags_source_review(self):
        self.store.enable(123)
        self.store.capture(123, "How does the Curio archive work?", "en")
        gap = self.store.list_pending(123)[0]
        entry_id = self.store.approve(123, gap["id"], "The Curio archive stores collection records.")
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                "INSERT INTO knowledge_entry_source_links "
                "(guild_id,entry_id,url,source_hash,linked_at,needs_review) "
                "VALUES(?,?,?,?,?,1)",
                (123, entry_id, "https://example.com/curio", "abc", __import__("time").time()),
            )
            connection.commit()
        self.store.enable(456)
        self.store.capture(456, "How does the Curio archive work?", "en")
        other = self.store.list_pending(456)[0]
        self.store.approve(456, other["id"], "The Curio archive stores collection records.")
        report = self.store.integrity_audit(123)
        self.assertEqual([row["id"] for row in report["review"]], [entry_id])
        self.assertEqual(report["entries_checked"], 1)
        self.assertEqual(self.store.integrity_audit(456)["review"], [])

    def test_topic_intelligence_clusters_related_questions_within_guild(self):
        self.store.enable(123)
        self.store.capture(123, "How does the Curio archive work?", "en", "hsr")
        self.store.capture(123, "How can Curio archive work?", "en", "hsr")
        self.store.capture(123, "What is Astral Geode exchange rate?", "en", "hsr")
        self.store.enable(456)
        self.store.capture(456, "How does the Curio archive work?", "en", "hsr")

        topics = self.store.topic_intelligence(123, limit=10)
        self.assertEqual(len(topics), 2)
        curio = next(topic for topic in topics if "Curio" in topic["topic"])
        self.assertEqual(curio["question_count"], 2)
        self.assertEqual(curio["occurrences"], 2)
        self.assertEqual(len(curio["gap_ids"]), 2)
        self.assertIn(curio["priority"], {"P1", "P2", "P3"})
        self.assertTrue(all(
            0 <= topic["priority_score"] <= 1 for topic in topics
        ))
        other_guild_topics = self.store.topic_intelligence(456, limit=10)
        self.assertEqual(sum(topic["occurrences"] for topic in other_guild_topics), 1)

    def test_topic_intelligence_keeps_language_and_game_context_separate(self):
        self.store.enable(123)
        self.store.capture(123, "How does the Curio archive work?", "en", "hsr")
        self.store.capture(123, "How does the Curio archive work?", "en", "zzz")
        self.store.capture(123, "Làm thế nào Curio archive hoạt động?", "vi", "hsr")
        topics = self.store.topic_intelligence(123, limit=10)
        self.assertEqual(len(topics), 3)
        self.assertEqual(
            {(topic["language"], topic["game"]) for topic in topics},
            {("en", "hsr"), ("en", "zzz"), ("vi", "hsr")},
        )

    def test_topic_intelligence_aggregates_answer_risk_without_exposing_answers(self):
        self.store.enable(123)
        self.store.capture(123, "How does the Curio archive work?", "en", "hsr")
        with sqlite3.connect(self.path) as connection:
            connection.execute("""
                CREATE TABLE ai_answer_quality (
                    guild_id INTEGER NOT NULL, response_id INTEGER NOT NULL,
                    question TEXT NOT NULL, answer TEXT NOT NULL,
                    vote TEXT NOT NULL, created_at REAL NOT NULL,
                    updated_at REAL NOT NULL, risk_score INTEGER NOT NULL,
                    risk_level TEXT NOT NULL, verification_status TEXT NOT NULL,
                    risk_reasons TEXT NOT NULL,
                    PRIMARY KEY(guild_id,response_id)
                )
            """)
            now = __import__("time").time()
            connection.executemany(
                "INSERT INTO ai_answer_quality VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                [
                    (123, 1, "How does the Curio archive work?", "private answer one",
                     "incorrect", now, now, 80, "high", "unsupported_claims", "[]"),
                    (123, 2, "How does the Curio archive work?", "private answer two",
                     "helpful", now, now, 10, "low", "passed", "[]"),
                    (456, 3, "How does the Curio archive work?", "other guild answer",
                     "incorrect", now, now, 95, "high", "unsupported_claims", "[]"),
                ],
            )
        topics = self.store.topic_intelligence(123)
        self.assertEqual(len(topics), 1)
        self.assertEqual(topics[0]["answers_observed"], 2)
        self.assertEqual(topics[0]["high_risk_answers"], 1)
        self.assertEqual(topics[0]["negative_feedback"], 1)
        self.assertEqual(topics[0]["low_confidence_rate"], 0.5)
        self.assertNotIn("answer", topics[0])

    def test_personal_or_credential_questions_are_not_saved(self):
        self.store.enable(123)
        self.assertFalse(self.store.capture(123, "What is my account balance?", "en"))
        self.assertFalse(self.store.capture(123, "What is my password?", "en"))
        self.assertFalse(self.store.capture(123, "Tôi nên làm gì với tài khoản của tôi?", "vi"))
        self.assertEqual(self.store.list_pending(123), [])

    def test_mentions_emails_and_long_discord_ids_are_sanitized(self):
        self.store.enable(123)
        self.assertTrue(self.store.capture(
            123,
            "How does <@123456789012345678> use this feature? contact player@example.com",
            "en",
        ))
        question = self.store.list_pending(123)[0]["question"]
        self.assertNotIn("<@", question)
        self.assertNotIn("player@example.com", question)
        self.assertNotIn("123456789012345678", question)
        self.assertIn("[email]", question)

    def test_collection_isolated_by_guild_and_off_deletes_existing_questions(self):
        self.store.enable(123)
        self.store.enable(456)
        self.store.capture(123, "How does the Curio archive work?", "en")
        self.store.capture(456, "How does the Curio archive work?", "en")
        self.assertEqual(len(self.store.list_pending(123)), 1)
        self.assertEqual(len(self.store.list_pending(456)), 1)
        self.assertTrue(self.store.disable(123))
        self.assertEqual(self.store.list_pending(123), [])
        self.assertEqual(len(self.store.list_pending(456)), 1)
        self.assertFalse(self.store.status(123)["enabled"])

    def test_manager_approval_creates_a_reusable_verified_answer(self):
        self.store.enable(123)
        self.store.capture(123, "How much does the Curio archive cost?", "en", "hsr")
        pending = self.store.list_pending(123)[0]
        entry_id = self.store.approve(
            123, pending["id"], "The Curio archive is free to browse."
        )
        self.assertGreater(entry_id, 0)
        self.assertEqual(self.store.list_pending(123), [])
        self.assertEqual(
            self.store.retrieve_approved_answer(
                123, "How much does the Curio archive cost?", "en", "hsr"
            ),
            "The Curio archive is free to browse.",
        )

    def test_approved_answers_are_isolated_by_guild_language_and_game(self):
        self.store.enable(123)
        self.store.capture(123, "How does the HSR Curio archive work?", "en", "hsr")
        pending = self.store.list_pending(123)[0]
        self.store.approve(123, pending["id"], "It stores reviewed HSR records.")
        self.assertIsNone(
            self.store.retrieve_approved_answer(
                456, "How does the HSR Curio archive work?", "en", "hsr"
            )
        )
        self.assertIsNone(
            self.store.retrieve_approved_answer(
                123, "How does the HSR Curio archive work?", "vi", "hsr"
            )
        )
        self.assertIsNone(
            self.store.retrieve_approved_answer(
                123, "How does the HSR Curio archive work?", "en", "genshin"
            )
        )

    def test_research_returns_source_labelled_evidence_without_approving(self):
        self.store.enable(123)
        self.store.capture(
            123,
            "How much does one Supply Crate pull cost in Coins?",
            "en",
            "hsr",
        )
        pending = self.store.list_pending(123)[0]
        dossier = self.store.research(123, pending["id"])
        self.assertTrue(dossier["available"])
        self.assertTrue(dossier["found"])
        self.assertTrue(dossier["human_review_required"])
        self.assertFalse(dossier["auto_approved"])
        self.assertGreaterEqual(len(dossier["sources"]), 1)
        source = dossier["sources"][0]
        self.assertTrue(source["id"])
        self.assertTrue(source["source"])
        self.assertIn("authority_score", source)
        self.assertIn("independence_group", source)
        # Research is read-only: the question remains pending until a manager
        # explicitly approves a reviewed answer.
        self.assertEqual(len(self.store.list_pending(123)), 1)
        self.assertEqual(self.store.list_entries(123), [])

    def test_research_does_not_leak_questions_between_guilds(self):
        self.store.enable(123)
        self.store.capture(123, "How does the Curio archive work?", "en")
        pending = self.store.list_pending(123)[0]
        dossier = self.store.research(456, pending["id"])
        self.assertTrue(dossier["available"])
        self.assertFalse(dossier["found"])
        self.assertEqual(dossier["sources"], [])

    def test_external_source_allowlist_isolated_and_required(self):
        with self.assertRaises(ValueError):
            self.store.add_external_source(123, "https://example.com/guide")
        self.assertTrue(self.store.allow_source_domain(123, "example.com"))
        self.assertEqual(self.store.list_source_domains(123), ["example.com"])
        clean = self.store.add_external_source(123, "https://example.com/guide")
        self.assertEqual(clean, "https://example.com/guide")
        self.assertEqual(len(self.store.list_external_sources(123)), 1)
        self.assertEqual(self.store.list_external_sources(456), [])
        self.assertTrue(self.store.disallow_source_domain(123, "example.com"))
        self.assertEqual(self.store.list_source_domains(123), [])
        self.assertEqual(self.store.list_external_sources(123), [])

    def test_research_proposals_are_persisted_per_guild_without_approval(self):
        self.store.enable(123)
        self.store.capture(123, "How does the Curio archive work?", "en")
        gap = self.store.list_pending(123)[0]
        proposal_id = self.store.save_research_proposal(
            123, gap["id"], gap["question"],
            {"comparison": {"independent_domain_count": 2}, "auto_approved": False},
        )
        proposals = self.store.list_research_proposals(123)
        self.assertEqual(proposals[0]["id"], proposal_id)
        self.assertFalse(proposals[0]["dossier"]["auto_approved"])
        self.assertEqual(self.store.list_research_proposals(456), [])
        self.assertEqual(len(self.store.list_pending(123)), 1)
        self.assertEqual(self.store.list_entries(123), [])

    def test_disabling_collection_erases_derived_research_proposals(self):
        self.store.enable(123)
        self.store.capture(123, "How does the Curio archive work?", "en")
        gap = self.store.list_pending(123)[0]
        self.store.save_research_proposal(
            123, gap["id"], gap["question"], {"external_pages": []}
        )
        self.assertEqual(len(self.store.list_research_proposals(123)), 1)
        self.assertTrue(self.store.disable(123))
        self.assertEqual(self.store.list_pending(123), [])
        self.assertEqual(self.store.list_research_proposals(123), [])

    def test_external_source_snapshots_detect_changes_without_auto_approval(self):
        self.store.allow_source_domain(123, "example.com")
        self.store.add_external_source(123, "https://example.com/guide")
        page = {
            "url": "https://example.com/guide",
            "title": "Official Guide",
            "text": "The Mythic pity limit is 100 pulls.",
            "updated_at": "2026-12-10",
        }
        first = self.store.record_external_source_check(123, page)
        self.assertTrue(first["first_seen"])
        self.assertFalse(first["changed"])
        same = self.store.record_external_source_check(123, dict(page))
        self.assertFalse(same["first_seen"])
        self.assertFalse(same["changed"])
        revised = dict(page, text="The Mythic pity limit is 120 pulls.")
        changed = self.store.record_external_source_check(123, revised)
        self.assertTrue(changed["changed"])
        self.assertEqual(self.store.list_source_snapshots(123)[0]["last_status"], "ok")
        self.assertEqual(self.store.list_source_snapshots(456), [])

    def test_removing_external_source_also_removes_its_snapshot(self):
        self.store.allow_source_domain(123, "example.com")
        url = self.store.add_external_source(123, "https://example.com/guide")
        self.store.record_external_source_check(123, {
            "url": url, "title": "Guide", "text": "Stable source content.", "updated_at": "2026-12-10"
        })
        self.assertEqual(len(self.store.list_source_snapshots(123)), 1)
        self.assertTrue(self.store.remove_external_source(123, url))
        self.assertEqual(self.store.list_source_snapshots(123), [])

    def test_external_source_failure_alert_is_only_first_in_a_streak(self):
        url = "https://example.com/guide"
        self.assertTrue(self.store.record_external_source_failure(123, url, "Timeout"))
        self.assertFalse(self.store.record_external_source_failure(123, url, "Timeout again"))
        row = self.store.list_source_snapshots(123)[0]
        self.assertEqual(row["last_status"], "error")
        self.assertIn("Timeout", row["last_error"])

    def test_external_source_freshness_transition_is_reported(self):
        page = {
            "url": "https://example.com/guide",
            "title": "Old Guide",
            "text": "A stable knowledge page with enough readable content.",
            "updated_at": "2026-12-10",
        }
        self.store.record_external_source_check(123, page)
        stale = self.store.record_external_source_check(
            123, dict(page, updated_at="2020-01-01")
        )
        self.assertTrue(stale["became_stale"])
        self.assertEqual(stale["freshness"], "stale")

    def test_approval_links_research_sources_and_change_flags_entry_for_review(self):
        self.store.enable(123)
        self.store.capture(123, "What is the Mythic pity limit?", "en", "hsr")
        gap = self.store.list_pending(123)[0]
        url = "https://example.com/guide"
        page = {
            "url": url, "host": "example.com", "title": "Official Guide",
            "text": "The Mythic pity limit is 100 pulls.", "updated_at": "2026-12-10",
        }
        self.store.record_external_source_check(123, page)
        self.store.save_research_proposal(
            123, gap["id"], gap["question"], {"external_pages": [page]}
        )
        entry_id = self.store.approve(123, gap["id"], "The Mythic pity limit is 100 pulls.")
        linked = self.store.list_entry_sources(123, entry_id)
        self.assertEqual(len(linked), 1)
        self.assertEqual(linked[0]["url"], url)
        self.assertFalse(linked[0]["needs_review"])

        changed = self.store.record_external_source_check(
            123, dict(page, text="The Mythic pity limit is 120 pulls.")
        )
        self.assertTrue(changed["changed"])
        self.assertEqual(changed["affected_entry_ids"], [entry_id])
        review = self.store.list_entries_needing_source_review(123)
        self.assertEqual([row["id"] for row in review], [entry_id])
        self.assertTrue(review[0]["sources"][0]["needs_review"])

        self.assertTrue(self.store.reapprove_entry(
            123, entry_id, "The updated Mythic pity limit is 120 pulls."
        ))
        self.assertEqual(self.store.list_entries_needing_source_review(123), [])
        self.assertFalse(self.store.list_entry_sources(123, entry_id)[0]["needs_review"])

    def test_first_monitoring_baseline_detects_drift_since_approval(self):
        self.store.enable(123)
        question = "What is the official pity limit?"
        self.store.capture(123, question, "en")
        gap = self.store.list_pending(123)[0]
        approved_page = {
            "url": "https://example.com/pity", "host": "example.com",
            "title": "Pity Guide", "text": "The official pity limit is 100.",
            "updated_at": "2026-12-10",
        }
        self.store.save_research_proposal(
            123, gap["id"], question, {"external_pages": [approved_page]}
        )
        entry_id = self.store.approve(123, gap["id"], "The official pity limit is 100.")
        # No prior scheduled snapshot exists; first monitoring pass must still compare
        # against the exact source text attached to the approved knowledge.
        first_check = self.store.record_external_source_check(
            123, dict(approved_page, text="The official pity limit is 120.")
        )
        self.assertTrue(first_check["first_seen"])
        self.assertFalse(first_check["changed"])
        self.assertEqual(first_check["affected_entry_ids"], [entry_id])
        self.assertEqual(
            [row["id"] for row in self.store.list_entries_needing_source_review(123)],
            [entry_id],
        )

    def test_removing_source_keeps_provenance_but_requires_manual_review(self):
        self.store.enable(123)
        self.store.allow_source_domain(123, "example.com")
        gap_question = "What is the official event duration?"
        self.store.capture(123, gap_question, "en")
        gap = self.store.list_pending(123)[0]
        url = self.store.add_external_source(123, "https://example.com/event")
        page = {
            "url": url, "host": "example.com", "title": "Event",
            "text": "The event duration is fourteen days.", "updated_at": "2026-12-10",
        }
        self.store.save_research_proposal(
            123, gap["id"], gap_question, {"external_pages": [page]}
        )
        entry_id = self.store.approve(123, gap["id"], "The event lasts fourteen days.")
        self.store.record_external_source_check(123, page)
        self.assertTrue(self.store.remove_external_source(123, url))
        links = self.store.list_entry_sources(123, entry_id)
        self.assertEqual(len(links), 1)
        self.assertFalse(links[0]["monitored"])
        self.assertTrue(links[0]["needs_review"])
        self.assertEqual(
            [row["id"] for row in self.store.list_entries_needing_source_review(123)],
            [entry_id],
        )

    def test_stale_source_marks_linked_knowledge_for_review(self):
        self.store.enable(123)
        self.store.capture(123, "What is the current event duration?", "en")
        gap = self.store.list_pending(123)[0]
        page = {
            "url": "https://example.com/event", "host": "example.com",
            "title": "Event", "text": "The event duration is fourteen days.",
            "updated_at": "2026-12-10",
        }
        self.store.save_research_proposal(
            123, gap["id"], gap["question"], {"external_pages": [page]}
        )
        entry_id = self.store.approve(123, gap["id"], "The event duration is fourteen days.")
        self.store.record_external_source_check(123, page)
        stale = self.store.record_external_source_check(
            123, dict(page, updated_at="2020-01-01")
        )
        self.assertTrue(stale["became_stale"])
        self.assertEqual([row["id"] for row in self.store.list_entries_needing_source_review(123)], [entry_id])

    def test_approved_entries_can_be_listed_and_removed(self):
        self.store.enable(123)
        self.store.capture(123, "How does the Curio archive work?", "en")
        pending = self.store.list_pending(123)[0]
        entry_id = self.store.approve(123, pending["id"], "It is a searchable catalogue.")
        self.assertEqual(self.store.list_entries(123)[0]["id"], entry_id)
        self.assertTrue(self.store.remove_entry(123, entry_id))
        self.assertEqual(self.store.list_entries(123), [])
        self.assertFalse(self.store.remove_entry(123, entry_id))

    def test_approved_answers_reject_credentials(self):
        self.store.enable(123)
        self.store.capture(123, "How does the Curio archive work?", "en")
        pending = self.store.list_pending(123)[0]
        with self.assertRaises(ValueError):
            self.store.approve(123, pending["id"], "The API key is abc123")
        self.assertEqual(len(self.store.list_pending(123)), 1)

    def test_clear_removes_only_pending_questions(self):
        self.store.enable(123)
        self.store.capture(123, "How does the Curio archive work?", "en")
        self.store.capture(123, "Why is the Geode price different?", "en")
        self.assertEqual(self.store.clear(123), 2)
        self.assertEqual(self.store.list_pending(123), [])


if __name__ == "__main__":
    unittest.main()
