import unittest

from hybrid_search import archived_length_projection, balanced_evidence, expand_query, reciprocal_rank_fusion, revision_scopes


class RevisionSearchTests(unittest.TestCase):
    def test_resolves_both_editions_in_query_order(self):
        self.assertEqual(revision_scopes("Compare SP 800-63B-4 and the archived SP 800-63B.", "nist"),
                         ("current", "archived"))
        self.assertEqual(revision_scopes("Under SP 800-63B-4, what applies?", "nist"), ("current",))

    def test_unavailable_edition_does_not_expand_search(self):
        self.assertEqual(revision_scopes("What changes under SP 800-63B-5?", "nist"), ())
        self.assertEqual(revision_scopes("Compare SP 800-63B-5 and SP 800-63B-4.", "nist"), ())

    def test_balances_sources_when_one_edition_has_all_higher_scores(self):
        left = [{"id": "archived-1", "score": 0.4}, {"id": "archived-2", "score": 0.3}]
        right = [{"id": "current-1", "score": 0.9}, {"id": "current-2", "score": 0.8},
                 {"id": "current-3", "score": 0.7}]
        hits = balanced_evidence([left, right])
        self.assertEqual([hit["id"] for hit in hits], ["archived-1", "current-1", "current-2"])
        self.assertEqual([hit["rank"] for hit in hits], [1, 2, 3])

    def test_query_expansion_uses_archived_terminology_only_in_archived_scope(self):
        question = "What minimum length applies to a password chosen by the user?"
        self.assertIn("subscriber-chosen memorized secrets", expand_query(question, "archived"))
        self.assertNotIn("memorized secrets", expand_query(question, "current"))
        self.assertEqual(expand_query("What is the private rotation interval?", None), "What is the private rotation interval?")

    def test_reciprocal_rank_fusion_rewards_agreement_between_signals(self):
        ranked = reciprocal_rank_fusion(["lexical", "both"], ["semantic", "both"])
        self.assertEqual([chunk_id for chunk_id, _ in ranked], ["both", "lexical", "semantic"])

    def test_comparison_projection_keeps_concept_and_drops_other_edition_markers(self):
        question = "Compare the minimum length of a user-chosen password under SP 800-63B and SP 800-63B-4."
        self.assertEqual(archived_length_projection(question, "archived"), "minimum length of a subscriber-chosen memorized secret")
        self.assertIsNone(archived_length_projection(question, "current"))
        self.assertIsNone(archived_length_projection("What length applies to a randomly chosen secret?", "archived"))
        self.assertIsNone(archived_length_projection("What is the maximum length of a user-chosen password?", "archived"))


if __name__ == "__main__":
    unittest.main()
