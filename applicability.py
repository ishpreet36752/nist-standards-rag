"""Apply audited clauses when their authoritative text is in the retrieved context."""

from dataclasses import dataclass
import re


SINGLE_RULE = re.compile(
    r"Verifiers and CSPs SHALL require passwords that are used as a single-factor authentication "
    r"mechanism to be a minimum of (?P<minimum>\d+) characters in length\."
)
MFA_RULE = re.compile(
    r"Verifiers and CSPs MAY allow passwords that are only used as part of multi-factor "
    r"authentication processes to be shorter but SHALL require them to be a minimum of "
    r"(?P<minimum>eight|\d+) characters in length\."
)
SUPPORTED_MAXIMUM_RULE = re.compile(
    r"Verifiers and CSPs SHOULD permit a maximum password length of at least (?P<minimum>\d+) characters\."
)
SUPPORTED_MAXIMUM_QUESTION = re.compile(
    r"\bmaximum (?:supported )?(?:password|passphrase) length\b|"
    r"\bmaximum (?:supported )?length (?:should be supported )?(?:of|for) (?:a |the )?(?:password|passphrase)\b|"
    r"\bminimum length (?:of|for) (?:a |the )?(?:password|passphrase)\b[^?.!]{0,80}\bmaximum length\b"
)
PRIVATE_POLICY_REFERENCE = re.compile(
    r"\b(?:in|from|under|according to)\s+(?:[\w'-]+\s+){0,5}(?:private|internal)\s+"
    r"(?:[\w'-]+\s+){0,5}policy\b"
)
ARCHIVED_VERIFIER_RULE = re.compile(
    r"Verifiers SHALL require subscriber-chosen memorized secrets to be at least "
    r"(?P<minimum>\d+) characters in length\."
)
ARCHIVED_AUTHENTICATOR_RULE = re.compile(
    r"Memorized secrets SHALL be at least (?P<minimum>\d+) characters in length if chosen by the subscriber\."
)
SUBSCRIBER_CHOICE = re.compile(
    r"\b(?:user[- ]chosen|subscriber[- ]chosen|chosen by (?:the )?(?:user|subscriber))\b"
)
OTHER_SECRET_ORIGIN = re.compile(
    r"\b(?:randomly (?:chosen|generated|assigned)|(?:chosen|generated|assigned) randomly|"
    r"(?:csp|provider|verifier)[- ](?:chosen|generated|assigned)|"
    r"(?:chosen|generated|assigned) by (?:the )?(?:csp|provider|verifier|credential service provider)|"
    r"(?:not|never) (?:user[- ]chosen|subscriber[- ]chosen|chosen by (?:the )?(?:user|subscriber)))\b"
)
TRANSITION_RULE = re.compile(
    r"\b2\.2 All operators engaged in scheduled air transport operations may continue to operate "
    r"in compliance with CAR Section 7 Series J Part III Issue III dated 24th April 2019 "
    r"till approval of their respective scheme in compliance with this CAR\."
)
SINGLE_PATH = re.compile(
    r"\bpasswords? (?:is |are )?used as (?:a )?single[- ]factor authentication(?: mechanism)?\b|"
    r"\bsingle[- ]factor passwords?\b|"
    r"\b(?:can|may) (?:still )?(?:sign in|log in|authenticate) (?:with|using) "
    r"(?:(?:just|only) (?:a |the )?password|(?:a |the )?password (?:alone|by itself|without a second factor))\b|"
    r"\bpassword-only (?:login|sign-in) is (?:possible|allowed|supported)\b|"
    r"\b(?:password|passphrase) (?:is |as )?(?:the )?only thing the user supplies\b|"
    r"\b(?:when|if) (?:it|the password|the passphrase) is the only (?:thing|credential|factor) "
    r"(?:the )?(?:user|subscriber) (?:supplies|provides|presents)"
    r"(?=\s*(?:to (?:prove|verify) (?:their|the user's) identity\b|[?.!]|$))|"
    r"\bpassword(?:s)? (?:can be |is |are )?used (?:alone|by itself)\b"
)
MFA_ONLY_PATH = re.compile(
    r"\b(?:must|always) (?:always )?use a second factor\b|"
    r"\bmfa is (?:mandatory|required) (?:for (?:every|all|each) password (?:login|sign-in)|every time)\b|"
    r"\b(?:password|passwords) (?:is |are )?(?:used )?(?:only|exclusively) "
    r"(?:used )?(?:with|as part of) (?:mfa|multi-factor authentication)\b|"
    r"\bpassword(?:s)? (?:can never|cannot) be used (?:alone|by itself)\b"
)
UNCERTAIN = re.compile(r"\b(?:unknown|not known|not sure|unclear|do not know|don't know)\b")
APPROVAL_PENDING = re.compile(
    r"\bscheme (?:is (?:still )?awaiting approval|has not yet been approved|has not yet received approval|"
    r"approval (?:is |remains )?pending|approval has not been granted)\b"
)
APPROVAL_RECEIVED = re.compile(
    r"\bscheme (?:has (?:already )?been approved|is already approved|was (?:already )?approved|"
    r"has (?:already )?received approval|approval (?:has been |was )?granted)\b"
)
NUMBER_WORDS = {"six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
                "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15}
PROPOSED_LENGTH = re.compile(rf"\b(\d+|{'|'.join(NUMBER_WORDS)})[- ]characters?\b")
POSITIVE_LENGTH_QUESTION = re.compile(
    rf"\bcan (?:we|i|the verifier) set\b|\bis (?:an? )?(?:\d+|{'|'.join(NUMBER_WORDS)})[- ]characters?"
    r"(?: (?:password |passphrase )?minimum| (?:password|passphrase))? (?:sufficient|long enough|permitted)"
    r"(?=\s*(?:\?|(?:when|if)\b))"
)
DGCA_REVISION = re.compile(r"\b(?:revision|rev\.?)\s*(\d+)\b")


@dataclass(frozen=True)
class RuleDecision:
    rule: str
    facts: dict[str, str]
    status: str
    answer: str
    citations: list[dict[str, str]]
    follow_up: str | None = None


def normalize_question(text):
    return " ".join(text.casefold().replace("’", "'").split())


def clause_in_context(evidence, revision, page, pattern):
    for hit in evidence:
        if hit["revision"] == revision and hit["pdf_page"] == page:
            match = pattern.search(hit["text"])
            if match:
                return match, {"chunk_id": hit["id"], "quote": match[0]}
    return None


def password_path(text):
    single, mfa_only = SINGLE_PATH.search(text), MFA_ONLY_PATH.search(text)
    if UNCERTAIN.search(text) or bool(single) == bool(mfa_only):
        return "unknown"
    return "password_only_possible" if single else "mfa_only"


def numeric(token):
    return NUMBER_WORDS[token] if token in NUMBER_WORDS else int(token)


def password_decision(text, evidence):
    path = password_path(text)
    single = clause_in_context(evidence, "current", 25, SINGLE_RULE)
    mfa = clause_in_context(evidence, "current", 25, MFA_RULE)
    facts = {"password_path": path}
    if path == "unknown":
        if not (single and mfa):
            return None
        single_min, mfa_min = numeric(single[0]["minimum"]), numeric(mfa[0]["minimum"])
        return RuleDecision("nist_password_length", facts, "needs_clarification",
                            f"Can the password ever be used without a second factor? Password-only sign-in "
                            f"requires at least {single_min} characters. A minimum of {mfa_min} may be allowed "
                            "when the password is only used as part of MFA.", [single[1], mfa[1]])

    selected = single if path == "password_only_possible" else mfa
    if selected is None:
        return None
    minimum = numeric(selected[0]["minimum"])
    proposed = {numeric(token) for token in PROPOSED_LENGTH.findall(text)}
    prefix = ""
    if len(proposed) == 1 and POSITIVE_LENGTH_QUESTION.search(text):
        prefix = "Yes. " if next(iter(proposed)) >= minimum else "No. "
    if path == "password_only_possible":
        answer = f"{prefix}The password-only sign-in path requires at least {minimum} characters under NIST SP 800-63B-4."
    else:
        answer = f"{prefix}NIST SP 800-63B-4 permits a minimum of {minimum} characters when the password is only used as part of MFA."
    return RuleDecision("nist_password_length", facts, "answered", answer, [selected[1]])


def supported_maximum_decision(evidence):
    facts = {"requested_limit": "supported_maximum"}
    clause = clause_in_context(evidence, "current", 25, SUPPORTED_MAXIMUM_RULE)
    if clause is None:
        return RuleDecision("nist_supported_maximum", facts, "insufficient_evidence", "The supported maximum clause is missing.", [])
    length = numeric(clause[0]["minimum"])
    answer = (f"NIST SP 800-63B-4 recommends supporting a maximum password length of at least {length} characters. "
              "That figure is a lower bound on the supported maximum.")
    return RuleDecision("nist_supported_maximum", facts, "answered", answer, [clause[1]])


def archived_password_decision(evidence, *, compare):
    archive = clause_in_context(evidence, "archived", 24, ARCHIVED_VERIFIER_RULE)
    if archive is None:
        archive = clause_in_context(evidence, "archived", 24, ARCHIVED_AUTHENTICATOR_RULE)
    facts = {"password_choice": "subscriber"}
    rule = "nist_archived_subscriber_minimum"
    final = None
    if compare:
        rule = "nist_password_minimum_comparison"
        facts["password_path"] = "password_only_possible"
        final = clause_in_context(evidence, "current", 25, SINGLE_RULE)
    if archive is None or (compare and final is None):
        return RuleDecision(rule, facts, "insufficient_evidence", "A required minimum-length clause is missing.", [])

    # The number and its citation come from the same matched sentence for each edition.
    minimum = numeric(archive[0]["minimum"])
    answer = f"Archived NIST SP 800-63B requires at least {minimum} characters for a subscriber-chosen password."
    citations = [archive[1]]
    if final is not None:
        final_minimum = numeric(final[0]["minimum"])
        answer += f" Final NIST SP 800-63B-4 requires at least {final_minimum} characters for password-only sign-in."
        citations.append(final[1])
    return RuleDecision(rule, facts, "answered", answer, citations)


def approval_decision(text, evidence):
    clause = clause_in_context(evidence, "dgca-rev2", 2, TRANSITION_RULE)
    if clause is None:
        return None
    pending, approved = APPROVAL_PENDING.search(text), APPROVAL_RECEIVED.search(text)
    if UNCERTAIN.search(text) or bool(pending) == bool(approved):
        state = "unknown"
        status = "needs_clarification"
        answer = (
            "The historical transition in section 2.2 depends on approval of the operator's scheme. "
            "Please provide the operator's DGCA scheme approval record, including whether and when "
            "approval was granted, to establish its status at the date in question."
        )
    elif pending:
        state = "pending"
        status = "answered"
        answer = (
            "For this historical hypothetical, section 2.2 permits the operator to continue under the "
            "referenced 2019 requirements until its scheme is approved."
        )
    else:
        state = "approved"
        status = "answered"
        answer = "For this historical hypothetical, the section 2.2 transition allowance ends when the operator's scheme is approved."
    return RuleDecision("dgca_scheme_transition", {"scheme_approval": state}, status, answer, [clause[1]])


def decide_applicability(question, library, evidence, requested_editions):
    text = normalize_question(question)
    if library == "nist":
        if requested_editions == {"current"} and SUPPORTED_MAXIMUM_QUESTION.search(text):
            return supported_maximum_decision(evidence)
        if (not requested_editions and PRIVATE_POLICY_REFERENCE.search(text)
                and all(hit["revision"] in {"current", "archived"} for hit in evidence)):
            return RuleDecision("private_policy_source_request", {"source_scope": "public_nist"},
                                "insufficient_evidence", "The organization's policy is required.", [],
                                follow_up="Please share the relevant excerpt of the private policy so I can check what it requires.")
    if (library == "nist" and "maximum" not in text
            and re.search(r"\b(?:minimum|long enough|characters? (?:enough|permitted|sufficient)|at least)\b", text)):
        if requested_editions == {"current"} and re.search(r"\b(?:password|passphrase)s?\b", text):
            return password_decision(text, evidence)
        if (re.search(r"\b(?:passwords?|passphrases?|memorized secrets?)\b", text)
                and SUBSCRIBER_CHOICE.search(text) and not OTHER_SECRET_ORIGIN.search(text) and not UNCERTAIN.search(text)):
            if requested_editions == {"archived"}:
                return archived_password_decision(evidence, compare=False)
            if requested_editions == {"archived", "current"} and password_path(text) == "password_only_possible":
                return archived_password_decision(evidence, compare=True)
    if (library == "dgca" and set(DGCA_REVISION.findall(text)) == {"2"}
            and re.search(r"(?:\bsection\s+|§\s*)2\.2\b", text) and "scheme" in text):
        return approval_decision(text, evidence)
    return None
