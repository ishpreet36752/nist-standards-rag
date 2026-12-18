"""Revision-scoped lexical, dense and cross-encoder retrieval."""

from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import re
from urllib.request import urlopen

import numpy as np

from experiment import ROOT, TOP_K, rank_chunks


MODEL_DIRECTORY = ROOT / ".runtime" / "hybrid-models"
MODEL_FILENAME = "model_quint8_avx2.onnx"
MODELS = {
    "embedding": ("sentence-transformers/all-MiniLM-L6-v2", "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"),
    "reranker": ("cross-encoder/ms-marco-MiniLM-L6-v2", "233902d25c440f23af6f7d6e94d2946bac0bee0a"),
}
STRATEGIES = ("scoped", "hybrid", "reranked", "terminology")
CANDIDATES_PER_SIGNAL = 20
RERANK_LIMIT = 16
RRF_CONSTANT = 60
NIST_EDITION = re.compile(r"\bSP\s*800\s*-\s*63B(?:\s*-\s*(\d+))?(?![\w-])", re.I)
LENGTH_QUERY = re.compile(r"\b(?:minimum|length|characters?|long enough)\b")
MINIMUM_QUERY = re.compile(r"\b(?:minimum|shortest|at least|long enough)\b")
MAXIMUM_QUERY = re.compile(r"\b(?:maximum|longest)\b")
SUBSCRIBER_CHOICE = re.compile(r"\b(?:user[- ]chosen|chosen by the user|subscriber[- ]chosen|chosen by the subscriber)\b")


def fetch_models(directory):
    for role, (repo, revision) in MODELS.items():
        target = directory / role
        target.mkdir(parents=True, exist_ok=True)
        for source in ("tokenizer.json", f"onnx/{MODEL_FILENAME}"):
            path = target / Path(source).name
            if not path.exists():
                url = f"https://huggingface.co/{repo}/resolve/{revision}/{source}"
                with urlopen(url, timeout=120) as response:
                    contents = response.read()
                temporary = path.with_suffix(".download")
                temporary.write_bytes(contents)
                temporary.replace(path)


def artifact_metadata(directory):
    import onnxruntime
    import tokenizers

    return {
        "models": {
            name: {"repo": repo, "revision": revision, "files": {
                file: sha256((directory / name / file).read_bytes()).hexdigest()
                for file in ("tokenizer.json", MODEL_FILENAME)
            }} for name, (repo, revision) in MODELS.items()
        },
        "onnxruntime": onnxruntime.__version__, "tokenizers": tokenizers.__version__,
        "candidate_limit_per_signal": CANDIDATES_PER_SIGNAL, "rerank_limit": RERANK_LIMIT,
        "rrf_constant": RRF_CONSTANT,
    }


class MiniLM:
    def __init__(self, directory, max_tokens):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=max_tokens)
        self.tokenizer.enable_padding(pad_id=self.tokenizer.token_to_id("[PAD]"))
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        self.session = ort.InferenceSession(str(directory / MODEL_FILENAME), options, providers=["CPUExecutionProvider"])
        self.input_names = {item.name for item in self.session.get_inputs()}

    def inference(self, samples):
        encoded = self.tokenizer.encode_batch(samples)
        fields = {
            "input_ids": [item.ids for item in encoded], "attention_mask": [item.attention_mask for item in encoded],
            "token_type_ids": [item.type_ids for item in encoded],
        }
        inputs = {name: np.asarray(fields[name], dtype=np.int64) for name in self.input_names}
        return self.session.run(None, inputs)[0], np.asarray(fields["attention_mask"], dtype=np.float32)

    def embeddings(self, texts):
        vectors = []
        for start in range(0, len(texts), 16):
            hidden, mask = self.inference(texts[start:start + 16])
            pooled = (hidden * mask[..., None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)
            vectors.append(pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12))
        return np.vstack(vectors)

    def relevance(self, query, texts):
        logits, _ = self.inference([(query, text) for text in texts])
        return logits.reshape(-1)


def revision_scopes(question, library):
    if library != "nist":
        return (None,)
    versions = NIST_EDITION.findall(question)
    if not versions:
        return (None,)
    if set(versions) - {"", "4"}:
        return ()
    return tuple(dict.fromkeys("current" if version == "4" else "archived" for version in versions))


def expand_query(question, revision):
    lower = question.casefold()
    if not LENGTH_QUERY.search(lower) or not re.search(r"\b(?:passwords?|passphrases?|memorized secrets?)\b", lower):
        return question
    aliases = []
    if revision == "archived":
        aliases.append("memorized secrets")
        if SUBSCRIBER_CHOICE.search(lower):
            aliases.append("subscriber-chosen memorized secrets")
    elif revision == "current":
        aliases.append("password verifiers password length")
        if re.search(r"\b(?:used (?:alone|by itself)|only thing|just a password|without a second factor)\b", lower):
            aliases.append("single-factor authentication")
        if re.search(r"\b(?:mfa|second factor)\b", lower):
            aliases.append("multi-factor authentication")
    return " ".join([question, *aliases])


