'use strict';

const repo = 'https://github.com/ishpreet36752/nist-standards-rag/blob/main/';
const $ = (id) => document.getElementById(id);
const statuses = {
  answered: 'Answered',
  needs_clarification: 'Needs a missing fact',
  insufficient_evidence: 'Needs evidence',
  unsupported_question: 'Outside local demo scope',
  verification_failed: 'Withheld by citation check',
};
const libraries = {nist: 'NIST · Digital sign-in', dgca: 'DGCA · Historical aviation rule'};
let cases = [];
let active = null;
let liveLibraries = [];

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function link(text, url, className) {
  const node = element('a', text, className);
  node.href = url;
  return node;
}

function disclosure(title, open = false) {
  const details = element('details', '', 'details');
  details.open = open;
  details.append(element('summary', title));
  return details;
}

function sourceLink(hit) {
  return link(`${hit.publication} · PDF p. ${hit.pdf_page}`, hit.source);
}

function renderResult(title, run, chunks, final = true) {
  const card = element('article', '', final ? 'result final' : 'result');
  card.append(element('h4', title));
  if (run.status) {
    card.append(element('p', statuses[run.status] || run.status,
      run.status === 'answered' ? 'status' : 'status attention'));
  }
  card.append(element('p', run.answer, 'result-text'));
  if (run.citations?.length) {
    const citations = disclosure(`Cited passages (${run.citations.length})`, true);
    for (const citation of run.citations) {
      citations.append(element('blockquote', citation.quote), sourceLink(citation));
    }
    card.append(citations);
  }
  const evidence = disclosure(`Retrieved passages (${run.evidence.length})`);
  for (const hit of run.evidence) {
    const passage = element('details', '', 'passage');
    passage.append(element('summary', `${hit.rank}. ${hit.id}`),
      element('p', hit.text || chunks[hit.id]), sourceLink(hit));
    evidence.append(passage);
  }
  if (!run.evidence.length) evidence.append(element('p', 'No passages returned.'));
  card.append(evidence);
  if (run.facts && Object.keys(run.facts).length) {
    const facts = disclosure('Facts used by the rule');
    facts.append(element('pre', JSON.stringify(run.facts, null, 2)));
    card.append(facts);
  }
  if (run.log) card.append(link('Open the full run log', repo + run.log, 'run-log'));
  return card;
}

function syncLiveForm() {
  if (active && liveLibraries.includes(active.library)) {
    $('library').value = active.library;
    $('question').value = active.question;
  }
}

function selectCase(record, chunks, updateLink = true) {
  active = record;
  for (const button of $('workbench').querySelectorAll('button[data-case]')) {
    button.setAttribute('aria-pressed', String(button.dataset.case === record.id));
  }
  $('case-library').textContent = libraries[record.library];
  $('case-title').textContent = record.label;
  $('case-question').textContent = record.question;
  $('answers').replaceChildren(renderResult('Original baseline', record.baseline, chunks, false),
    renderResult('Final response', record.final, chunks));
  $('request-example').textContent = JSON.stringify({library: record.library, question: record.question}, null, 2);
  if (updateLink) history.replaceState(null, '', `#${record.id}`);
  syncLiveForm();
}

async function loadReplay() {
  try {
    const response = await fetch('./cases.json');
    if (!response.ok) throw new Error('Unable to open the case data.');
    const data = await response.json();
    cases = data.cases;
    for (const record of cases) {
      const button = element('button', record.label);
      button.type = 'button';
      button.dataset.case = record.id;
      button.addEventListener('click', () => selectCase(record, data.chunks));
      $(`${record.library}-cases`).append(button);
    }
    const openHash = () => {
      const linked = cases.find((record) => `#${record.id}` === location.hash);
      if (linked) selectCase(linked, data.chunks, false);
      return linked;
    };
    if (!openHash()) selectCase(cases[0], data.chunks, false);
    window.addEventListener('hashchange', openHash);
    $('load-note').hidden = true;
    $('workbench').hidden = false;
    if (cases.some((record) => `#${record.id}` === location.hash)) $('cases').scrollIntoView();
  } catch (error) {
    $('load-note').textContent = 'Could not load the replay cases. Try reloading the page or open the run logs in the repository.';
  }
}

async function enableLiveForm() {
  if (!['127.0.0.1', 'localhost', '[::1]'].includes(location.hostname)) return;
  try {
    const response = await fetch('./api/health');
    if (!response.ok || !response.headers.get('Content-Type')?.startsWith('application/json')) return;
    const settings = await response.json();
    liveLibraries = settings.libraries;
    for (const library of liveLibraries) {
      const option = element('option', libraries[library]);
      option.value = library;
      $('library').append(option);
    }
    const search = settings.retrieval === 'hybrid' ? 'Hybrid search' : 'Edition-scoped keyword search';
    $('live-settings').textContent = `${search}. ${settings.model_fallback ? 'Model fallback enabled.' : 'Uses the reviewed rules.'}`;
    syncLiveForm();
    $('live-form').hidden = false;
  } catch (error) {
    // The saved cases also run on a static host without the local API.
  }
}

$('live-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const request = {library: $('library').value, question: $('question').value};
  $('run-live').disabled = true;
  $('live-note').textContent = 'Searching the selected library…';
  $('live-result').replaceChildren();
  try {
    const response = await fetch('./api/answer', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(request),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    $('live-result').append(renderResult('Live response', result, {}));
    $('live-note').textContent = `Query completed for “${request.question}”`;
  } catch (error) {
    $('live-note').textContent = error.message || 'The live request failed.';
  } finally {
    $('run-live').disabled = false;
  }
});

loadReplay();
enableLiveForm();
