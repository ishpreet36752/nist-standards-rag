'use strict';

const repo = 'https://github.com/ishpreet36752/nist-standards-rag/blob/main/';
const $ = (id) => document.getElementById(id);
const statuses = {
  answered: 'Answered',
  needs_clarification: 'One fact is missing',
  insufficient_evidence: 'A source is missing',
  unsupported_question: 'This version can’t answer that question',
  verification_failed: 'Couldn’t verify the source',
};
const libraries = {nist: 'Sign-in guide (NIST)', dgca: 'Historical airline rule (DGCA)'};
const approvalStory = {
  'dgca-approval-unknown': {
    headline: 'Ask for the approval record',
    explanation: 'The rule says what happens when the plan is approved. The airline’s record tells us whether and when that happened.',
  },
  'dgca-approval-pending': {
    headline: 'Yes, it can keep using the 2019 rules for now',
    explanation: 'In this example, the plan is still waiting for approval. The older rules can apply until approval comes through.',
  },
};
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
    const citations = disclosure(`Sources used in the answer (${run.citations.length})`, true);
    for (const citation of run.citations) {
      citations.append(element('blockquote', citation.quote), sourceLink(citation));
    }
    card.append(citations);
  }
  const evidence = disclosure(`Text the assistant found (${run.evidence.length})`);
  for (const hit of run.evidence) {
    const passage = element('details', '', 'passage');
    passage.append(element('summary', `${hit.rank}. ${hit.publication}, page ${hit.pdf_page}`),
      element('p', hit.text || chunks[hit.id]), sourceLink(hit), element('p', `Passage ID: ${hit.id}`, 'passage-id'));
    evidence.append(passage);
  }
  if (!run.evidence.length) evidence.append(element('p', 'No passages returned.'));
  card.append(evidence);
  if (run.facts && Object.keys(run.facts).length) {
    const facts = disclosure('Facts used by the rule');
    facts.append(element('pre', JSON.stringify(run.facts, null, 2)));
    card.append(facts);
  }
  if (run.log) card.append(link('Open the full test record', repo + run.log, 'run-log'));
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
  $('answers').replaceChildren(renderResult('What it said the first time', record.baseline, chunks, false),
    renderResult('What it said after the changes', record.final, chunks));
  $('request-example').textContent = JSON.stringify({library: record.library, question: record.question}, null, 2);
  if (updateLink) history.replaceState(null, '', `#${record.id}`);
  syncLiveForm();
}

function selectStory(id) {
  $('story-headline').textContent = approvalStory[id].headline;
  $('story-explanation').textContent = approvalStory[id].explanation;
  for (const button of $('story-choices').querySelectorAll('button')) {
    button.setAttribute('aria-pressed', String(button.dataset.story === id));
  }
}

function openExamples() {
  $('saved-examples').open = true;
  $('cases').scrollIntoView();
}

async function loadReplay() {
  try {
    const response = await fetch('./cases.json');
    if (!response.ok) throw new Error('Unable to open the case data.');
    const data = await response.json();
    const cases = data.cases;
    const byId = new Map(cases.map((record) => [record.id, record]));
    for (const record of cases) {
      const button = element('button', record.label);
      button.type = 'button';
      button.dataset.case = record.id;
      button.addEventListener('click', () => {
        selectCase(record, data.chunks);
        if (record.id in approvalStory) selectStory(record.id);
        if (window.matchMedia('(max-width: 575px)').matches) $('original-question').focus();
      });
      $(`${record.library}-cases`).append(button);
    }
    for (const button of $('story-choices').querySelectorAll('button')) {
      button.disabled = false;
      button.addEventListener('click', () => {
        selectStory(button.dataset.story);
        selectCase(byId.get(button.dataset.story), data.chunks);
      });
    }
    $('story-evidence').addEventListener('click', (event) => {
      event.preventDefault();
      const choice = $('story-choices').querySelector('[aria-pressed="true"]');
      selectCase(byId.get(choice.dataset.story), data.chunks);
      openExamples();
      $('saved-examples').querySelector('summary').focus({preventScroll: true});
    });
    $('load-note').hidden = true;
    $('workbench').hidden = false;
    selectCase(byId.get('dgca-approval-unknown'), data.chunks, false);
    const openHash = () => {
      const id = location.hash.slice(1);
      if (byId.has(id)) {
        selectCase(byId.get(id), data.chunks, false);
        if (id in approvalStory) {
          selectStory(id);
          $('walkthrough').scrollIntoView();
        } else {
          openExamples();
        }
      } else if (id === 'cases') {
        openExamples();
      } else if (id === 'integration') {
        $('developer-guide').open = true;
      }
    };
    openHash();
    window.addEventListener('hashchange', openHash);
  } catch (error) {
    $('load-note').textContent = 'Couldn’t load the saved examples. Reload the page or see the test records below.';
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
    const search = settings.retrieval === 'hybrid' ? 'Searches for matching words and related ideas.' : 'Searches for matching words in the requested edition.';
    $('live-settings').textContent = `${search} ${settings.model_fallback ? 'The model can also answer questions outside the reviewed rules.' : 'This mode answers questions covered by the reviewed rules.'}`;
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
  $('live-note').textContent = 'Looking through the documents…';
  $('live-result').replaceChildren();
  try {
    const response = await fetch('./api/answer', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(request),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    $('live-result').append(renderResult('Answer to your question', result, {}));
    $('live-note').textContent = `Answer ready for “${request.question}”`;
  } catch (error) {
    $('live-note').textContent = error.message || 'The live request failed.';
  } finally {
    $('run-live').disabled = false;
  }
});

loadReplay();
enableLiveForm();
