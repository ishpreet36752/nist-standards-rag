"""Run the NIST retrieval experiment and save the exact model inputs and outputs."""

import argparse
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import Request, urlopen

import pymupdf
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer


ROOT = Path(__file__).resolve().parent
WINDOW_WORDS = 130
OVERLAP_WORDS = 24
TOP_K = 3
SYSTEM_PROMPT = (
    "You are a document research assistant. Answer the question using only the evidence below. "
    "Use the requested publication if it is named. If the evidence cannot answer the question, "
    "say what is missing. Cite supporting evidence using the chunk ID in square brackets. "
    "Keep the answer to three sentences or fewer."
)
QUOTE_FIRST_PROMPT = (
    "Use only the evidence from the requested publication. First quote the sentence or sentences "
    "that govern the question and put the chunk ID after the quote in square brackets. "
    "Then answer the question in a separate sentence. Apply any condition in the quoted text to "
    "the situation described in the question. If no passage supports the answer, say what is missing."
)


@dataclass(frozen=True)
class Publication:
    key: str
    title: str
    status: str
    filename: str
    pdf_url: str
    catalogue_url: str


PUBLICATIONS = (
    Publication(
        "archived", "NIST SP 800-63B", "withdrawn 2025-08-01",
        "nist-800-63b-archived.pdf",
        "https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63b.pdf",
        "https://csrc.nist.gov/pubs/sp/800/63/b/upd2/final",
    ),
    Publication(
        "current", "NIST SP 800-63B-4", "final July 2025",
        "nist-800-63b-4.pdf",
        "https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63b-4.pdf",
        "https://csrc.nist.gov/pubs/sp/800/63/B/4/final",
    ),
)


@dataclass(frozen=True)
class Case:
    question: str
    revision: str
    pdf_page: int
    section: str
    start: str
    end: str


ARCHIVED_RULE = {
    "revision": "archived", "pdf_page": 24, "section": "5.1.1.2",
    "start": "Verifiers SHALL require subscriber-chosen memorized secrets",
    "end": "Verifiers SHOULD permit",
}
CURRENT_RULE = {
    "revision": "current", "pdf_page": 25, "section": "3.1.1.2",
    "start": "Verifiers and CSPs SHALL require passwords that are used as a single-factor",
    "end": "2. Verifiers and CSPs SHOULD permit",
}
CASES = {
    "historical": Case(
        "Under the archived SP 800-63B, what was the minimum length for a password chosen by the user?",
        **ARCHIVED_RULE,
    ),
    "optional-mfa": Case(
        "Under SP 800-63B-4, users can enable MFA, but they can still sign in with just a password. "
        "Can we set the password minimum to eight characters?",
        **CURRENT_RULE,
    ),
    "direct-single-factor": Case(
        "Under NIST SP 800-63B-4, what is the minimum length of a password used as a single-factor authentication mechanism?",
        **CURRENT_RULE,
    ),
}
DEFAULT_CASES = ("historical", "optional-mfa")


@dataclass(frozen=True)
class Chunk:
    id: str
    publication: Publication
    pdf_page: int
    first_word: int
    text: str

    def record(self):
        return {
            "id": self.id, "publication": self.publication.title,
            "revision": self.publication.key, "status": self.publication.status,
            "pdf_page": self.pdf_page, "first_word": self.first_word,
            "source": f"{self.publication.pdf_url}#page={self.pdf_page}",
            "text": self.text,
        }


def load_corpus(publications=PUBLICATIONS):
    chunks, pages, manifest = [], {}, []
    for publication in publications:
        path = ROOT / "data" / publication.filename
        count_before = len(chunks)
        with pymupdf.open(path) as document:
            for number, page in enumerate(document, start=1):
                words = page.get_text().split()
                pages[publication.key, number] = " ".join(words)
                for offset in range(0, len(words), WINDOW_WORDS - OVERLAP_WORDS):
                    chunks.append(Chunk(
                        f"{publication.key}-p{number:03d}-w{offset:03d}",
                        publication, number, offset, " ".join(words[offset:offset + WINDOW_WORDS]),
                    ))
                    if offset + WINDOW_WORDS >= len(words):
                        break
            manifest.append({
                **asdict(publication), "pages": len(document), "chunks": len(chunks) - count_before,
                "sha256": sha256(path.read_bytes()).hexdigest(),
            })
    return chunks, pages, manifest


def build_index(chunks):
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
    matrix = vectorizer.fit_transform(chunk.text for chunk in chunks)
    return vectorizer, matrix


