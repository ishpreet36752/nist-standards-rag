import json
import unittest

from eval_suite import baseline_citations, read_fixture, requested_nist_editions, verify_answer


EVIDENCE = [
    {"id": "current-p025-w106", "revision": "current", "pdf_page": 25,
     "publication": "NIST SP 800-63B-4", "source": "https://example.test/current.pdf#page=25",
     "text": "A password used alone requires at least 15 characters."},
    {"id": "archived-p024-w106", "revision": "archived", "pdf_page": 24,
     "publication": "NIST SP 800-63B", "source": "https://example.test/archived.pdf#page=24",
     "text": "A subscriber-chosen secret requires at least 8 characters."},
]
QUESTION = "What minimum applies under SP 800-63B-4?"


def verify(citations, status="answered", finish="stop", answer="Example answer"):
    raw = json.dumps({"status": status, "answer": answer, "citations": citations})
    return verify_answer(raw, finish, EVIDENCE, QUESTION)


class CitationTests(unittest.TestCase):
    def test_accepts_exact_quote_and_resolves_link_from_retrieval(self):
        result = verify([{"chunk_id": "current-p025-w106", "quote": "at least\n15 characters"}])
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["citations"][0]["source"], EVIDENCE[0]["source"])

    def test_rejects_quote_from_id_absent_from_prompt(self):
        result = verify([{"chunk_id": "current-p030-w000", "quote": "at least 15 characters"}])
        self.assertEqual(result["status"], "verification_failed")
        self.assertEqual(result["errors"], ["chunk_not_in_context:current-p030-w000"])
        self.assertEqual(result["citations"], [])

    def test_rejects_verbatim_quote_from_wrong_named_edition(self):
        result = verify([{"chunk_id": "archived-p024-w106", "quote": "at least 8 characters"}])
        self.assertEqual(result["errors"], ["edition_out_of_scope:archived-p024-w106"])

    def test_rejects_modified_number_in_quote(self):
        result = verify([{"chunk_id": "current-p025-w106", "quote": "at least 8 characters"}])
        self.assertEqual(result["errors"], ["quote_mismatch:current-p025-w106"])

    def test_exact_citation_can_still_accompany_a_wrong_answer(self):
        result = verify([{"chunk_id": "current-p025-w106", "quote": "at least 15 characters"}],
                        answer="A password used alone can be eight characters.")
        self.assertEqual(result["errors"], [])
        self.assertIn("eight characters", result["answer"])

    def test_requires_a_source_for_answer_and_clarification(self):
        for status in ("answered", "needs_clarification"):
            with self.subTest(status=status):
                self.assertEqual(verify([], status=status)["errors"], ["missing_citation"])

    def test_keeps_abstention_without_unverified_model_claims(self):
        result = verify([], status="insufficient_evidence", answer="Example unsupported claim about a private company.")
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertNotIn("private company", result["answer"])
        self.assertIn("private company", result["candidate"]["answer"])

    def test_rejects_truncation_even_if_json_looks_complete(self):
        result = verify([{"chunk_id": "current-p025-w106", "quote": "at least 15 characters"}], finish="length")
        self.assertEqual(result["errors"], ["incomplete_generation:length"])

    def test_rejects_malformed_status_without_crashing(self):
        result = verify([], status={"unexpected": True})
        self.assertEqual(result["errors"], ["invalid_status_or_answer"])

    def test_does_not_treat_current_edition_as_two_matches(self):
        self.assertEqual(requested_nist_editions(QUESTION), {"current"})
        self.assertEqual(requested_nist_editions("Compare SP 800-63B and SP 800-63B-4."), {"archived", "current"})

    def test_baseline_counts_only_supplied_ids_in_requested_edition(self):
        answer = "[current-p025-w106] [archived-p024-w106] [current-p030-w000]"
        self.assertEqual([citation["id"] for citation in baseline_citations(answer, EVIDENCE, QUESTION)],
                         ["current-p025-w106"])

    def test_suite_contains_twelve_unique_cases_and_matched_dgca_scenarios(self):
        cases = read_fixture()["cases"]
        self.assertEqual(len(cases), 12)
        self.assertEqual(len({case["id"] for case in cases}), 12)
        dgca = [case for case in cases if case["library"] == "dgca"]
        self.assertEqual([case["expected_status"] for case in dgca], ["needs_clarification", "answered"])
        self.assertTrue(all(case["spans"] == ["dgca_transition"] for case in dgca))


if __name__ == "__main__":
    unittest.main()
