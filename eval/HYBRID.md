# Revision-aware retrieval evaluation

[Follow-up citation support evaluation](CITATIONS.md)

The experiment reuses the twelve questions, document snapshots, three-chunk context budget, and labels from the [applicability evaluation](APPLICABILITY.md). It measures whether every labeled supporting passage reaches the model. Eleven cases have reference passages. The fictional private-policy question has no source in this corpus. [Complete retrieval traces](hybrid-retrieval-results.json)

## Retrieval comparison

| Search strategy | All required passages in top 3 | Archived subscriber | Revision comparison |
| --- | ---: | ---: | ---: |
| Original TF-IDF | 7/11 | 0/1 | 0/2 |
| Revision-scoped TF-IDF | 8/11 | 1/1 | 0/2 |
| Revision-scoped hybrid search | 10/11 | 1/1 | 1/2 |
| Hybrid with a generic cross-encoder rerank | 6/11 | 1/1 | 0/2 |
| Hybrid with archived terminology reranking | **11/11** | **1/1** | **2/2** |

The hybrid path fuses TF-IDF ranks with dense MiniLM ranks using reciprocal rank fusion. Named NIST editions are searched separately. The comparison reserves one slot for each requested edition and then fills the remaining slot from the allowed candidates. An explicit request for an unavailable edition yields an empty set. The generic cross-encoder reranked the first sixteen fused candidates within each edition. It demoted the governing chunk for optional MFA, mandatory MFA, the password-only paraphrase, and the unknown login path out of the top three, so the selected run uses the terminology approach. [Embedding model](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41) · [Cross-encoder](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2/tree/233902d25c440f23af6f7d6e94d2946bac0bee0a)

The archived revision describes passwords as memorized secrets. A noisy full comparison query favored an archived appendix about randomly chosen secrets. For a subscriber-chosen minimum-length query, I reranked the existing archive candidates using only that concept in the archive's vocabulary. The projection uses neither a fixed page nor the expected answer. The archived subscriber clause rose to rank one for both targeted cases. In the comparison, the final single-factor clause took the second slot. [NIST revision change log](https://pages.nist.gov/800-63-4/sp800-63b.html) · [Archived verifier rule, PDF page 24](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63b.pdf#page=24) · [Final rule, PDF page 25](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63B-4.pdf#page=25)

The other recovered passages were for the password-only paraphrase and the unknown login path. The query projection was developed after inspecting misses in this same suite, so the figures describe these regression cases. The traces preserve the model revisions, asset hashes, ranked evidence, and reference span matches.

## End-to-end answer comparison

I reran both model prompts and the same applicability rules on the selected retrieval for all twelve cases. The table compares the delivered applicability response in this run with the prior applicability run. I reviewed decisions against the original rubric separately from the mechanical citation checks. [New answer runs](hybrid-answer-results.json) · [Previous answer runs](applicability-results.json)

| Measure | Previous retrieval | Hybrid with terminology reranking |
| --- | ---: | ---: |
| Cases with all labeled passages in top 3 | 7/11 | 11/11 |
| Fully correct delivered decisions | 6/12 | 8/12 |
| Delivered responses with an exact quote and valid source link | 6/12 | 9/12 |
| Responses withheld by the verification gate | 4/12 | 3/12 |

- **Archived subscriber.** The governing clause reached rank one, and both model prompts produced the correct eight-character minimum. The checked draft omitted its citation, so the gate still withheld the final answer.
- **Revision comparison.** The answer now correctly gives eight for the archive and fifteen for the final version. The archived quote supports eight. The final quote came from the right chunk, but refers to the supported maximum of 64. The exact-quote validator accepted it because it checks that the quoted text exists in the cited chunk. Claim-level citation support remains unresolved.
- **Login path unknown.** The new context contains both conditions, so the applicability path asks about password-only access and gives the two thresholds conditionally.
- **Password-only paraphrase.** The correct passage now arrives first, but the applicability path still asks about a condition already supplied in the question. It provides the two thresholds instead of directly rejecting twelve for the stated path.
- **Maximum length and private policy.** The gate still withholds the maximum-length draft for a missing citation and the private-policy draft for truncated JSON. The private policy remains outside the corpus.

The optional-MFA and both historical DGCA approval decisions from the previous evaluation still pass. This rerun isolates search improvements using the same answer pipeline and leaves the quote omission, wrong supporting quote, and paraphrase handling visible.
