"""Run a local RAG demo and JSON API against the public NIST and DGCA snapshots."""

import argparse
import json
from urllib.error import URLError
from wsgiref.simple_server import make_server

from eval_suite import (
    CHECKED_PROMPT, LIBRARIES, MAX_TOKENS, RESPONSE_FORMAT, applicability_answer,
    dgca_file, verify_answer,
)
from experiment import ROOT, TOP_K, build_index, load_corpus, model_input, rank_chunks, run_model
from hybrid_search import (
    RevisionSearch, archived_length_projection, balanced_evidence, expand_query, revision_scopes,
)


DEMO_FILES = {
    '/': ('index.html', 'text/html; charset=utf-8'),
    '/index.html': ('index.html', 'text/html; charset=utf-8'),
    '/styles.css': ('styles.css', 'text/css; charset=utf-8'),
    '/demo.js': ('demo.js', 'text/javascript; charset=utf-8'),
    '/cases.json': ('cases.json', 'application/json; charset=utf-8'),
}
MAX_BODY = 16_384
MAX_QUESTION = 2_000


class DemoEngine:
    """Reuse retrieval, applicability and citation checks without the evaluation fixtures."""

    def __init__(self, *, hybrid=False, model_endpoint=None, model='qwen2.5-1.5b-instruct-q4_k_m'):
        self.corpora = {}
        for library, publications in LIBRARIES.items():
            if library == 'dgca':
                try:
                    dgca_file()
                except ValueError:
                    continue
            chunks, _, _ = load_corpus(publications)
            self.corpora[library] = (chunks, build_index(chunks))
        self.search = RevisionSearch(strategies=('terminology',)) if hybrid else None
        self.model_endpoint = model_endpoint
        self.model = model

    def settings(self):
        return {
            'libraries': sorted(self.corpora),
            'retrieval': 'hybrid' if self.search else 'scoped_lexical',
            'model_fallback': bool(self.model_endpoint),
        }

    def evidence(self, question, library):
        chunks, index = self.corpora[library]
        if self.search:
            return self.search.rank_all(question, library, chunks, index)['terminology']
        groups = []
        for edition in revision_scopes(question, library):
            query = archived_length_projection(question, edition) or expand_query(question, edition)
            groups.append([hit for hit in rank_chunks(query, chunks, index)
                           if hit['score'] > 0 and (edition is None or hit['revision'] == edition)])
        return balanced_evidence(groups, TOP_K)

    def answer(self, question, library):
        evidence = self.evidence(question, library)
        # Use the same audited path as the evaluation. Its fallback is supplied only when needed.
        result = applicability_answer(question, library, evidence, {
            'status': 'unsupported_question', 'answer': 'This question needs a supported clause or a configured model.',
            'citations': [], 'errors': [],
        })
        if result['origin'] == 'citation_checked':
            if not evidence:
                result.update(status='insufficient_evidence', answer='No supporting passages were found in this library.',
                              origin='retrieval')
            elif self.model_endpoint:
                output = run_model(self.model_endpoint, self.model, model_input(question, evidence, CHECKED_PROMPT),
                                   max_tokens=MAX_TOKENS, response_format=RESPONSE_FORMAT)
                result = {key: value for key, value in verify_answer(output['answer'], output['finish_reason'],
                                                                     evidence, question).items() if key != 'candidate'}
                result['origin'] = 'citation_checked'
            else:
                result['origin'] = 'demo_scope'
        return {'library': library, 'question': question, 'retrieval': self.settings()['retrieval'],
                'evidence': evidence, **result}


def json_reply(data, status='200 OK'):
    return status, 'application/json; charset=utf-8', json.dumps(data, ensure_ascii=False).encode('utf-8')


def dispatch(engine, request):
    method, path = request['REQUEST_METHOD'], request['PATH_INFO']
    if method == 'GET' and path in DEMO_FILES:
        file, mime = DEMO_FILES[path]
        return '200 OK', mime, (ROOT / 'docs' / file).read_bytes()
    if method == 'GET' and path == '/api/health':
        return json_reply(engine.settings())
    if method != 'POST' or path != '/api/answer':
        return json_reply({'error': 'No such route.'}, '404 Not Found')
    if request.get('CONTENT_TYPE', '').split(';', 1)[0].strip().lower() != 'application/json':
        return json_reply({'error': 'Send application/json.'}, '415 Unsupported Media Type')
    try:
        size = int(request.get('CONTENT_LENGTH') or 0)
    except ValueError:
        return json_reply({'error': 'Invalid content length.'}, '400 Bad Request')
    if not 0 < size <= MAX_BODY:
        return json_reply({'error': 'Send a JSON body of 1 to 16,384 bytes.'}, '413 Payload Too Large')
    try:
        payload = json.loads(request['wsgi.input'].read(size))
    except (ValueError, RecursionError):
        return json_reply({'error': 'Invalid JSON.'}, '400 Bad Request')
    if not isinstance(payload, dict):
        return json_reply({'error': 'Send a JSON object with question and library.'}, '400 Bad Request')
    question = payload.get('question')
    library = payload.get('library')
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= MAX_QUESTION:
        return json_reply({'error': 'Provide a question of 1 to 2,000 characters.'}, '400 Bad Request')
    try:
        question.encode('utf-8')
    except UnicodeEncodeError:
        return json_reply({'error': 'Question must contain valid Unicode.'}, '400 Bad Request')
    if library not in ('nist', 'dgca'):
        return json_reply({'error': 'Library must be nist or dgca.'}, '400 Bad Request')
    if library not in engine.corpora:
        return json_reply({'error': 'The pinned DGCA PDF is unavailable. Run python eval_suite.py --fetch-dgca.'},
                          '503 Service Unavailable')
    try:
        return json_reply(engine.answer(question.strip(), library))
    except (URLError, TimeoutError, ValueError, TypeError, KeyError, IndexError):
        return json_reply({'error': 'The answer could not be completed. Check the local search and model settings.'},
                          '502 Bad Gateway')


def application(engine):
    def app(request, respond):
        status, mime, body = dispatch(engine, request)
        respond(status, [('Content-Type', mime), ('Content-Length', str(len(body))),
                         ('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff')])
        return [body]
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--hybrid', action='store_true', help='Use the evaluation’s hybrid retrieval and embedding model')
    parser.add_argument('--model-endpoint', help='Optional OpenAI-compatible chat completions URL')
    parser.add_argument('--model', default='qwen2.5-1.5b-instruct-q4_k_m')
    options = parser.parse_args()
    engine = DemoEngine(hybrid=options.hybrid, model_endpoint=options.model_endpoint, model=options.model)
    with make_server('127.0.0.1', options.port, application(engine)) as server:
        print(f'Open http://127.0.0.1:{server.server_port}/  ({", ".join(engine.corpora)} libraries)', flush=True)
        server.serve_forever()


if __name__ == '__main__':
    main()
