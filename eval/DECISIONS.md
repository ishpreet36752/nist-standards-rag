# Final response regression evaluation

The prior citation run left three decisions unresolved. This follow-up uses the same twelve questions, pinned PDFs, hybrid retrieval, three-chunk context, and model settings. It adds two narrowly scoped password-length decisions and a source request for private policy questions. [Previous citation evaluation](CITATIONS.md) · [Complete rerun](decision-results.json)

| Case | Previous result | Updated response |
| --- | --- | --- |
| Password-only paraphrase | Asked whether a second factor was used after the question had already supplied that fact | Rejects the proposed 12-character passphrase and cites the 15-character single-factor minimum. |
| Supported maximum | Withheld a draft that omitted a citation and lost the lower-bound qualifier | Explains that NIST recommends supporting a maximum password length of at least 64 characters and cites the exact capacity recommendation. |
| Private policy | Returned a generic verification failure | Reports insufficient evidence and asks for the relevant private-policy excerpt. It gives no rotation interval or source citation. |

The first two routes read the numeric value and its quote from the same retrieved sentence. The maximum-length route applies to a question about supported password length, and its source must contain the maximum recommendation. The private-policy route identifies a request about an existing private document while the search is restricted to public NIST material. Its fixed follow-up survives the abstention guard, which continues to suppress free-text model claims on an unsupported answer. [NIST §3.1.1.2, items 1 and 2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63B-4.pdf#page=25)

The tests include a password entered on a first screen, a supported-maximum question without its clause, an unrelated session maximum, a request to draft a policy, and a case where a private-policy source is already available. These are scoped regression cases. Their results describe this corpus and suite.

## Twelve-case comparison

Both model prompts were rerun for every case. Their outputs and ranked evidence matched the preceding run. The comparison below uses the delivered applicability response and the same decision rubric as the previous evaluation. For the private-policy case, a correct response requests the missing source without supplying an interval.

| Measure | Previous citation run | After these fixes |
| --- | ---: | ---: |
| Correct delivered decisions | 9/12 | **12/12** |
| Responses with a verified quote and valid source link | 10/12 | **11/12** |
| Responses withheld by the verification gate | 2/12 | **0/12** |
| Cases with all labeled passages in the top three | 11/11 | 11/11 |

The other nine delivered responses match the previous run. Eleven cases have a citable source. The private-policy case asks for the missing document. All 42 unit tests passed.
