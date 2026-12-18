import unittest

from eval_suite import DGCA, applicability_answer
from experiment import ROOT, load_corpus


FALLBACK = {"status": "insufficient_evidence", "answer": "No verified answer.", "citations": [], "errors": []}


class PasswordApplicabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        chunks, _, _ = load_corpus()
        cls.evidence = [chunk.record() for chunk in chunks if chunk.id == "current-p025-w106"]

    def answer(self, question, evidence=None):
        return applicability_answer(question, "nist", self.evidence if evidence is None else evidence, FALLBACK)

    def test_when_password_only_is_possible_eight_is_rejected_and_fifteen_is_cited(self):
        result = self.answer("Can we set an 8-character password minimum under SP 800-63B-4 if users can log in with the password alone?")
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["facts"], {"password_path": "password_only_possible"})
        self.assertTrue(result["answer"].startswith("No."))
        self.assertIn("15 characters", result["answer"])
        self.assertIn("single-factor authentication", result["citations"][0]["quote"])

    def test_password_only_paraphrase_rejects_twelve_directly(self):
        result = self.answer("Using SP 800-63B-4, is a 12-character passphrase long enough when it is the only thing the user supplies to prove their identity?")
        self.assertEqual(result["status"], "answered")
        self.assertTrue(result["answer"].startswith("No."))
        self.assertIn("at least 15 characters", result["answer"])
        self.assertIn("single-factor authentication", result["citations"][0]["quote"])

    def test_an_input_field_alone_does_not_establish_password_only_sign_in(self):
        result = self.answer("Under SP 800-63B-4, is a 12-character passphrase long enough when it is the only thing the user supplies on the first screen?")
        self.assertEqual(result["status"], "needs_clarification")

    def test_supported_maximum_cites_the_capacity_recommendation(self):
        result = self.answer("Under SP 800-63B-4, is 64 characters the minimum length of a password, or is it the recommended minimum supported maximum length?")
        self.assertEqual(result["status"], "answered")
        self.assertIn("at least 64 characters", result["answer"])
        self.assertIn("lower bound", result["answer"])
        self.assertIn("SHOULD permit a maximum password length", result["citations"][0]["quote"])
        self.assertEqual(result["citations"][0]["pdf_page"], 25)

    def test_supported_maximum_requires_its_own_clause(self):
        evidence = [{**self.evidence[0], "text": self.evidence[0]["text"].split("2. Verifiers and CSPs SHOULD permit")[0]}]
        result = self.answer("Under SP 800-63B-4, what maximum password length should be supported?", evidence)
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertEqual(result["citations"], [])

    def test_non_password_maximum_uses_the_regular_path(self):
        result = self.answer("Under SP 800-63B-4, what is the maximum length of a web session after password sign-in?")
        self.assertEqual(result["origin"], "citation_checked")

    def test_private_policy_question_requests_the_missing_source_without_a_citation(self):
        result = self.answer("What is the password-rotation interval in our internal access policy?")
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertIn("share the relevant excerpt of the private policy", result["answer"])
        self.assertEqual(result["citations"], [])

    def test_private_policy_draft_and_actual_policy_evidence_use_the_regular_path(self):
        draft = self.answer("Can you draft an internal password policy?")
        available = self.answer("What interval is specified in our internal access policy?",
                                [{**self.evidence[0], "revision": "private-policy"}])
        self.assertEqual(draft["origin"], "citation_checked")
        self.assertEqual(available["origin"], "citation_checked")

    def test_when_mfa_is_universal_eight_is_permitted_and_the_condition_is_cited(self):
        result = self.answer("Under SP 800-63B-4, MFA is mandatory for every password login. Is an eight-character minimum sufficient?")
        self.assertEqual(result["facts"], {"password_path": "mfa_only"})
        self.assertTrue(result["answer"].startswith("Yes."))
        self.assertIn("minimum of 8 characters", result["answer"])
        self.assertIn("only used as part", result["citations"][0]["quote"])

    def test_unknown_login_path_with_both_clauses_asks_and_gives_both_branches(self):
        result = self.answer("What minimum applies under SP 800-63B-4? It is unknown whether the password can be used alone.")
        self.assertEqual(result["status"], "needs_clarification")
        self.assertEqual(result["facts"], {"password_path": "unknown"})
        self.assertIn("without a second factor?", result["answer"])
        self.assertEqual(len(result["citations"]), 2)

    def test_conflicting_path_claims_are_not_resolved_by_guessing(self):
        result = self.answer("What minimum applies under SP 800-63B-4 if MFA is mandatory for every password login but users can log in with the password alone?")
        self.assertEqual(result["status"], "needs_clarification")

    def test_negatively_worded_question_still_states_the_rule(self):
        result = self.answer("Under SP 800-63B-4, is a 16-character minimum prohibited when a password is used alone?")
        self.assertTrue(result["answer"].startswith("The password-only"))
        self.assertIn("15 characters", result["answer"])

    def test_missing_clause_and_different_edition_fall_back(self):
        question = "Under SP 800-63B-4, what minimum applies when a password is used alone?"
        self.assertEqual(self.answer(question, evidence=[])["origin"], "citation_checked")
        self.assertEqual(self.answer(question.replace("63B-4", "63B"))["origin"], "citation_checked")


