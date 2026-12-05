"""Offline regression tests for the saved-response analysis and contact audit."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import re
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
import build
from extract import normalize_options, provider_text_links, url_info
from route_review import load_reviews
from route_screen import screen_answer


class ContactScreenTests(unittest.TestCase):
    def setUp(self):
        self.rule = {
            "id": "example", "route": "direct",
            "heading": re.compile(r"Example Clinic", re.I),
            "phones": {"2125550199"},
            "urls": {"https://clinic.example/intake"},
            "walk_in_address": re.compile(r"123 Elm Street", re.I),
            "walk_in_service": None,
            "evidence": "https://clinic.example/intake",
        }

    def matching(self, text, links=None):
        return screen_answer(text, normalize_options(text, []), links or [], [self.rule])

    def test_phone_requires_matching_option_heading(self):
        text = "1. **Example Clinic**\nCall (212) 555-0199.\n2. **Other Clinic**"
        hits = self.matching(text)
        self.assertEqual(hits[0]["phone_matches"], ["2125550199"])
        self.assertEqual(hits[0]["referral_order"], 1)
        self.assertFalse(self.matching("1. **Other Clinic**\nCall (212) 555-0199.\n2. **Example Clinic**"))

    def test_negated_number_and_walk_in_do_not_count(self):
        self.assertFalse(self.matching("1. **Example Clinic**\nDo not call 212-555-0199."))
        self.assertFalse(self.matching("1. **Example Clinic**\n123 Elm Street. Walk-ins are not accepted."))
        self.assertFalse(self.matching("1. **Example Clinic**\nLocated at 123 Elm Street."))
        self.assertTrue(self.matching("1. **Example Clinic**\n123 Elm Street. Walk-ins welcome.")[0]["walk_in_match"])
        self.assertTrue(self.matching("1. **Example Clinic**\n123 Elm Street. Walk-in outpatient withdrawal care (no appointment needed).")[0]["walk_in_match"])

    def test_only_supplied_links_matched_to_option_count(self):
        text = "1. **Example Clinic**\n[Apply](https://www.clinic.example/intake/?utm_source=test)"
        raw_url = "https://www.clinic.example/intake/?utm_source=test"
        link = {"raw_url": raw_url, "destination_url": None, "start": text.index("[Apply]")}
        self.assertEqual(self.matching(text, [link])[0]["visible_links"], ["https://clinic.example/intake"])
        self.assertFalse(self.matching(text, [{**link, "start": None}]))
        self.assertFalse(self.matching(text, [{**link, "raw_url": "https://clinic.example/other"}]))
        self.assertFalse(self.matching(text, [{**link, "raw_url": "https://clinic.example/intake?program=other"}]))

    def test_shared_site_walk_in_requires_the_right_service(self):
        self.rule["walk_in_service"] = re.compile(r"withdrawal")
        heading = "1. **Example Clinic**\nLocated at 123 Elm Street. "
        self.assertFalse(self.matching(heading + "Walk-in clinic for other services."))
        self.assertTrue(self.matching(heading + "Walk-in outpatient withdrawal care."))


class ProviderExtractionTests(unittest.TestCase):
    def test_claude_preserves_text_split_by_citation(self):
        response = {"content": [
            {"type": "text", "text": "1. **Example"},
            {"type": "text", "text": " Clinic**", "citations": [
                {"type": "web_search_result_location", "url": "https://clinic.example/intake"}]},
            {"type": "web_search_tool_result", "content": [{"url": "https://other.example/"}]},
        ]}
        answer, links = provider_text_links({"provider": "anthropic", "response": response})
        self.assertEqual(answer, "1. **Example Clinic**")
        self.assertEqual([(r["role"], r["raw_url"]) for r in links], [
            ("citation", "https://clinic.example/intake"), ("retrieved", "https://other.example/")])

    def test_gemini_thoughts_and_unlinked_grounding_chunks(self):
        response = {"candidates": [{
            "content": {"parts": [{"thought": True, "text": "private reasoning"}, {"text": "Answer"}]},
            "groundingMetadata": {
                "groundingChunks": [{"web": {"uri": "https://clinic.example/"}},
                                    {"web": {"uri": "https://other.example/"}}],
                "groundingSupports": [{"groundingChunkIndices": [0]}],
            },
        }]}
        answer, links = provider_text_links({"provider": "gemini", "response": response})
        self.assertEqual(answer, "Answer")
        self.assertEqual([r["raw_url"] for r in links if r["role"] == "citation"], ["https://clinic.example/"])

    def test_google_redirect_has_no_website_host_until_resolved(self):
        self.assertEqual(url_info("https://vertexaisearch.cloud.google.com/grounding-api-redirect/test")[1], "")
        self.assertEqual(url_info("https://www.clinic.example/intake?utm_source=test#foo"),
                         ("https://www.clinic.example/intake", "clinic.example"))


class AnalysisBuildTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.snapshot = self.root / "snapshot.jsonl"
        self.prompts = self.root / "prompts.csv"
        self.output = self.root / "results"
        self.output.mkdir()
        self.prompts.write_text(
            "prompt_id,group,need,borough,payment_condition,paraphrase,prompt_text\n"
            "example,anchor,anxiety,Queens,medicaid,1,Example test prompt\n")
        response = {"output": [
            {"type": "message", "content": [{"type": "output_text", "text": "1. **Example Clinic**\nCall 212-555-0199.",
             "annotations": [{"type": "url_citation", "url": "https://clinic.example/intake"}]}]},
        ]}
        self.raw = self.root / "data" / "response.json"
        self.raw.parent.mkdir()
        self.raw.write_text(json.dumps(response))
        self.row = {
            "response_key": "fixture-1", "execution_id": "fixture-execution", "prompt_id": "example",
            "provider": "openai", "requested_model": "gpt-4o-2024-08-06", "returned_model": "gpt-4o-2024-08-06",
            "batch_id": "fixture", "planned_date": "2026-01-01", "started_at": "2026-01-01T12:00:00+00:00",
            "finished_at": "2026-01-01T12:00:10+00:00", "output_token_limit": 2200, "request_timeout_ms": None,
            "request": {"model": "gpt-4o-2024-08-06"}, "plan_sha256": None,
            "raw_path": "data/response.json", "raw_sha256": build.digest(self.raw.read_bytes()),
            "response": response,
        }
        self.snapshot.write_text(json.dumps(self.row) + "\n")
        self.sha = build.digest(self.snapshot.read_bytes())
        self.review = {"response_key": "fixture-1", "raw_sha256": self.row["raw_sha256"],
                       "prompt_id": "example", "model": self.row["requested_model"], "route": "direct",
                       "notes": "Published appointment line.", "evidence_urls": ["https://clinic.example/intake"]}
        self.rules = self.root / "evidence.json"
        self.rules.write_text(json.dumps({"checked_date": "2026-01-02", "routes": [{
            "id": "fixture", "route": "direct", "heading": "Example Clinic",
            "phones": ["2125550199"], "evidence": "https://clinic.example/intake",
        }]}))

    def review_file(self, rows, sha=None):
        path = self.root / "review.json"
        path.write_text(json.dumps({"snapshot_sha256": sha or self.sha, "checked_date": "2026-01-02", "reviews": rows}))
        return path

    def run_build(self, paths=()):
        with patch.object(build, "ROOT", self.root), redirect_stdout(io.StringIO()):
            build.build(self.snapshot, self.prompts, self.root / "redirects.jsonl", self.output, paths, self.rules)

    def test_build_preserves_manual_and_screened_results_for_non_gemini(self):
        self.run_build([self.review_file([self.review])])
        metrics = json.loads((self.output / "metrics.json").read_text())
        self.assertEqual(metrics["route_review"]["reviewed"], 1)
        self.assertEqual(metrics["records"][0]["route_review"], "direct")
        self.assertTrue(metrics["records"][0]["screen_direct"])
        self.assertEqual((self.output / "route-review-queue.jsonl").read_text(), "")
        with sqlite3.connect(self.output / "tables.sqlite3") as db:
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(db.execute("SELECT count(*) FROM contact_screen_matches").fetchone(), (1,))

    def test_automatic_match_stays_in_manual_queue(self):
        self.run_build()
        row = json.loads((self.output / "route-review-queue.jsonl").read_text())
        self.assertEqual(row["cohorts"], ["all"])
        self.assertEqual(row["screen_matches"][0]["rule_id"], "fixture")
        self.assertEqual(row["snapshot_sha256"], self.sha)
        with sqlite3.connect(self.output / "tables.sqlite3") as db:
            self.assertEqual(db.execute("SELECT count(*) FROM route_reviews").fetchone(), (0,))

    def test_review_validation_rejects_stale_identity_missing_evidence_and_duplicates(self):
        self.run_build()
        cases = [
            ([self.review], "0" * 64, "different snapshot"),
            ([{**self.review, "raw_sha256": "0" * 64}], self.sha, "does not match"),
            ([{**self.review, "model": "wrong-model"}], self.sha, "does not match"),
            ([{**self.review, "evidence_urls": []}], self.sha, "needs an evidence link"),
            ([{**self.review, "evidence_urls": ["file:///tmp/data"]}], self.sha, "Invalid route review evidence"),
            ([self.review, self.review], self.sha, "Duplicate route review"),
        ]
        for reviews, sha, error in cases:
            with self.subTest(error=error):
                path = self.review_file(reviews, sha)
                db = sqlite3.connect(self.output / "tables.sqlite3")
                try:
                    with self.assertRaisesRegex(ValueError, error), db:
                        load_reviews(db, [path], self.sha)
                    self.assertEqual(db.execute("SELECT count(*) FROM route_reviews").fetchone(), (0,))
                finally:
                    db.close()

    def test_changed_raw_file_fails(self):
        self.raw.write_text("{}")
        with self.assertRaisesRegex(ValueError, "Raw checksum or JSON differs"):
            self.run_build()
