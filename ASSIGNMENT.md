# How a Document Assistant Misread a Rule

Polaris Aviation candidate assignment

I built a small assistant to answer sign-in questions from two editions of a public standard. I wanted to know whether it could find the right rule, apply it to a real question, and show a source a reviewer could check. An airline compliance team faces the same problem when deciding which version of a rule applies and whether the operator meets its conditions. [Polaris Co-Pilot](https://www.polarisaviation.in/it-solution/polaris-co-pilot)

I chose the documents and decided to save the exact search results, text sent to the model, and answers for each run. That let me replay a failure by changing one thing at a time. I used an AI coding assistant to implement and run the prototype. The three day labels organize the phases of the project.

## Day 1 Build the assistant and record a baseline

Source PDFs → Searchable passages → Top three in the prompt → Model answer

- **Prepare the sources.** I saved the withdrawn edition and the final **NIST SP 800-63B-4**, Revision 4 of a U.S. National Institute of Standards and Technology publication on digital sign-in. I recorded each file’s fingerprint so a rerun could verify it was reading the same PDF.
- **Split and search.** I extracted 209 pages into 724 short passages, or **chunks**. Each passage held up to 130 words from one page. Neighbors shared 24 words to help keep sentences near a boundary together. The first search used **TF-IDF**, which gives distinctive words and two-word phrases more weight.
- **Pass the evidence to the model.** A small local Qwen model received the question, the three highest-ranked passages, and instructions to answer from that evidence and cite a passage ID. This is **retrieval-augmented generation (RAG)**. Search supplies the reading material and the model writes from it. [Code and run instructions](README.md)

**How to read the logs.** The instructions say “Answer the question using only the evidence below.” The prompt labels each passage with its edition, PDF page and ID. `current-p025-w106` starts after 106 extracted words on page 25 of the final PDF. `current-p128-w000` begins at the first word on page 128, the change log. A reviewer can use the ID to match the model’s input to the source page.

### Question the system answered well

> Under NIST SP 800-63B-4, what is the minimum length of a password used as a single-factor authentication mechanism?

**Retrieved evidence.** Rank 1 was `current-p025-w106`, §3.1.1.2. Its password-only rule says “a minimum of 15 characters in length.” Ranks 2 and 3, `current-p128-w000` and `current-p128-w106`, were overlapping change-log excerpts mentioning the increase. [Exact prompt and passages](runs/baseline-direct.json)

**Verbatim answer**

> The minimum length of a password used as a single-factor authentication mechanism, as per NIST SP 800-63B-4, is 15 characters.

**My judgment.** The rule on page 25 supports the answer. The model gave the correct minimum and omitted the requested passage ID. [NIST §3.1.1.2, PDF page 25](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63b-4.pdf#page=25)

## Day 2 Trace the failure from source to answer

**Question the system handled poorly**

> Under SP 800-63B-4, users can enable MFA, but they can still sign in with just a password. Can we set the password minimum to eight characters?

**MFA** means multi-factor authentication, such as signing in with a password and an authenticator code. The deciding fact is that users in this question can still sign in with a password alone.

**Retrieved evidence.** The same passage, `current-p025-w106`, ranked first and reached the model. It contained all three of these lines of guidance. [Source page](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63b-4.pdf#page=25)

| When the rule applies | What the top passage says |
| --- | --- |
| Password works on its own | A “minimum of 15 characters” is required. |
| Password works only with MFA | Passwords “only used as part of multi-factor authentication processes” may have “a minimum of eight characters”. |
| Long passwords the system should accept | It should permit a “maximum password length of at least 64 characters”. |

The other hits were `current-p098-w212`, on password length and threats, and `archived-p064-w000`, on sign-in timeouts. [Exact prompt and all three passages](runs/baseline.json)

**Verbatim answer**

> The evidence provided does not directly address the question of setting the password minimum to eight characters. The document mentions that password verifiers and CSPs SHOULD permit a maximum password length of at least 64 characters, but it does not specify a minimum length requirement. Therefore, the answer is missing.

**My judgment.** The answer picked up the 64-character recommendation about how long a password the system should accept. It missed the 15-character minimum that applies when password-only sign-in is possible. **CSPs** are credential service providers, the organizations or services that manage sign-in credentials.

### Where it first went wrong and how I tested it

I followed the governing sentence from the PDF to the ranked results and into the exact prompt. It survived every step. The first observable error was in the answer’s use of that sentence.

- **First replay.** I kept the question, model and instructions fixed and supplied only the verified minimum-length rule. It ruled out eight and gave 15. If it had still failed with that rule alone, I would have tested whether the model understood that MFA was optional. [Clause-only replay](runs/evidence-current.json)
- **Same evidence, two questions.** With the complete top passage and the other two passages removed, the direct question still got 15. The scenario answer said the minimum was eight and then said eight was disallowed. The failure could recur even without the lower-ranked hits. [One-passage replay](runs/baseline-top-1.json)
- **Same evidence, different instruction.** Asking the model to quote the rule first produced the right decision on the original three passages. It still omitted the quote and passage ID. [Prompt-only replay](runs/baseline-quote-first.json)

## Day 3 Change the decision path and rerun the tests

**Apply the condition before choosing a number.** I added explicit code for the clauses I had reviewed. It checks whether password-only sign-in is possible, then reads the number and quote from the matching sentence. Optional MFA returns 15. When a password is used exclusively with MFA, eight may be allowed. If the login path is unclear, the system can ask which path users have. Other questions use the citation-checked model response. [Three-way evaluation](eval/APPLICABILITY.md)

**Fix search where it missed a rule.** The archived eight-character rule for a user-chosen password ranked fourth, just outside the prompt. I combined keyword matching with search by related meaning, reserved a slot per edition for comparisons, and used the archive’s term “memorized secret” to reorder its results. Reordering with a general-purpose model dropped evidence coverage from **10/11 to 6/11**. The selected version put all required passages in the top three for **11/11** questions with known sources, up from **7/11** at baseline. [Search comparison](eval/HYBRID.md)

**Check what the quote supports.** A quote can be genuine and still support the wrong claim. In the edition comparison, the citation checker accepted a real sentence about the 64-character supported maximum beside a claim about the 15-character minimum. Reading the number and quote from the same retrieved rule fixed that mismatch and let the system cite the archived eight-character answer. That pairing covers the clauses I coded. The general checker still verifies that the quoted words appear in a retrieved passage. [Citation comparison](eval/CITATIONS.md)

### What the twelve tests showed

| Version tested | Correct decisions |
| --- | --- |
| Original search and model | 3/12 |
| Required a verified quote. A correct draft was withheld. | 2/12 |
| Added explicit checks for which rule applies | 6/12 |
| Improved search across editions | 8/12 |
| Paired each tested minimum with its own quote | 9/12 |
| Fixed the password-only rewording, supported maximum and private policy request | **12/12** |

I reviewed what the system delivered against the expected decisions. The final run gave verified quotes for all **11 cases with a source** and requested the private policy in the remaining case. I used these cases to guide the fixes. My next test would use an unseen rule with a date-based exception and vary how the deciding date is stated. [First evaluation](eval/RESULTS.md) · [Final evaluation](eval/DECISIONS.md) · [Complete run](eval/decision-results.json)

### What this means for aviation

I tested a historical flight-duty rule from India’s Directorate General of Civil Aviation (DGCA) with a hypothetical airline. The rule (§2.2) ties the transition to the approval of the airline’s flight-duty plan. With approval still pending in the test, the assistant explained when the older requirements could continue. With approval status unknown, it cited the rule and asked for the missing record. [DGCA rule, PDF page 2](https://www.dgca.gov.in/digigov-portal/Upload?attachId=L9H5swpjrIPPIVu9QR7XQg%3D%3D&flag=iframeAttachView#page=2) · [Aviation notes](AVIATION.md)

> Please provide the operator's DGCA scheme approval record, including whether and when approval was granted, to establish its status at the date in question.
