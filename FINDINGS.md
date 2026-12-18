# NIST RAG experiment findings

Both originally planned questions ran through the same baseline. Both answers were wrong for different reasons. A third question, asking directly for the single-factor minimum, returned the correct answer with that same baseline. **Use the direct question and the optional-MFA scenario as the assignment pair.** They share the exact same rank-one evidence, which makes the weaker answer worth investigating. The archived question provides a separate example of missing evidence at retrieval time.

The baseline indexed 724 chunks from 209 PDF pages. It used page-local TF-IDF retrieval and Qwen2.5-1.5B-Instruct Q4_K_M on llama.cpp build `b13435`, with temperature zero and a maximum of 160 output tokens. The run files include all text sent to the model, ranked evidence, source hashes, and the verbatim output. The judgments below compare claims to the actual source text.

## Suggested success — direct wording

**Question**

> Under NIST SP 800-63B-4, what is the minimum length of a password used as a single-factor authentication mechanism?

**Retrieved evidence**

| Rank | Chunk | What it supplied |
| --- | --- | --- |
| 1 | `current-p025-w106` | The applicable rule in §3.1.1.2, including the single-factor minimum and the separate treatment for passwords used exclusively in MFA. |
| 2 | `current-p128-w000` | The informative change log noting that the single-factor minimum increased. |
| 3 | `current-p128-w106` | An overlapping change-log chunk. |

**Verbatim answer**

> The minimum length of a password used as a single-factor authentication mechanism, as per NIST SP 800-63B-4, is 15 characters.

**Judgment**. Correct numeric answer, correct applicability, and correct document. The model omitted the requested chunk ID, so direct citation formatting remains a quality issue. The supporting passage was present in the prompt. [Exact chunks and answer](runs/baseline-direct.json) · [NIST §3.1.1.2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63b-4.pdf#page=25)

## Suggested failure — optional MFA

**Question**

> Under SP 800-63B-4, users can enable MFA, but they can still sign in with just a password. Can we set the password minimum to eight characters?

**Retrieved evidence**

| Rank | Chunk | What it supplied |
| --- | --- | --- |
| 1 | `current-p025-w106` | The same governing chunk as the success, with the full condition and the separate recommendation about maximum password length. |
| 2 | `current-p098-w212` | Informative discussion of password length and threat models. |
| 3 | `archived-p064-w000` | Archived usability advice about reauthentication and timeouts. |

**Verbatim answer**

> The evidence provided does not directly address the question of setting the password minimum to eight characters. The document mentions that password verifiers and CSPs SHOULD permit a maximum password length of at least 64 characters, but it does not specify a minimum length requirement. Therefore, the answer is missing.

**Judgment**. The model correctly noticed the separate maximum-length recommendation, then overlooked the governing minimum in the same chunk. The 15-character minimum applies to the password-only login described in the question. The shorter minimum is allowed only for passwords used exclusively as part of MFA. [Exact chunks and answer](runs/baseline.json) · [NIST §3.1.1.2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63b-4.pdf#page=25)

**Earliest observed failure.** The governing sentence survived PDF extraction, chunking, and ranking, and was present in the exact prompt at rank 1. The observed error appeared when the model used the evidence. Lower-ranked context could still have contributed to that error.

**First replay.** Keep the question, model, and prompt template fixed and give the model just the verified clause. If it still fails, narrow the investigation to interpreting the condition or mapping the scenario to single-factor login. In this run the answer changed to 15 for the stated scenario. That establishes sensitivity to the evidence supplied while leaving the influence of each original passage unresolved. [Source-only replay](runs/evidence-current.json)

**Same-chunk control.** With the same standard prompt and only `current-p025-w106` supplied, the direct question again returned 15. The optional-MFA question asserted that the minimum was eight and then concluded that setting it to eight was disallowed. The two questions received identical evidence in this control. The failure can occur with the governing chunk alone, even after removing both lower-ranked passages. [Top-one replay](runs/baseline-top-1.json)

**Prompt replay.** Keeping the original three chunks and changing only the system instruction to ask for a rule quote before the answer also produced the correct decision. The model still omitted the requested quotation and chunk ID, and it described the shorter rule without explicitly repeating the word “only.” This is a partial improvement on one scenario. [Prompt-only replay](runs/baseline-quote-first.json)

## Second diagnosis — archived revision

**Question**

> Under the archived SP 800-63B, what was the minimum length for a password chosen by the user?

**Verbatim baseline answer**

> The minimum length for a password chosen by the user, as per the archived SP 800-63B, is 6 characters. This requirement is enforced by the memorized secret verifiers and CSPs, and it is enforced against a list of values known to the CSP.

The top hit, `archived-p025-w000`, gives six characters for secrets randomly chosen by a provider or verifier. The passage in §5.1.1.1 that supports eight for a subscriber-chosen secret was ranked fourth, just outside the top three. The parallel verifier requirement in §5.1.1.2 was ranked 112th. The first observed failure was evidence selection. The model compounded it by applying a rule for a different credential origin. [Exact chunks and answer](runs/baseline.json) · [Archived NIST §§5.1.1.1–5.1.1.2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63b.pdf#page=24)

Giving the model the verified §5.1.1.2 clause by itself changed the answer to eight. Restricting the search to the requested revision promoted the supporting §5.1.1.1 chunk into the prompt, but the model still answered six from the top hit. That second observation matters because a revision filter can repair which evidence reaches the model while leaving a condition mismatch in the answer. [Source-only replay](runs/evidence.json) · [Revision-filter replay](runs/revision.json)

These observations are from one small local model and two source documents. Source-only replays use hand-selected evidence, and revision replays use a known revision as an input. The project is a controlled reproduction. For the candidate submission, explain the experiment you personally reran or the implementation decision you made in your own words.
