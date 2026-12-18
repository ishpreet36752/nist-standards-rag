# NIST standards retrieval experiment

The prototype answers a narrow question for an engineer reviewing an authentication requirement. Which revision applies, and which passage supports the answer? The corpus contains two official snapshots of NIST SP 800-63B. The two questions cover a withdrawn revision and a final revision with a conditional requirement.

[Try the public demo](https://ishpreet36752.github.io/nist-standards-rag/) · [Run and integrate the local API](INTEGRATION.md) · [Candidate write-up](ASSIGNMENT.md) · [Download the PDF](ASSIGNMENT.pdf)

## Experiment plan

1. **Freeze the sources.** Keep the official PDFs and record their SHA-256 hashes, revision status, and physical PDF page numbers. Search the complete documents.
2. **Run both questions on one baseline.** Split extracted text into page-local windows of 130 words with 24 words of overlap. Rank the combined corpus with word and bigram TF-IDF and send the top three passages to the same local model. Record the ranked passages, exact prompt, and verbatim response.
3. **Trace the evidence.** Read the publication and then locate the equivalent text in the index and in the prompt. Compare the model's response to the source. A nearby clause can support the answer independently of the primary reference clause, so read the chunks themselves as well as their ranks.
4. **Replay one change at a time.** For the weaker case, substitute the hand-verified clause while holding the question, prompt template, model, and decoding settings fixed. If the trace points to search scope, try restricting the same ranking to the expressly requested revision. Rerun both questions after changing the scope.

The revision replay uses the known revision for each case as experiment input. It tests the effect of search scope under a correctly resolved revision. A user-facing product would need to resolve that scope or ask for it. An empty or out-of-scope search should remain visible to the reviewer.

Read [the experiment findings](FINDINGS.md) for the exact responses and diagnosis, and [the aviation context](AVIATION.md) for the DGCA example and its connection to Polaris.

## Run it locally

Use Python with `requirements.txt` and a llama.cpp OpenAI-compatible server bound to localhost. The saved runs use build `b13435` and Qwen2.5-1.5B-Instruct Q4_K_M. The exact model SHA-256 is `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`. [Runtime release](https://github.com/ggml-org/llama.cpp/releases/tag/b13435) · [Pinned model files](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/tree/91cad51170dc346986eccefdc2dd33a9da36ead9)

```text
python -m pip install -r requirements.txt
llama-server -m <path-to-qwen-gguf> --alias qwen2.5-1.5b-instruct-q4_k_m --host 127.0.0.1 --port 8817 -c 2048 -ngl 0
```

From this directory, in a second terminal:

```text
python experiment.py
python experiment.py --case direct-single-factor --output runs/baseline-direct.json
python experiment.py --mode evidence --case historical
python experiment.py --mode evidence --case optional-mfa --output runs/evidence-current.json
python experiment.py --mode revision
python experiment.py --top-k 1 --case historical --case optional-mfa --case direct-single-factor
python experiment.py --prompt quote-first
python experiment.py --mode revision --prompt quote-first
```

`--retrieve-only` saves the same ranked evidence and prompts without calling a model. Results go to `runs/`. Set `--output` to a different file to preserve a prior run. Page numbers in the logs are one-based PDF page positions, which can differ from printed page numbers.

## Twelve case evaluation

The [case fixtures](eval/cases.json) include the original questions, version and login-path comparisons, an out-of-corpus private policy, and two historical DGCA approval scenarios. The evaluator searches the same NIST index for the ten NIST cases and an isolated, pinned DGCA revision for the two aviation cases. Each baseline and checked pair receives the same three ranked chunks. The reference labels and evidence spans are used for scoring and stay outside the model prompt.

Start the same local llama.cpp server described above, then run:

```text
python eval_suite.py --fetch-dgca
python -m unittest discover -s tests -v
python eval_suite.py --output .runtime/local-eval-results.json
```

`--fetch-dgca` downloads the official PDF and checks its SHA-256. You can also save the [official snapshot](https://www.dgca.gov.in/digigov-portal/Upload?attachId=L9H5swpjrIPPIVu9QR7XQg%3D%3D&flag=iframeAttachView) to `data/dgca-fdtl-issue-iii-rev-2.pdf` and let the evaluator check it. The two DGCA questions are historical reading exercises about the named revision. Run with `--retrieve-only` and a separate output path to inspect evidence coverage without the model. Results retain the ranked chunk IDs, source pages, hashes, and both model outputs.

The checked path validates quote text and the explicitly requested edition. The applicability path adds audited logic for NIST password lengths and the historical DGCA scheme-approval transition. A request for an existing private policy in the public NIST library yields a request for the relevant excerpt. Other questions use the checked answer. [Three-way comparison](eval/APPLICABILITY.md) · [Original two-arm results](eval/RESULTS.md)

By default, `eval_suite.py` runs all three paths. `--replay-model-arms <run-file>` can combine a separately captured baseline and checked run with the applicability path after verifying the fixture, settings, ranked evidence, and publication hashes.

## Revision-aware retrieval comparison

The hybrid experiment keeps the twelve cases, three-chunk budget, answer prompts, and applicability rules fixed. It compares the original TF-IDF search, edition-scoped TF-IDF, scoped TF-IDF plus dense MiniLM retrieval with reciprocal rank fusion, cross-encoder reranking, and terminology reranking for archived subscriber-chosen minimum-length questions. For a named edition comparison, each requested edition gets a context slot before the remaining slot is filled.

On an x86-64 CPU with AVX2, install the optional retrieval dependencies and fetch the pinned ONNX models. The first run embeds the corpus locally. Run the final command with the same llama.cpp server used above.

```text
python -m pip install -r requirements-hybrid.txt
python eval_suite.py --fetch-dgca
python hybrid_eval.py --fetch-models
python hybrid_eval.py --compare-retrieval --output .runtime/local-hybrid-retrieval.json
python hybrid_eval.py --variant terminology --output .runtime/local-hybrid-answers.json
```

[Retrieval results and end-to-end comparison](eval/HYBRID.md) · [Citation support evaluation](eval/CITATIONS.md) · [Latest response evaluation](eval/DECISIONS.md) · [Embedding model](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41) · [Cross-encoder](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2/tree/233902d25c440f23af6f7d6e94d2946bac0bee0a)

`hybrid_eval.py --replay-model-arms <run-file> --output <path>` reruns retrieval and the applicability path against previously captured model responses. It checks retrieval-model hashes, the fixture, generation settings, the ranked evidence, and the source snapshots before reusing those responses.

## Sources

- Archived NIST SP 800-63B, §5.1.1.1 and §5.1.1.2, PDF page 24. [Publication record](https://csrc.nist.gov/pubs/sp/800/63/b/upd2/final) · [Source page](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63b.pdf#page=24)
- Final NIST SP 800-63B-4, §3.1.1.2, PDF page 25. [Publication record](https://csrc.nist.gov/pubs/sp/800/63/B/4/final) · [Source page](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63b-4.pdf#page=25)