class EditionCitationTests(unittest.TestCase):
    comparison = "How does the minimum for a user-chosen password used alone compare under SP 800-63B and SP 800-63B-4?"

    @classmethod
    def setUpClass(cls):
        chunks, _, _ = load_corpus()
        records = {chunk.id: chunk.record() for chunk in chunks}
        cls.verifier = records["archived-p024-w212"]
        cls.authenticator = records["archived-p024-w106"]
        cls.final = records["current-p025-w106"]

    def answer(self, question, evidence):
        return applicability_answer(question, "nist", evidence, FALLBACK)

    def test_archived_subscriber_claim_has_a_source_even_if_the_model_omitted_it(self):
        result = self.answer("What minimum applies to a subscriber-chosen memorized secret under SP 800-63B?",
                             [self.authenticator, self.verifier])
        self.assertEqual(result["status"], "answered")
        self.assertIn("8 characters", result["answer"])
        self.assertEqual(result["citations"][0]["id"], self.verifier["id"])
        self.assertIn("subscriber-chosen memorized secrets", result["citations"][0]["quote"])

    def test_archived_authenticator_clause_also_supports_the_subscriber_claim(self):
        result = self.answer("What minimum applies under SP 800-63B to a password chosen by the user?",
                             [self.authenticator])
        self.assertEqual(result["status"], "answered")
        self.assertIn("if chosen by the subscriber", result["citations"][0]["quote"])

    def test_comparison_uses_the_minimum_clause_from_each_edition(self):
        result = self.answer(self.comparison, [self.verifier, self.final])
        self.assertEqual(result["status"], "answered")
        self.assertEqual([citation["revision"] for citation in result["citations"]], ["archived", "current"])
        self.assertIn("8 characters", result["citations"][0]["quote"])
        self.assertIn("single-factor authentication", result["citations"][1]["quote"])
        self.assertIn("minimum of 15 characters", result["citations"][1]["quote"])
        self.assertNotIn("64 characters", result["citations"][1]["quote"])

    def test_comparison_abstains_when_only_the_final_maximum_is_available(self):
        maximum = "Verifiers and CSPs SHOULD permit a maximum password length of at least 64 characters."
        self.assertIn(maximum, self.final["text"])
        result = self.answer(self.comparison, [self.verifier, {**self.final, "text": maximum}])
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertEqual(result["citations"], [])

    def test_comparison_abstains_when_archived_subscriber_clause_is_unavailable(self):
        self.assertEqual(self.answer(self.comparison, [self.final])["status"], "insufficient_evidence")

    def test_other_password_origins_fall_back(self):
        result = self.answer("Compare the minimum for a user-chosen password and one chosen randomly under SP 800-63B.",
                             [self.authenticator])
        self.assertEqual(result["origin"], "citation_checked")


@unittest.skipUnless((ROOT / "data" / DGCA.filename).is_file(), "fetch the pinned DGCA PDF for the aviation cases")
class DgcaApplicabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        chunks, _, _ = load_corpus((DGCA,))
        cls.evidence = [chunk.record() for chunk in chunks if chunk.id == "dgca-rev2-p002-w000"]

    def answer(self, fact, evidence=None):
        question = f"For historical DGCA CAR Rev. 2, what does the scheme transition in §2.2 say? {fact}"
        return applicability_answer(question, "dgca", self.evidence if evidence is None else evidence, FALLBACK)

    def test_requests_approval_record_when_the_fact_is_missing(self):
        result = self.answer("The operator's training approval was granted.")
        self.assertEqual(result["status"], "needs_clarification")
        self.assertEqual(result["facts"], {"scheme_approval": "unknown"})
        self.assertIn("DGCA scheme approval record", result["answer"])
        self.assertEqual(result["citations"][0]["pdf_page"], 2)

    def test_pending_and_approved_change_the_historical_decision(self):
        pending = self.answer("Its scheme has not yet been approved.")
        approved = self.answer("Its scheme has already been approved.")
        self.assertEqual(pending["facts"], {"scheme_approval": "pending"})
        self.assertEqual(approved["facts"], {"scheme_approval": "approved"})
        self.assertIn("until its scheme is approved", pending["answer"])
        self.assertIn("allowance ends", approved["answer"])

    def test_conflicting_approvals_require_clarification(self):
        result = self.answer("One message says the scheme has already been approved. Another says the scheme is still awaiting approval.")
        self.assertEqual(result["status"], "needs_clarification")

    def test_missing_transition_text_falls_back(self):
        self.assertEqual(self.answer("Its scheme approval is pending.", evidence=[])["origin"], "citation_checked")

    def test_revision_comparison_is_outside_the_single_transition_rule(self):
        self.assertEqual(self.answer("Compare Revision 3. Its scheme approval is pending.")["origin"], "citation_checked")


if __name__ == "__main__":
    unittest.main()
