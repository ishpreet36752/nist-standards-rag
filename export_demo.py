"""Build the public evidence viewer from the repository's recorded runs."""

import json
from pathlib import Path

from eval_suite import LIBRARIES, digest, dgca_file
from experiment import ROOT, load_corpus


LABELS = {
    'optional-mfa': 'MFA is optional',
    'direct-single-factor': 'Password-only minimum',
    'mandatory-mfa': 'MFA is required',
    'password-only-paraphrase': 'Password-only, reworded',
    'archived-subscriber': 'Archived user-chosen password',
    'archived-provider': 'Archived provider-chosen password',
    'revision-comparison': 'Compare two editions',
    'private-policy': 'Private policy missing',
    'login-path-unknown': 'Sign-in method unknown',
    'maximum-length': 'Supported maximum',
    'dgca-approval-unknown': 'Aviation approval unknown',
    'dgca-approval-pending': 'Aviation approval pending',
}


def read_runs(filename, id_key='id'):
    return {row[id_key]: row for row in json.loads((ROOT / filename).read_text(encoding='utf-8'))['runs']}


def export():
    dgca_file()
    chunks = {}
    for publications in LIBRARIES.values():
        records, _, _ = load_corpus(publications)
        chunks.update({record.id: record.text for record in records})
    first = 'eval/results.json'
    last = 'eval/decision-results.json'
    earlier, later = read_runs(first), read_runs(last)
    original = {
        'optional-mfa': 'runs/baseline.json',
        'direct-single-factor': 'runs/baseline-direct.json',
    }
    cases = []
    for key, label in LABELS.items():
        final = later[key]
        if key in original:
            before_log = original[key]
            baseline = read_runs(before_log, 'case')[key]
            earlier_answer = baseline['answer']
            earlier_hits = baseline['evidence_sent']
        else:
            before_log = first
            baseline = earlier[key]
            earlier_answer = baseline['baseline']['answer']
            earlier_hits = baseline['retrieval']
        if baseline['question'] != final['question']:
            raise ValueError(f'Questions differ in paired records for {key}')

        def evidence(hits):
            for hit in hits:
                text = chunks[hit['id']]
                if digest(text) != hit.get('text_sha256', digest(hit.get('text', ''))):
                    raise ValueError(f'Captured passage differs for {hit["id"]}')
            return [{'id': hit['id'], 'rank': hit['rank'], 'pdf_page': hit['pdf_page'],
                     'publication': hit['publication'], 'source': hit['source']} for hit in hits]

        cases.append({
            'id': key, 'label': label, 'question': final['question'], 'library': final['library'],
            'baseline': {'answer': earlier_answer, 'evidence': evidence(earlier_hits), 'log': before_log},
            'final': {**final['applicability'], 'evidence': evidence(final['retrieval']), 'log': last},
        })
    used = {hit['id'] for case in cases for version in ('baseline', 'final') for hit in case[version]['evidence']}
    return {'cases': cases, 'chunks': {key: chunks[key] for key in sorted(used)}}


if __name__ == '__main__':
    output = ROOT / 'docs' / 'cases.json'
    output.write_text(json.dumps(export(), ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    print(f'Wrote {output.relative_to(ROOT)} from checked run records.')
