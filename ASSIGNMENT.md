# Can the Airline Keep Using the Old Rule?

Polaris Aviation candidate assignment

Imagine an airline asking which rules it should follow for how long its crew can work. In the historical rule I tested, the airline could keep using the 2019 requirements until its new plan was approved. The rule tells us what approval changes. The airline’s own record tells us whether and when approval happened. This was a saved test with an imaginary airline. [Try both situations in the demo](https://ishpreet36752.github.io/nist-standards-rag/)

**What the assistant found.** Section 2.2, page 2, of a historical rule from India’s Directorate General of Civil Aviation (DGCA). The passage says operators can continue under the 2019 requirements “till approval of their respective scheme in compliance with this CAR.” In this example, the scheme is the airline’s crew duty plan. [Read the source page](https://www.dgca.gov.in/digigov-portal/Upload?attachId=L9H5swpjrIPPIVu9QR7XQg%3D%3D&flag=iframeAttachView#page=2)

**Exact answer when the approval status was unknown**

> The historical transition in section 2.2 depends on approval of the operator's scheme. Please provide the operator's DGCA scheme approval record, including whether and when approval was granted, to establish its status at the date in question.

**Exact answer when the airline was still waiting for approval**

> For this historical hypothetical, section 2.2 permits the operator to continue under the referenced 2019 requirements until its scheme is approved.

The first version said it could decide from the rule alone, even when the approval status was unknown. The revised answers show why the missing fact matters. A reviewer needs to see the rule, the fact that decides what applies, and the page they can check. [Saved aviation tests](eval/decision-results.json) · [Polaris Co-Pilot](https://www.polarisaviation.in/it-solution/polaris-co-pilot)

## Day 1 Build a small assistant I could inspect

Source PDFs → Short passages → Three search results → Answer and source

I started with two editions of a public guide to digital sign-in from the U.S. National Institute of Standards and Technology (NIST). The current edition is called **SP 800-63B-4**. I used public documents so someone else could read the same rules and repeat my tests.

I split 209 pages into 724 short passages. When I asked a question, the first version searched for matching words and sent its three best matches to a small local language model. The model wrote an answer using those passages. This setup is called **retrieval-augmented generation (RAG)**. [How to run the project](README.md)

I chose the sources and decided to save the exact question, passages, and answer for every run. That meant I could check where a mistake first appeared. I used an AI coding assistant to implement and run the prototype. The day labels group the work into three phases.

**How to check a passage.** `current-p025-w106` means the final edition, PDF page 25, starting after 106 extracted words. `current-p128-w000` starts at the top of page 128, where the change log begins.

## Two questions the original version answered differently

### The question it answered well

> Under NIST SP 800-63B-4, what is the minimum length of a password used as a single-factor authentication mechanism?

**What it found.** Its first match, `current-p025-w106`, says “a minimum of 15 characters in length” for passwords used on their own. The next two matches, `current-p128-w000` and `current-p128-w106`, are from the change log. They say the new edition “Increases the minimum length of passwords used as a single authentication factor”. [All three passages and the original question](runs/baseline-direct.json)

**Exact answer**

> The minimum length of a password used as a single-factor authentication mechanism, as per NIST SP 800-63B-4, is 15 characters.

**My judgment.** It gave the right number for signing in with just a password. It left out the requested passage ID. [NIST rule, PDF page 25](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63b-4.pdf#page=25)

### The question it handled poorly

> Under SP 800-63B-4, users can enable MFA, but they can still sign in with just a password. Can we set the password minimum to eight characters?

**MFA** means using more than one way to prove who you are, such as entering a password and a code. Here, the user can still sign in with just the password.

**What it found.** The same rule, `current-p025-w106`, was the first match. It contained these excerpts. [NIST rule, PDF page 25](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63b-4.pdf#page=25)

| What the sentence is about | Exact words from the passage |
| --- | --- |
| Signing in with just a password | “a minimum of 15 characters in length” |
| Always using a second step | “only used as part of multi-factor authentication processes” and “a minimum of eight characters” |
| How long a password the system should accept | “a maximum password length of at least 64 characters” |

The next two matches were `current-p098-w212`, about password length and threats, and `archived-p064-w000`, about sign-in timeouts. [All three passages and the original question](runs/baseline.json)

**Exact answer**

> The evidence provided does not directly address the question of setting the password minimum to eight characters. The document mentions that password verifiers and CSPs SHOULD permit a maximum password length of at least 64 characters, but it does not specify a minimum length requirement. Therefore, the answer is missing.

**My judgment.** It read the line about how long a password the system should accept and missed the minimum. Since users can still sign in with just a password, the rule calls for at least 15 characters. “CSPs” in the quote means credential service providers.

## Day 2 Find the first mistake

I followed the 15-character sentence from page 25 to the list of search results and then into the exact text sent to the model. The sentence was in the first result for both questions. The first mistake I could see was how the model used what it had read.

- **Give it just the rule.** I kept the question, model, and instructions the same and supplied only the verified minimum-length rule. The model ruled out eight and answered 15. If it had still missed the answer, I would have checked whether it understood that users could sign in with a password alone. [Test with just the rule](runs/evidence-current.json)
- **Give both questions the same full passage.** The direct question still got 15. The harder answer said the minimum was eight and then said eight was disallowed. The problem could occur even after I removed the other two search results. [Test with the full passage](runs/baseline-top-1.json)
- **Ask for a quote first.** With all three original passages, the new instruction produced the right decision. The model still left out the quote and its ID. [Test with a new instruction](runs/baseline-quote-first.json)

## Day 3 Fix the decision and check the results

**Check what applies before answering.** For the rules I reviewed, the assistant checks how users sign in, then takes the number and the quote from the same sentence. In the airline example, it checks whether the approval status is known. [How the rule checks work](eval/APPLICABILITY.md)

**Exact answer to the harder password question after the fix**

> No. The password-only sign-in path requires at least 15 characters under NIST SP 800-63B-4.

**Fix search where it missed a rule.** An older rule for a password chosen by the user originally came fourth, so the model never saw it. Searching by edition and using the older wording helped. The top three results contained all the required evidence in **11 of 11** tests with sources, up from **7 of 11**. [Search tests](eval/HYBRID.md)

**Check that a quote supports the claim.** One answer cited a real line about 64 while claiming the minimum was 15. Taking the number and quote from the same sentence fixed this for the rules I coded. The general quote check still checks whether the words appear in the source. [Citation tests](eval/CITATIONS.md)

| What I tested | Correct answers or follow-ups |
| --- | --- |
| First version | 3/12 |
| Required a verified quote. A correct answer was withheld. | 2/12 |
| Added checks for when the rule applies | 6/12 |
| Improved search across editions | 8/12 |
| Paired each tested minimum with its own quote | 9/12 |
| Fixed three remaining cases, including asking for a missing policy | **12/12** |

The final version got all twelve decisions on the same questions I used to guide the fixes. It gave a verified quote in eleven cases and asked for the private policy in the case where a source was missing. I would test a new rule with a date-based exception next to see how well this approach transfers. [First evaluation](eval/RESULTS.md) · [Final evaluation](eval/DECISIONS.md) · [Complete run](eval/decision-results.json)
