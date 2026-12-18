# Evidence Use in a NIST RAG Prototype

Polaris Aviation candidate assignment

## What I built

I wanted to see whether a retrieval-augmented generation (RAG) assistant could apply an authentication requirement when two revisions of the standard were available. I chose the archived and current NIST SP 800-63B publications and used an AI coding assistant to implement and run the prototype. I made the exact text sent to the model part of the run record so I could trace a wrong answer back to the point where it first diverged from the source.

The baseline indexed 724 text chunks from 209 PDF pages. It ranked both editions with TF-IDF and gave the top three passages to a local Qwen2.5-1.5B model. Each run saved the chunk text, rank, revision, PDF page, prompt, and verbatim answer.

## Question the system answered well

**Question**

> Under NIST SP 800-63B-4, what is the minimum length of a password used as a single-factor authentication mechanism?

**Retrieved evidence**

- **Rank 1** `current-p025-w106`, PDF p. 25, §3.1.1.2. The rule sets a “minimum of 15 characters” for passwords used as a single factor.
- **Ranks 2 and 3** `current-p128-w000` and `current-p128-w106`. The overlapping change-log passages note the increase in the single-factor minimum. [Full retrieved chunks](runs/baseline-direct.json)

**Verbatim answer**

> The minimum length of a password used as a single-factor authentication mechanism, as per NIST SP 800-63B-4, is 15 characters.

**My judgment.** The model gave the correct number for the right authentication method and revision. It omitted the requested chunk ID. [NIST §3.1.1.2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63b-4.pdf#page=25)

## Question the system handled poorly

**Question**

> Under SP 800-63B-4, users can enable MFA, but they can still sign in with just a password. Can we set the password minimum to eight characters?

**Retrieved evidence**

- **Rank 1** `current-p025-w106`, PDF p. 25, §3.1.1.2. The rule permits an eight-character minimum for passwords “only used as part of multi-factor authentication processes”. The next item recommends a “maximum password length of at least 64 characters”.
- **Ranks 2 and 3** `current-p098-w212` discusses password length and threat models. `archived-p064-w000` discusses reauthentication timeouts. [Full retrieved chunks](runs/baseline.json)

**Verbatim answer**

> The evidence provided does not directly address the question of setting the password minimum to eight characters. The document mentions that password verifiers and CSPs SHOULD permit a maximum password length of at least 64 characters, but it does not specify a minimum length requirement. Therefore, the answer is missing.

**My judgment.** The model correctly reported the maximum-length recommendation and missed the applicable minimum. Because users can sign in with a password alone, the answer is no. That path requires at least 15 characters. [NIST §3.1.1.2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63b-4.pdf#page=25)

## Where the weaker answer went wrong

I checked the source page, indexed chunk, and exact prompt. The governing condition arrived at rank one. The first visible error was in generation, where the model used the maximum-length recommendation and skipped the applicable minimum.

I reran the same question with just the verified clause, using the same prompt template, model, and decoding settings. It returned 15. A repeated miss would have led me to test how the model inferred the login path. With the original top chunk alone, the direct answer stayed correct and the scenario answer gave eight and then said eight was disallowed. [Source-only replay](runs/evidence-current.json) · [Same-chunk control](runs/baseline-top-1.json)

## What changed and what improved

The revised path identifies whether password-only sign-in is possible, then takes the threshold and citation from the applicable retrieved sentence. The optional-MFA question now returns **15** with the single-factor clause. The MFA-only control permits **eight** when the password is used exclusively with MFA. [Final run log](eval/decision-results.json)

On the same twelve regression cases, correct delivered decisions rose from **9/12 to 12/12**, and verification blocks fell from **two to zero**. The final rerun answered the password-only paraphrase directly, cited the recommendation to support a maximum of **at least 64 characters**, and requested the missing private policy. I used this suite to develop the changes. [Before and after results](eval/DECISIONS.md)

## Why this matters in aviation

The historical DGCA flight-duty transition in §2.2 depends on approval of an operator’s scheme. That fact plays the same role as the login path in the NIST example. In the unknown-approval test, the system cites §2.2 and asks for the operator’s approval record. [DGCA CAR §2.2](https://www.dgca.gov.in/digigov-portal/Upload?attachId=L9H5swpjrIPPIVu9QR7XQg%3D%3D&flag=iframeAttachView#page=2) · [Polaris Co-Pilot](https://www.polarisaviation.in/it-solution/polaris-co-pilot)

[Code, source PDFs, and complete run records](https://github.com/ishpreet36752/nist-standards-rag)
