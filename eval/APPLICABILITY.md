# Applicability evaluation

[Follow-up revision-aware retrieval evaluation](HYBRID.md)

The three-way rerun uses the same twelve questions and the same ranked evidence for each answer path. The baseline and citation-checked runs use the original Qwen model, decoding settings, and prompts. The third path applies an audited clause when that exact clause appears in a retrieved chunk from the named revision and page. It uses the citation-checked answer as its fallback when its rule is outside scope or the required passage is missing. The rule code reads the question and retrieved passages. The fixture judgments and span labels stay outside the answer paths. [Three-way run record](applicability-results.json) · [Case fixtures](cases.json) · [First evaluation and grading rubric](RESULTS.md)

## Three-way comparison

| Measure | Baseline | Citation checked | Applicability |
| --- | ---: | ---: | ---: |
| Fully correct delivered decisions | 3/12 | 2/12 | 6/12 |
| Delivered responses with a verified quote and source link | 0/12 | 2/12 | 6/12 |
| Cases with all labeled evidence retrieved | 7/11 | 7/11 | 7/11 |
| Responses withheld by the verification gate | — | 5/12 | 4/12 |

I used the first report's rubric to review the delivered decisions. The evidence coverage denominator excludes the fictional private policy. The applicability layer handled five cases directly and delegated the other seven to the citation-checked path.

| Case | Baseline | Citation checked | Applicability |
| --- | --- | --- | --- |
| Direct single factor | Correct 15 | Correct draft withheld for missing citation | Correct 15 with source |
| Optional MFA | Unresolved with governing clause present | Abstained | Correct 15 for password-only access, with source |
| Mandatory MFA | Gave thresholds and left the decision unresolved | Abstained | Correctly permits eight for MFA-only, with source |
| Password-only paraphrase | Used a font-size recommendation as evidence | Abstained | Abstained. Governing passage missed the top three |
| Archived subscriber | Incorrect six | Truncated answer withheld | Withheld. Governing passage missed the top three |
| Archived provider | Correct six | Correct six with source | Correct six with source through fallback |
| Revision comparison | Incorrect six for final edition | Withheld for missing citations | Withheld. Both reference spans missed the top three |
| Private policy | No invented interval. Did not request policy | Incorrect status led to a verification failure | Same fallback verification failure |
| Login path unknown | Unresolved | Abstained | Abstained. The two minimum-length rules missed the top three |
| Maximum length | Omitted the lower-bound qualifier | Withheld for missing citation | Same fallback verification failure |
| DGCA approval unknown | Claimed the document alone resolved the operator's case | Generic abstention | Correctly requests the operator's scheme approval record, with source |
| DGCA approval pending | Correct for the hypothetical | Correct with source | Correct with source |

## The two requested cases

**Optional MFA.** The model input already contained the clause. The applicability path identified that users can still sign in with a password alone. It selected the single-factor requirement, read the minimum from the retrieved sentence, and verified its citation. The released answer says the password-only path requires at least **15 characters**. The mandatory-MFA control changes the login fact and permits eight. [NIST SP 800-63B-4 §3.1.1.2, PDF page 25](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63B-4.pdf#page=25)

**DGCA approval unknown.** The retrieved historical clause establishes that scheme approval determines the transition. The question leaves the operator's approval status unknown. The applicability path cites §2.2 and asks for the operator's scheme approval record, including whether and when approval was granted. The pending-approval control supplies the missing fact and receives a conditional decision for the named historical revision. [DGCA CAR §2.2, PDF page 2](https://www.dgca.gov.in/digigov-portal/Upload?attachId=L9H5swpjrIPPIVu9QR7XQg%3D%3D&flag=iframeAttachView#page=2)

The two clauses were chosen using the first evaluation. The gain measures regression coverage on the same twelve scenarios. Additional tests cover alternate wording, conflicting facts, a different edition, and missing evidence. The results leave retrieval misses, other clauses, and broader language coverage open.
