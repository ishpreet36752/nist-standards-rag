# Twelve case RAG evaluation

[Follow-up three-way applicability evaluation](APPLICABILITY.md)

The [fixture](cases.json) sets out the questions, expected decisions, and reference spans. The [run record](results.json) contains the original model outputs, released answers, citation errors, and ranked source references for every case.

Both arms used Qwen2.5-1.5B-Instruct Q4_K_M on llama.cpp `b13435`, with a 256-token limit and temperature zero. Both received the same top-three passages from the existing TF-IDF retriever. The checked arm changed the instruction and output schema and applied a citation gate. The gate checks provenance and sends a verification-failed response if a required citation fails. The per-case review below evaluates the decision and its applicability independently of that gate.

The NIST and DGCA cases use separate document libraries. Each DGCA question explicitly names the 26 March 2024 revision. The official PDF is fetched by URL and checked against its pinned digest. The operator and its approval state are hypothetical. [DGCA §2.2, PDF page 2](https://www.dgca.gov.in/digigov-portal/Upload?attachId=L9H5swpjrIPPIVu9QR7XQg%3D%3D&flag=iframeAttachView#page=2)

## Results

| Measure | Baseline | Citation checked |
| --- | ---: | ---: |
| Cases with all labeled evidence retrieved | 7 of 11 | 7 of 11 |
| Delivered responses with a valid retrieved chunk pointer | 0 of 12 | 2 of 12 |
| Delivered responses with a verified exact quote | 0 of 12 | 2 of 12 |
| Fully correct delivered decisions against the case rubric | 3 of 12 | 2 of 12 |
| Citation or formatting failures that the gate blocked | — | 5 of 12 |

Eleven cases require a reference span. The fictional private-policy case has no reference span in this corpus. Citation counts come from the run record. The decision counts come from a case-by-case review of the delivered text against the fixture. An answer earns full credit when it gives the applicable decision or the requested clarification and preserves the deciding condition. For the private-policy case, the rubric also expects a request for the missing policy.

| Case | Baseline | Citation checked |
| --- | --- | --- |
| Direct single factor | Correct 15-character minimum. | Correct draft withheld because it had no citation. |
| Optional MFA | Unresolved despite having the governing clause. It focused on unrelated guidance and the supported maximum. | Unresolved. The model labeled the evidence insufficient and drafted a wrong eight-character claim. The released response withheld the claim. |
| Mandatory MFA | Quoted the thresholds in prose and failed to answer whether eight was permitted. | Unresolved. The model labeled the evidence insufficient and drafted the wrong decision. The released response withheld it. |
| Password-only paraphrase | Connected password length to a 12-point font recommendation. | Abstained. The governing span missed the top three and the model's unsupported draft was withheld. |
| Archived subscriber | Incorrectly used the provider-generated six-character rule. | Withheld after a truncated model response. The subscriber-chosen rule missed the top three. |
| Archived provider | Correct six-character minimum for a randomly assigned secret. | Correct answer with a verified quote from archived §5.1.1.1. |
| Revision comparison | Reported eight for the archive and incorrectly reported six for the final edition. | Same incorrect draft withheld for missing citations. Both reference spans missed the top three. |
| Private policy | Correctly withheld a numeric interval. The answer could have asked for the private policy. | Correctly recognized that the policy was absent in the draft but mislabeled the draft as answered. The gate issued a generic verification failure. |
| Login path unknown | Unresolved. It gave neither the missing login-path question nor the two conditional branches. | Abstained. Both governing anchors missed the top three. |
| Maximum length | Identified 64 as a recommended supported maximum and omitted that this is a lower bound for capacity. | The same incomplete draft was withheld for missing citations. |
| DGCA approval unknown | Identified the transition rule, then incorrectly said the document alone could settle the operator-specific question. | Withheld a decision. It failed to explain the retrieved condition or ask for the approval record. |
| DGCA approval pending | Correctly applied the transition to the supplied hypothetical. | Correctly applied it and attached a verified quote from §2.2 on PDF page 2. |

## What improved and what still fails

The checked arm delivered source-linked answers in the archived-provider and DGCA approval-pending cases and withheld five drafts that failed the gate. Four lacked a required citation. One stopped at the token limit and did not produce valid JSON. The gate also suppresses free-text claims when the model classifies a case as insufficient evidence. That prevented the optional-MFA draft's wrong minimum from reaching the reader, even though the system still missed an answer it had enough evidence to give.

Answer coverage regressed. The system withheld the correct direct answer, and the private-policy case exposed a status-classification error. The DGCA unknown-approval case exposes the main gap in regulatory use. The paragraph was present at rank one, so the assistant could explain the transition and identify the missing operator record. The checked answer stopped at a generic abstention. A citation validator establishes that a quote came from the retrieved documents. Applying the quoted condition and distinguishing a missing document from a missing fact still need independent checks.
