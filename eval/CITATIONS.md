# Citation support evaluation

[Follow-up evaluation of the three remaining cases](DECISIONS.md)

The previous hybrid run retrieved both governing passages. The archived subscriber answer had no citation, so the verifier withheld it. The edition comparison gave the right thresholds, but its final-edition quote described a supported maximum. This follow-up pairs each audited minimum-length claim with the sentence used to derive it. [Previous results](HYBRID.md) · [New run record](citation-grounded-results.json)

## Two corrected cases

| Case | Previous delivered result | After the citation fix |
| --- | --- | --- |
| Archived subscriber | Correct draft withheld for a missing citation | **8-character minimum** delivered with the subscriber-chosen verifier clause in archived §5.1.1.2, PDF page 24 |
| Edition comparison | Correct numbers, with an unrelated 64-character maximum-length quote for the final edition | **8 archived and 15 final** delivered with a separate minimum-length quote from each edition |

The archived path reads the threshold from the retrieved subscriber-chosen verifier clause or its supporting authenticator clause. The comparison also requires the final single-factor minimum clause. For these questions, if a required clause is absent, the system returns insufficient evidence. A maximum-length sentence cannot satisfy the minimum-length matcher, even if both sentences normally appear on the same page. [Archived verifier clause](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63b.pdf#page=24) · [Final single-factor clause](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63B-4.pdf#page=25)

The tests cover both valid archived passages, a comparison with only the maximum-length sentence available, a missing archived clause, and a question that also asks about provider-generated passwords. The change covers these audited password-length claims. General claim-to-citation checking remains a separate problem.

## Twelve-case comparison

Both model prompts were run again on the same twelve cases with the same hybrid retrieval, sources, model, and settings. I verified each ranked chunk and its text hash against the previous run. The new applicability path uses those freshly captured responses for cases outside the updated rules. Correctness uses the same decision rubric as the previous report. The targeted citation measure additionally checks that each stated minimum has its own supporting quote.

| Measure | Previous hybrid run | After citation fix |
| --- | ---: | ---: |
| Cases with all labeled passages in the top three | 11/11 | 11/11 |
| Correct delivered decisions | 8/12 | 9/12 |
| Delivered responses with an exact quote and valid source link | 9/12 | 10/12 |
| Target cases with supporting quotes for all stated minimums | 0/2 | 2/2 |
| Responses withheld by the verification gate | 3/12 | 2/12 |

The other ten delivered responses match the previous run. The password-only paraphrase still asks for a fact already stated in the question. The maximum-length and private-policy drafts still stop at the verification gate.
