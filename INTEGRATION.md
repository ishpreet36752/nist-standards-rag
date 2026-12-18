# Try and connect the document assistant

Start with the [public walkthrough](https://ishpreet36752.github.io/nist-standards-rag/). An airline wants to know if it can keep using an older rule. Switch between **We don’t know yet** and **Still waiting for approval** to see how knowing one fact changes the answer. Under **See the original answers and all 12 examples**, you can read what the assistant actually said and the passages it saw. These examples use saved answers, a past rule, and an imaginary airline.

To try a new question, run the assistant on your computer. If your team already has a document search tool, [Connect to an existing document system](#connect-to-an-existing-document-system) shows how to pass its results to the assistant and display the answer beside its source.

## Run live queries locally

From the repository root, with Python 3.11 or newer:

```sh
python -m pip install -r requirements.txt
python eval_suite.py --fetch-dgca  # optional, enables the historical aviation library
python demo_server.py
```

Open [the local demo](http://127.0.0.1:8000/). The live query form runs edition-scoped keyword retrieval over the real PDFs, applies the reviewed rules when they match, and verifies the exact source quotes. It works without an LLM. If a question is outside those rules, the model-free path returns `unsupported_question` with its retrieved passages. NIST works even if the DGCA snapshot is absent. The server reports enabled libraries at `GET /api/health`.

To use the evaluation’s hybrid search, install `requirements-hybrid.txt`, run `python hybrid_eval.py --fetch-models`, and add `--hybrid` when starting the demo. This uses the pinned embedding model and targets AVX2-capable x86-64 CPUs. To enable generation for questions outside the reviewed rules, start the local model server as described in the [project README](README.md) and pass `--model-endpoint http://127.0.0.1:8817/v1/chat/completions`. The API sends the question and retrieved passages to the configured endpoint only for that fallback. The published 12/12 result belongs to the fixed evaluation with hybrid search and model fallback. [Evaluation details](eval/DECISIONS.md)

## Call the API

Send `application/json` to `POST /api/answer`. Choose `nist` or `dgca` explicitly and send a question up to 2,000 characters. Fresh questions run through the live index. They do not look up the saved cases.

```python
import json
from urllib.request import Request, urlopen

payload = {
    "library": "nist",
    "question": "Under SP 800-63B-4, users can sign in with just a password. Is a 12-character minimum permitted?",
}
request = Request(
    "http://127.0.0.1:8000/api/answer",
    data=json.dumps(payload).encode(),
    headers={"Content-Type": "application/json"},
)
with urlopen(request, timeout=30) as response:
    result = json.load(response)
print(result["status"], result["answer"])
for citation in result["citations"]:
    print(citation["source"], citation["quote"])
```

| Response field | How to use it |
| --- | --- |
| `status` | Render the answer, ask the follow-up, or send the request for review. |
| `answer` | Show the released answer or follow-up. |
| `citations[]` | Show the precise `quote` with its `source`, `pdf_page`, document `revision`, `publication`, and passage `id`. |
| `evidence[]` | Inspect the ranked passages the answer path saw. Each entry includes text, source and revision metadata. |
| `origin`, `rule`, `facts` | Inspect how the answer was produced. `rule` and `facts` appear for reviewed rules. |
| `library`, `question`, `retrieval`, `errors` | Record the selected library, input, search mode, and any verification errors. |

A completed request returns HTTP `200` with one of these statuses:

- `answered` when the selected rule or checked draft supports a decision.
- `needs_clarification` when the rule is available and a deciding fact is missing. The aviation example asks for the operator’s approval record.
- `insufficient_evidence` when the necessary material is absent. This includes the private-policy example.
- `unsupported_question` when the local demo has no matching reviewed rule and model fallback is disabled.
- `verification_failed` when the fallback draft cannot pass the citation checks.

Invalid input returns `400`, an empty or oversized body returns `413`, and an unsupported content type returns `415`. A requested aviation library with no valid pinned PDF returns `503`. A failed configured model request returns `502`. These errors return an `error` string.

## Connect to an existing document system

1. **Reuse the evidence format.** Put a thin adapter in front of the existing search service. The current pipeline expects each ranked hit to carry `id`, `revision`, `publication`, `status`, `pdf_page`, `source`, `rank`, and `text`. Preserve the ID and canonical document link from the original system.
2. **Start with one rule and one decision.** Pilot a versioned requirement with a clear condition, such as the historical approval example. Pass the operator record or its status through an authorized workflow. Use the reviewed rule to issue a decision when the source and fact are both available. Otherwise surface the missing fact and governing clause to the reviewer.
3. **Keep review and provenance together.** Render answer status, exact quote, version, page, and input evidence. Verify that the quote exists in the retrieved revision and evaluate whether it supports the specific claim. The general checker in this repo verifies quote provenance. The reviewed rules pair their decisions with the clauses they read.
4. **Evaluate alongside the existing workflow.** Before changing user-facing results, compare decisions and quotes in a small pilot using the team’s own historical, conflicting-version, and missing-record cases. The local server is a reference endpoint. Host a pilot behind the team’s existing authentication and document access controls.

The starting points are [`DemoEngine`](demo_server.py) for the interface, [`decide_applicability`](applicability.py) for reviewed rules, and [`verify_candidate`](eval_suite.py) for citations. The clause rules in this repo are tied to the specific pinned editions and pages.

## Rebuild the public replay data

With the pinned aviation PDF in `data/`, run `python export_demo.py`. The exporter checks the text of the displayed passages against the saved evidence or the recorded passage hashes. The browser assets are in `docs/`.