def archived_length_projection(question, revision):
    lower = question.casefold()
    if (revision == "archived" and MINIMUM_QUERY.search(lower) and not MAXIMUM_QUERY.search(lower)
            and SUBSCRIBER_CHOICE.search(lower)):
        return "minimum length of a subscriber-chosen memorized secret"
    return None


def reciprocal_rank_fusion(*ranked_lists):
    scores = defaultdict(float)
    for ranked in ranked_lists:
        for rank, chunk_id in enumerate(ranked, start=1):
            scores[chunk_id] += 1 / (RRF_CONSTANT + rank)
    return sorted(scores.items(), key=lambda result: (-result[1], result[0]))


def balanced_evidence(groups, limit=TOP_K):
    # Give each requested edition its first slot before filling any remaining slots.
    first = [group[0] for group in groups if group]
    remaining = sorted((hit for group in groups for hit in group[1:]), key=lambda hit: (-hit["score"], hit["id"]))
    return [{**hit, "rank": rank} for rank, hit in enumerate((first + remaining)[:limit], start=1)]


@dataclass
class SearchIndex:
    records: dict
    embeddings: np.ndarray
    chunk_ids: list


class RevisionSearch:
    def __init__(self, directory=MODEL_DIRECTORY, strategies=STRATEGIES):
        self.strategies = strategies
        self.embedding_model = MiniLM(directory / "embedding", 256)
        self.reranker = MiniLM(directory / "reranker", 512) if "reranked" in strategies else None
        self.indices = {}
        self.cache = {}

    def evidence(self, question, library, chunks, lexical_index):
        key = library, question
        if key not in self.cache:
            self.cache[key] = self.rank_all(question, library, chunks, lexical_index)
        return self.cache[key]

    def rank_all(self, question, library, chunks, lexical_index):
        scopes = revision_scopes(question, library)
        if not scopes:
            return {strategy: [] for strategy in self.strategies}
        if library not in self.indices:
            records = {chunk.id: chunk.record() for chunk in chunks}
            self.indices[library] = SearchIndex(records, self.embedding_model.embeddings([chunk.text for chunk in chunks]), list(records))
        index = self.indices[library]
        groups = {strategy: [] for strategy in STRATEGIES}
        original_rank = rank_chunks(question, chunks, lexical_index)
        for edition in scopes:
            pool = {chunk_id for chunk_id, record in index.records.items()
                    if edition is None or record["revision"] == edition}
            query = expand_query(question, edition)
            lexical = original_rank if query == question else rank_chunks(query, chunks, lexical_index)
            lexical_ids = [hit["id"] for hit in lexical if hit["id"] in pool and hit["score"] > 0]
            vector_scores = index.embeddings @ self.embedding_model.embeddings([query])[0]
            dense = sorted(((chunk_id, float(score)) for chunk_id, score in zip(index.chunk_ids, vector_scores, strict=True)
                            if chunk_id in pool),
                           key=lambda item: (-item[1], item[0]))
            fused = reciprocal_rank_fusion(lexical_ids[:CANDIDATES_PER_SIGNAL],
                                           [chunk_id for chunk_id, _ in dense[:CANDIDATES_PER_SIGNAL]])
            groups["scoped"].append([hit for hit in original_rank if hit["id"] in pool and hit["score"] > 0])
            groups["hybrid"].append([{**index.records[chunk_id], "score": round(score, 8)} for chunk_id, score in fused])
            if self.reranker is not None:
                shortlist = [chunk_id for chunk_id, _ in fused[:RERANK_LIMIT]]
                logits = self.reranker.relevance(query, [index.records[chunk_id]["text"] for chunk_id in shortlist]) if shortlist else []
                reranked = sorted(zip(shortlist, logits, strict=True), key=lambda item: (-float(item[1]), item[0]))
                groups["reranked"].append([{**index.records[chunk_id], "score": round(float(score), 8)}
                                           for chunk_id, score in reranked])
            projection = archived_length_projection(question, edition)
            reordered = fused
            if projection and "terminology" in self.strategies:
                # Promote the best match in this edition's vocabulary. Fusion scores
                # still fill remaining slots after the leading chunk from each edition.
                scores = {hit["id"]: hit["score"] for hit in rank_chunks(projection, chunks, lexical_index)}
                reordered = sorted(fused, key=lambda item: (-scores[item[0]], -item[1], item[0]))
            groups["terminology"].append([{**index.records[chunk_id], "score": round(score, 8)}
                                          for chunk_id, score in reordered])
        return {strategy: balanced_evidence(groups[strategy]) for strategy in self.strategies}