def rank_chunks(question, chunks, index):
    vectorizer, matrix = index
    scores = (matrix @ vectorizer.transform([question]).T).toarray().ravel()
    order = sorted(range(len(chunks)), key=lambda i: (-scores[i], chunks[i].id))
    return [
        {**chunks[i].record(), "rank": rank, "score": round(float(scores[i]), 8)}
        for rank, i in enumerate(order, start=1)
    ]


def model_input(question, evidence, system_prompt):
    passages = "\n\n".join(
        f"[{c['id']}] {c['publication']} | {c['status']} | PDF page {c['pdf_page']}\n{c['text']}"
        for c in evidence
    )
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Question: {question}\n\nEvidence:\n{passages}"},
    ]


def run_model(endpoint, model, messages, *, max_tokens=160, response_format=None):
    payload = {
        "model": model, "messages": messages, "temperature": 0,
        "seed": 42, "max_tokens": max_tokens, "stream": False,
    }
    if response_format is not None:
        payload["response_format"] = response_format
    request = Request(endpoint, json.dumps(payload).encode(), {"Content-Type": "application/json"})
    with urlopen(request, timeout=180) as response:
        result = json.load(response)
    choice = result["choices"][0]
    return {
        "answer": choice["message"]["content"], "finish_reason": choice["finish_reason"],
        "model_reported": result.get("model"), "request": payload,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("baseline", "revision", "evidence"), default="baseline")
    parser.add_argument("--case", choices=tuple(CASES), action="append")
    parser.add_argument("--prompt", choices=("standard", "quote-first"), default="standard")
    parser.add_argument("--top-k", type=int, default=TOP_K)
    parser.add_argument("--model", default="qwen2.5-1.5b-instruct-q4_k_m")
    parser.add_argument("--endpoint", default="http://127.0.0.1:8817/v1/chat/completions")
    parser.add_argument("--retrieve-only", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.top_k < 1:
        parser.error("--top-k must be at least 1")

    chunks, pages, manifest = load_corpus()
    index = build_index(chunks)
    runs = []
    for name in args.case or DEFAULT_CASES:
        case = CASES[name]
        page_text = pages[case.revision, case.pdf_page]
        start = page_text.index(case.start)
        rule = page_text[start:page_text.index(case.end, start)].strip()
        candidates = rank_chunks(case.question, chunks, index)
        source_page_ranks = [
            hit["rank"] for hit in candidates
            if hit["revision"] == case.revision and hit["pdf_page"] == case.pdf_page
        ]
        complete_rule_ranks = [
            hit["rank"] for hit in candidates
            if hit["revision"] == case.revision and rule in hit["text"]
        ]
        if args.mode == "evidence":
            publication = next(p for p in PUBLICATIONS if p.key == case.revision)
            evidence = [Chunk(
                f"{case.revision}-p{case.pdf_page:03d}-section-{case.section}",
                publication, case.pdf_page, len(page_text[:start].split()), rule,
            ).record()]
        else:
            hits = candidates if args.mode == "baseline" else [
                hit for hit in candidates if hit["revision"] == case.revision
            ]
            evidence = [hit for hit in hits if hit["score"] > 0][:args.top_k]
        prompt = SYSTEM_PROMPT if args.prompt == "standard" else QUOTE_FIRST_PROMPT
        messages = model_input(case.question, evidence, prompt)
        run = {
            "case": name, "question": case.question,
            "expected_source": {
                "revision": case.revision, "section": case.section, "pdf_page": case.pdf_page,
                "reference_excerpt": rule, "page_ranks_before_scoping": source_page_ranks,
                "complete_rule_ranks_before_scoping": complete_rule_ranks,
            },
            "first_ten_unscoped_matches": candidates[:10], "evidence_sent": evidence,
            "messages": messages,
        }
        if not args.retrieve_only:
            run.update(run_model(args.endpoint, args.model, messages))
        runs.append(run)

    record = {
        "mode": args.mode, "prompt": args.prompt, "retrieve_only": args.retrieve_only,
        "settings": {
            "retrieval": "cosine on word unigram/bigram TF-IDF, default tokenization, sublinear TF",
            "window_words": WINDOW_WORDS, "overlap_words": OVERLAP_WORDS, "top_k": args.top_k,
            "pymupdf": pymupdf.VersionBind, "scikit_learn": sklearn.__version__,
        },
        "publications": manifest, "runs": runs,
    }
    suffix = "-quote-first" if args.prompt == "quote-first" else ""
    if args.top_k != TOP_K:
        suffix += f"-top-{args.top_k}"
    if args.retrieve_only:
        suffix += "-retrieval"
    output = args.output or ROOT / "runs" / f"{args.mode}{suffix}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(output)
    for run in runs:
        print(run["case"], [chunk["id"] for chunk in run["evidence_sent"]])
        if "answer" in run:
            print(run["answer"])


if __name__ == "__main__":
    main()
