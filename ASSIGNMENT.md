# How My Assistant Misread a Rule

Polaris Aviation candidate assignment

## What I built

I built a small assistant that answers sign-in questions using two editions of a NIST guide. I chose the documents and saved exactly which passages the model saw and what it answered, so I could trace mistakes. I used an AI coding assistant to implement and run the prototype.

## Why I built it

I wanted to know if the assistant could apply a rule it had found. An airline compliance team needs the right rule, the conditions that make it apply, and a source to show a reviewer. Polaris Co-Pilot helps teams research aviation rules with source references. [Polaris Co-Pilot](https://www.polarisaviation.in/it-solution/polaris-co-pilot)

## Terms that help read the examples

- **RAG** means retrieval-augmented generation. Search finds short passages called **chunks**, and the model uses them to answer. **Rank one** is the first search result.
- **NIST SP 800-63B-4** is Revision 4 of a U.S. National Institute of Standards and Technology Special Publication on digital sign-in. The archived edition is the earlier version.
- **Passage IDs** let me replay the search. `current-p025-w106` means the final edition, PDF page 25, starting after the first 106 words. `current-p128-w000` starts at the beginning of PDF page 128, the change log. A **citation** points to the source page and section (§).
- **MFA** means using more than one factor to sign in, such as a password and an authenticator code. A **CSP** is a credential service provider, the service that issues or manages login credentials.

## Day 1 Build and record the first answers

The day labels group the work into three phases. I split 209 PDF pages into 724 passages. I ranked them with TF-IDF, a keyword search that gives extra weight to distinctive words. A local Qwen model received the top three. I saved the passages and its answer.

**Question the system answered well**

> Under NIST SP 800-63B-4, what is the minimum length of a password used as a single-factor authentication mechanism?

**Retrieved evidence**

- **Rank 1** `current-p025-w106`, PDF p. 25, §3.1.1.2. The rule sets a “minimum of 15 characters” for passwords used as a single factor.
- **Ranks 2 and 3** `current-p128-w000` and `current-p128-w106`. The overlapping change-log passages note the increase in the single-factor minimum. [Full retrieved chunks](runs/baseline-direct.json)

**Verbatim answer**

> The minimum length of a password used as a single-factor authentication mechanism, as per NIST SP 800-63B-4, is 15 characters.

**My judgment.** The answer gave the right number for password-only sign-in. It omitted the requested passage ID. [NIST §3.1.1.2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63b-4.pdf#page=25)

## Question the system handled poorly

**Question**

> Under SP 800-63B-4, users can enable MFA, but they can still sign in with just a password. Can we set the password minimum to eight characters?

**Retrieved evidence**

- **Rank 1** `current-p025-w106`, PDF p. 25, §3.1.1.2. The passage gives the 15-character password-only minimum. It permits eight characters for passwords “only used as part of multi-factor authentication processes”. The next item recommends a “maximum password length of at least 64 characters”.
- **Ranks 2 and 3** `current-p098-w212` discusses password length and threat models. `archived-p064-w000` discusses reauthentication timeouts. [Full retrieved chunks](runs/baseline.json)

**Verbatim answer**

> The evidence provided does not directly address the question of setting the password minimum to eight characters. The document mentions that password verifiers and CSPs SHOULD permit a maximum password length of at least 64 characters, but it does not specify a minimum length requirement. Therefore, the answer is missing.

**My judgment.** The model picked up the recommendation about the longest password the system should support. It missed the minimum for this case. Users can still sign in with a password alone, so that path requires at least 15 characters. [NIST §3.1.1.2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63b-4.pdf#page=25)

## Day 2 Find where the answer went wrong

I traced the rule from the PDF to the exact text sent to the model. The rule arrived first. The error appeared when the model wrote its answer and chose the wrong part of the passage.

With just the relevant clause, the same model answered 15. If it had still failed, I would have tested how it interpreted the sign-in scenario. With the entire top passage, the direct answer stayed correct and the scenario answer contradicted itself. [First test](runs/evidence-current.json) · [Same-passage test](runs/baseline-top-1.json)

I built twelve repeatable tests. The baseline scored **3/12**. Requiring a verified citation dropped that to **2/12**. The check also blocked a correct answer with a missing citation. [First evaluation](eval/RESULTS.md)

## Day 3 Fix the decisions and rerun the tests

I made the system check the sign-in facts first and take the number and citation from the same rule. Optional MFA now returns **15** because password-only sign-in is still possible. The MFA-only test permits eight. I also combined keyword search with search by meaning, filtered by edition, and used the archive’s term “memorized secret” to rank older passages. The required evidence reached the top three in **11 of 11** cases with a source, up from **7 of 11**. [Search comparison](eval/HYBRID.md)

On the same twelve cases, the score reached **9/12**, then **12/12** after the system answered a reworded password-only question directly, cited the recommendation to support a maximum of at least 64 characters, and asked for the missing private policy. [Final results](eval/DECISIONS.md) · [Run log](eval/decision-results.json)

The aviation test uses a historical flight-duty rule from India’s Directorate General of Civil Aviation (DGCA). The assistant found the rule and asked for the record showing whether the airline’s plan had been approved. [DGCA rule, §2.2](https://www.dgca.gov.in/digigov-portal/Upload?attachId=L9H5swpjrIPPIVu9QR7XQg%3D%3D&flag=iframeAttachView#page=2)

[Code, source PDFs, and complete run records](https://github.com/ishpreet36752/nist-standards-rag)
