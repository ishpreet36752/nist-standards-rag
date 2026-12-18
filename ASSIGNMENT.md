# Evidence Use in a NIST RAG Prototype

Polaris Aviation candidate assignment

## What I built

I wanted to see whether a retrieval-augmented generation (RAG) assistant could apply an authentication requirement when two revisions of the standard were available. I chose the archived and current NIST SP 800-63B publications and used an AI coding assistant to implement and run the prototype. I made the exact text sent to the model part of the run record so I could trace a wrong answer back to the point where it first diverged from the source.

The baseline indexed 724 text chunks from 209 PDF pages. It ranked both editions with TF-IDF and gave the top three passages to a local Qwen2.5-1.5B model. Each run saved the chunk text, rank, revision, PDF page, prompt, and verbatim answer.

## Question the system answered well

**Question**

> Under NIST SP 800-63B-4, what is the minimum length of a password used as a single-factor authentication mechanism?

**Retrieved evidence**

- **Rank 1** `current-p025-w106`, PDF p. 25, §3.1.1.2. The passage specifies “a minimum of 15 characters in length” for single-factor use and limits the shorter minimum to passwords “only used as part of multi-factor authentication processes”.
- **Ranks 2 and 3** `current-p128-w000` and `current-p128-w106`. The overlapping change-log passages note the increase in the single-factor minimum. [Full retrieved chunks](runs/baseline-direct.json)

**Verbatim answer**

> The minimum length of a password used as a single-factor authentication mechanism, as per NIST SP 800-63B-4, is 15 characters.

**My judgment.** The model gave the correct number for the right authentication method and revision. It omitted the requested chunk ID. [NIST §3.1.1.2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63b-4.pdf#page=25)

## Question the system handled poorly

**Question**

> Under SP 800-63B-4, users can enable MFA, but they can still sign in with just a password. Can we set the password minimum to eight characters?

**Retrieved evidence**

- **Rank 1** `current-p025-w106`. The same passage reached the model, including the two minimums and a separate maximum-length recommendation.
- **Ranks 2 and 3** `current-p098-w212` discusses password length and threat models. `archived-p064-w000` discusses reauthentication timeouts. [Full retrieved chunks](runs/baseline.json)

**Verbatim answer**

> The evidence provided does not directly address the question of setting the password minimum to eight characters. The document mentions that password verifiers and CSPs SHOULD permit a maximum password length of at least 64 characters, but it does not specify a minimum length requirement. Therefore, the answer is missing.

**My judgment.** The maximum-length recommendation is real. The answer missed the applicable minimum immediately above it. Since users can sign in with a password alone, the minimum for that path is 15 characters. [NIST §3.1.1.2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63b-4.pdf#page=25)

## Where the weaker answer went wrong

I checked the source page, the indexed chunk, and the exact model input. The full clause survived extraction and arrived at rank one. The first visible error was in generation. The model used the maximum-length recommendation and overlooked the minimum and its condition in the same passage.

My first experiment was to replay the scenario with only the verified clause, holding the question, prompt template, model, and decoding settings fixed. A repeated error would have weakened the hypothesis that the original evidence context contributed and led me to test how the model maps optional MFA to password-only login. The replay gave the correct minimum of 15. [Source-only replay](runs/evidence-current.json)

I then gave both questions the same original rank-one chunk on its own. The direct question still got 15. The scenario answer said eight and then contradicted itself by saying eight was disallowed. Removing the other chunks was insufficient. Asking for a quotation before the answer, with the original three chunks fixed, recovered the correct decision, but the model still omitted the quotation and chunk ID. I would check whether that improvement holds across several paraphrases and both login paths before treating it as a reliable fix. [Same-chunk control](runs/baseline-top-1.json) · [Prompt replay](runs/baseline-quote-first.json)

## Why this matters in aviation

A DGCA Civil Aviation Requirement on flight duty limitations identifies its revision on page one. Section 2.2 on page two describes a transition tied to approval of a particular operator’s scheme. A research assistant could retrieve the right revision, then still apply it incorrectly if it overlooked that approval condition. For a tool like Polaris Co-Pilot, I would test whether the answer cites the transition clause and asks for the operator’s approval status when the public documents leave it unresolved. [DGCA CAR, pages 1–2](https://www.dgca.gov.in/digigov-portal/Upload?attachId=L9H5swpjrIPPIVu9QR7XQg%3D%3D&flag=iframeAttachView#page=1) · [Polaris Co-Pilot](https://www.polarisaviation.in/it-solution/polaris-co-pilot)

[Code, source PDFs, and complete run records](https://github.com/ishpreet36752/nist-standards-rag)
