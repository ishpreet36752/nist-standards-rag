"""Compare the baseline, citation checks, and clause applicability on fixed evidence."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.request import urlopen

import pymupdf
import sklearn

from applicability import decide_applicability
from experiment import (
    OVERLAP_WORDS, PUBLICATIONS, ROOT, SYSTEM_PROMPT, TOP_K, WINDOW_WORDS,
    Publication, build_index, load_corpus, model_input, rank_chunks, run_model,
)


DGCA_URL = (
    "https://www.dgca.gov.in/digigov-portal/Upload?"
    "attachId=L9H5swpjrIPPIVu9QR7XQg%3D%3D&flag=iframeAttachView"
)
DGCA_SHA256 = "a1cc099abe34830752b360f50573fcfafed52cacb27c33ee70363fe26f35a384"
DGCA = Publication(
    "dgca-rev2", "DGCA CAR Section 7 Series J Part III Issue III Revision 2",
    "historical snapshot dated 26 March 2024", "dgca-fdtl-issue-iii-rev-2.pdf", DGCA_URL, DGCA_URL,
)
LIBRARIES = {"nist": PUBLICATIONS, "dgca": (DGCA,)}
FIXTURE = ROOT / "eval" / "cases.json"
MAX_TOKENS = 256
STATUSES = ["answered", "needs_clarification", "insufficient_evidence"]
NIST_DOCUMENT = re.compile(r"\bSP\s*800\s*-\s*63B(?:\s*-\s*4)?(?![\w-])", re.I)
INLINE_ID = re.compile(r"\[([a-z][a-z0-9-]*)\]")

CHECKED_PROMPT = (
    "Use only the supplied evidence and the publication named in the question. "
    "Select the briefest exact quotes that establish the rule and its conditions. Copy each quote "
    "word for word, including numbers, and cite its supplied chunk_id. "
    "Apply the rule to the exact facts in the question. Keep requirements, permissions, minimums, "
    "and maximums distinct. Give a direct answer in up to three sentences. "
    "Use answered when the evidence and facts support a decision. Use needs_clarification when "
    "the rule is available but a deciding fact is missing. Cite that rule and ask for the fact. "
    "Use insufficient_evidence and an empty citations list if the supplied material lacks the rule."
)
RESPONSE_FORMAT = {
    "type": "json_schema",
    "json_schema": {"name": "grounded_answer", "strict": True, "schema": {
        "type": "object",
        "properties": {
            "citations": {"type": "array", "maxItems": 3, "items": {
                "type": "object", "properties": {"chunk_id": {"type": "string"}, "quote": {"type": "string"}},
                "required": ["chunk_id", "quote"], "additionalProperties": False,
            }},
            "status": {"type": "string", "enum": STATUSES},
            "answer": {"type": "string"},
        },
        "required": ["citations", "status", "answer"], "additionalProperties": False,
    }},
}


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def requested_nist_editions(question):
    return {
        "current" if re.sub(r"\s", "", match).endswith("-4") else "archived"
        for match in NIST_DOCUMENT.findall(question)
    }


def citation_target(hit):
    return {key: hit[key] for key in ("id", "revision", "publication", "pdf_page", "source")}


def baseline_citations(answer, evidence, question):
    allowed_editions = requested_nist_editions(question)
    cited_ids = set(INLINE_ID.findall(answer))
    return [citation_target(hit) for hit in evidence if hit["id"] in cited_ids
            and (not allowed_editions or hit["revision"] in allowed_editions)]


def verify_answer(raw, finish_reason, evidence, question):
    try:
        candidate = json.loads(raw)
    except (TypeError, ValueError):
        candidate = None
    errors = [] if finish_reason == "stop" else [f"incomplete_generation:{finish_reason}"]
    return verify_candidate(candidate, evidence, question, errors)


def verify_candidate(candidate, evidence, question, errors=None):
    errors = [] if errors is None else list(errors)
    citations = []
    hits = {hit["id"]: hit for hit in evidence}
    editions = requested_nist_editions(question)
    if not isinstance(candidate, dict) or set(candidate) != {"status", "answer", "citations"}:
        errors.append("invalid_answer_shape")
    else:
        status, answer, submitted = candidate["status"], candidate["answer"], candidate["citations"]
        if status not in STATUSES or not isinstance(answer, str) or not answer.strip():
            errors.append("invalid_status_or_answer")
        if not isinstance(submitted, list) or len(submitted) > 3:
            errors.append("invalid_citations_shape")
        else:
            if status in ("answered", "needs_clarification") and not submitted:
                errors.append("missing_citation")
            if status == "insufficient_evidence" and submitted:
                errors.append("citations_on_abstention")
            for item in submitted:
                if not isinstance(item, dict) or set(item) != {"chunk_id", "quote"} or not all(
                    isinstance(value, str) and value.strip() for value in item.values()
                ):
                    errors.append("malformed_citation")
                    continue
                chunk_id, quote = item["chunk_id"], item["quote"]
                hit = hits.get(chunk_id)
                if hit is None:
                    errors.append(f"chunk_not_in_context:{chunk_id}")
                elif editions and hit["revision"] not in editions:
                    errors.append(f"edition_out_of_scope:{chunk_id}")
                elif " ".join(quote.split()) not in " ".join(hit["text"].split()):
                    errors.append(f"quote_mismatch:{chunk_id}")
                else:
                    citations.append({**citation_target(hit), "quote": quote})

    if errors:
        return {"status": "verification_failed", "answer": "The generated answer could not be verified against the retrieved passages.",
                "citations": [], "errors": errors, "candidate": candidate}
    if candidate["status"] == "insufficient_evidence":
        answer = "The supplied documents do not establish an answer to this question."
    else:
        answer = candidate["answer"]
    return {"status": candidate["status"], "answer": answer, "citations": citations, "errors": [], "candidate": candidate}


def applicability_answer(question, library, evidence, checked):
    decision = decide_applicability(question, library, evidence, requested_nist_editions(question))
    if decision is None:
        result = checked
        trace = {"origin": "citation_checked"}
    else:
        candidate = {"status": decision.status, "answer": decision.answer, "citations": decision.citations}
        result = verify_candidate(candidate, evidence, question)
        if result["status"] == "insufficient_evidence" and decision.follow_up:
            result["answer"] += " " + decision.follow_up
        trace = {"origin": "audited_rule", "rule": decision.rule, "facts": decision.facts}
    return {**{key: result[key] for key in ("status", "answer", "citations", "errors")}, **trace}


def read_fixture():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def dgca_file(fetch=False):
    path = ROOT / "data" / DGCA.filename
    if fetch and not path.exists():
        with urlopen(DGCA_URL, timeout=60) as response:
            contents = response.read()
        if sha256(contents).hexdigest() != DGCA_SHA256:
            raise ValueError("DGCA download differs from the pinned historical PDF")
        temporary = path.with_suffix(".download")
        temporary.write_bytes(contents)
        temporary.replace(path)
    if not path.is_file() or sha256(path.read_bytes()).hexdigest() != DGCA_SHA256:
        raise ValueError(f"Pinned DGCA PDF missing or mismatched at {path}. Use --fetch-dgca to download a missing file.")
    return path


def supporting_chunks(span, evidence):
    return [hit["id"] for hit in evidence
            if hit["revision"] == span["revision"] and hit["pdf_page"] in span["pages"]
            and any(anchor in hit["text"] for anchor in span["anchors"])]


def run_suite(args, *, select_evidence=None, retrieval_method=None):
    fixture = read_fixture()
    method = {
        "model": args.model, "temperature": 0, "seed": 42, "max_tokens": MAX_TOKENS,
        "top_k": TOP_K, "window_words": WINDOW_WORDS, "overlap_words": OVERLAP_WORDS,
        "pymupdf": pymupdf.VersionBind, "scikit_learn": sklearn.__version__,
        "baseline_system_prompt": SYSTEM_PROMPT, "checked_system_prompt": CHECKED_PROMPT,
        "checked_response_format": RESPONSE_FORMAT, "fixture_sha256": digest(FIXTURE.read_text(encoding="utf-8")),
        "retrieve_only": args.retrieve_only,
    }
    if retrieval_method is not None:
        method["retrieval_strategy"] = retrieval_method
    replay = None
    if args.replay_model_arms:
        replay = json.loads(args.replay_model_arms.read_text(encoding="utf-8"))
        if any(replay["method"].get(key) != value for key, value in method.items()):
            raise ValueError("Model replay settings or fixture differ from this evaluation")
        if len(replay["runs"]) != len(fixture["cases"]):
            raise ValueError("Model replay must contain all cases")
    corpora, runs = {}, []
    for row, case in enumerate(fixture["cases"]):
        library = case["library"]
        if library not in corpora:
            if library == "dgca":
                dgca_file()
            chunks, pages, manifest = load_corpus(LIBRARIES[library])
            corpora[library] = (chunks, pages, build_index(chunks), manifest)
        chunks, pages, index, _ = corpora[library]
        if select_evidence is None:
            ranked = rank_chunks(case["question"], chunks, index)
            evidence = [hit for hit in ranked if hit["score"] > 0][:TOP_K]
        else:
            evidence = select_evidence(case["question"], library, chunks, index)
        span_hits = {}
        for name in case["spans"]:
            span = fixture["spans"][name]
            if not any(anchor in pages[span["revision"], page]
                       for page in span["pages"] for anchor in span["anchors"]):
                raise ValueError(f"Gold anchor for {name} missing from the pinned PDF")
            span_hits[name] = supporting_chunks(span, evidence)
        base_input = model_input(case["question"], evidence, SYSTEM_PROMPT)
        checked_input = model_input(case["question"], evidence, CHECKED_PROMPT)
        run = {"id": case["id"], "library": library, "question": case["question"],
               "retrieval": [{**citation_target(hit), "rank": hit["rank"], "score": hit["score"],
                              "text_sha256": digest(hit["text"])} for hit in evidence],
               "user_prompt_sha256": digest(base_input[1]["content"]), "supporting_chunks": span_hits}
        if not args.retrieve_only:
            if replay is None:
                baseline = run_model(args.endpoint, args.model, base_input, max_tokens=MAX_TOKENS)
                checked = run_model(args.endpoint, args.model, checked_input, max_tokens=MAX_TOKENS,
                                    response_format=RESPONSE_FORMAT)
            else:
                saved = replay["runs"][row]
                if any(saved.get(key) != value for key, value in run.items()):
                    raise ValueError(f"Model replay context differs for {case['id']}")
                baseline = saved["baseline"]
                checked = {**saved["checked"], "answer": saved["checked"]["raw"]}
            run["baseline"] = {
                "answer": baseline["answer"], "finish_reason": baseline["finish_reason"],
                "model_reported": baseline["model_reported"],
                "citations": baseline_citations(baseline["answer"], evidence, case["question"]),
            }
            run["checked"] = {
                **verify_answer(checked["answer"], checked["finish_reason"], evidence, case["question"]),
                "raw": checked["answer"], "finish_reason": checked["finish_reason"],
                "model_reported": checked["model_reported"],
            }
            run["applicability"] = applicability_answer(case["question"], library, evidence, run["checked"])
        runs.append(run)
        hits = sum(bool(ids) for ids in span_hits.values())
        print(f"{case['id']}: evidence {hits}/{len(span_hits)}"
              + (f", applicability {run['applicability']['status']}" if not args.retrieve_only else ""), flush=True)
    answerable = [r for r in runs if r["supporting_chunks"]]
    summary = {"cases": len(runs), "cases_with_reference_spans": len(answerable),
               "all_reference_spans_retrieved": sum(all(r["supporting_chunks"].values()) for r in answerable)}
    if not args.retrieve_only:
        summary.update({
            "baseline_with_valid_chunk_pointer": sum(bool(r["baseline"]["citations"]) for r in runs),
            "checked_with_verified_quote": sum(bool(r["checked"]["citations"]) for r in runs),
            "checked_blocked": sum(r["checked"]["status"] == "verification_failed" for r in runs),
            "applicability_with_verified_quote": sum(bool(r["applicability"]["citations"]) for r in runs),
            "applicability_blocked": sum(r["applicability"]["status"] == "verification_failed" for r in runs),
            "audited_rule_cases": sum(r["applicability"]["origin"] == "audited_rule" for r in runs),
        })
    publications = {library: corpus[3] for library, corpus in corpora.items()}
    if replay and replay["publications"] != publications:
        raise ValueError("Model replay used different publication snapshots")
    return {"method": {**method, "applicability": "Audited clause and scenario fact; citation-checked fallback"},
            "publications": publications, "summary": summary, "runs": runs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch-dgca", action="store_true", help="download and verify the official DGCA source, then exit")
    parser.add_argument("--retrieve-only", action="store_true")
    parser.add_argument("--model", default="qwen2.5-1.5b-instruct-q4_k_m")
    parser.add_argument("--endpoint", default="http://127.0.0.1:8817/v1/chat/completions")
    parser.add_argument("--replay-model-arms", type=Path, help="reuse a verified baseline and checked run on identical evidence")
    parser.add_argument("--output", type=Path, default=ROOT / "eval" / "applicability-results.json")
    args = parser.parse_args()
    if args.retrieve_only and args.replay_model_arms:
        parser.error("--replay-model-arms requires generation results")
    if args.fetch_dgca:
        print(dgca_file(fetch=True))
        return
    report = run_suite(args)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(args.output.suffix + ".tmp")
    temporary.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(args.output)
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    main()
