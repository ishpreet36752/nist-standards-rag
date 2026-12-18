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

I checked the source page, indexed chunk, and exact prompt. Both minimums and their conditions arrived at rank one. The first visible error was in generation, where the model used the maximum-length recommendation and skipped the relevant minimum.

I first replayed the scenario with only the verified clause, holding the question, prompt template, model, and decoding settings fixed. If the answer still missed the minimum, I would reconsider the role of the surrounding text and test how the model interprets the login path. The replay gave the correct minimum of 15. [Source-only replay](runs/evidence-current.json)

With only the same original rank-one chunk, the direct answer stayed correct. The scenario answer said the minimum was eight and then said eight was disallowed. With the original three chunks fixed, prompting the model to quote the rule first recovered the correct decision. The model still omitted the quote and chunk ID and dropped the word “only” from its explanation of the MFA condition. I would test paraphrases and both login paths before relying on that change. [Same-chunk control](runs/baseline-top-1.json) · [Prompt replay](runs/baseline-quote-first.json)

## Why this matters in aviation

A DGCA Civil Aviation Requirement on flight duty limitations identifies its revision on page one. Section 2.2 on page two describes a transition tied to approval of a particular operator’s scheme. A research assistant could retrieve the right revision, then still apply it incorrectly if it overlooked that approval condition. For a tool like Polaris Co-Pilot, I would test whether the answer cites the transition clause and asks for the operator’s approval status when the public documents leave it unresolved. [DGCA CAR, pages 1–2](https://www.dgca.gov.in/digigov-portal/Upload?attachId=L9H5swpjrIPPIVu9QR7XQg%3D%3D&flag=iframeAttachView#page=1) · [Polaris Co-Pilot](https://www.polarisaviation.in/it-solution/polaris-co-pilot)

[Code, source PDFs, and complete run records](https://github.com/ishpreet36752/nist-standards-rag)
