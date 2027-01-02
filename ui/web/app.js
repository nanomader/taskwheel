'use strict';

const $ = selector => document.querySelector(selector);
const page = $('#page');
const warning = $('#error');
const keyName = 'taskwheel.access';
let state, busy = false, request = 0, rendered = '';
let group = 'Batch';
const stages = {
  queued: 'Queued', working: 'Working', briefing: 'Awaiting answers',
  reviewing: 'Reviewing', interrupted: 'Interrupted', failed: 'Agent failed'
};
const working = run => ['working', 'reviewing'].includes(run.phase);
const needsAnswer = run => run.phase === 'briefing';
const route = () => location.hash.slice(1) || 'batches';
const count = n => n + (n === 1 ? ' ticket' : ' tickets');
const title = text => text.trim().split('\n')[0].slice(0, 100);
const date = run => new Date(run.created * 1000).toLocaleString([], {dateStyle:'medium', timeStyle:'short'});
const link = (to, label) => '<a href="#' + to + '">' + label + '</a>';
const back = (to, label) => '<div>' + link(to, '‹ ' + label) + '</div>';

// Tickets, model output and project names are plain text, including inside textareas.
function escapeText(value) {
  return String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
}

function status(run, index) {
  let label = stages[run.phase], tone = '';
  if (run.phase === 'finished') {
    const total = run.tickets.length;
    const passed = index === undefined ? run.verified === total : run.verdicts[index].verified;
    label = index === undefined ? run.verified + ' of ' + total + ' verified' :
      passed ? 'Verified' : 'Incomplete';
    tone = passed ? 'good' : 'ask';
    if (index === undefined && total > 1 && run.combined_issue) {
      label += ' · Check combination';
      tone = 'ask';
    }
  } else if (needsAnswer(run)) {
    const n = run.questions.length;
    label = n + (n === 1 ? ' question' : ' questions');
    tone = 'ask';
  } else if (working(run)) tone = 'active';
  else if (run.phase !== 'queued') tone = 'ask';
  return '<span class="status ' + tone + '">' + label + '</span>';
}

function row(to, name, detail, badge) {
  return '<a class="row" href="#' + to + '"><span><b>' + escapeText(title(name)) +
    '</b><small>' + escapeText(detail) + '</small></span>' + badge + '</a>';
}

function navigation(tab) {
  $('#project').textContent = state.project;
  for (const name of ['Batches', 'Tickets']) {
    const id = name.toLowerCase();
    const runs = state.runs.filter(run => run.batch === (id === 'batches'));
    const pending = runs.filter(needsAnswer).length, active = runs.filter(working).length;
    const a = $('nav a[href="#' + id + '"]');
    if (tab === id) a.setAttribute('aria-current', 'page');
    else a.removeAttribute('aria-current');
    const html = name + (pending ? ' <span class="count" aria-label="Awaiting answers">' + pending + '</span>' : '') +
      (active ? '<small class="status active">' + active + ' working</small>' : '');
    if (a.innerHTML !== html) a.innerHTML = html;
  }
  const pending = state.runs.filter(needsAnswer).length;
  document.title = (pending ? '(' + pending + ') ' : '') + 'TaskWheel · ' + state.project;
}

function batches() {
  const runs = state.runs.filter(r => r.batch);
  const batch = r => row(r.id, r.tickets[0], count(r.tickets.length) + ' · ' + date(r), status(r));
  const draft = state.draft.length;
  return '<header><h1>Batches</h1>' + (draft ? '' : '<a class="primary" href="#draft">New batch</a>') +
    '</header><div>' + runs.filter(needsAnswer).map(batch).join('') +
    (draft ? row('draft', 'Batch draft', count(draft) + ' · Saved for this project', 'Edit draft ›') : '') +
    runs.filter(r => !needsAnswer(r)).map(batch).join('') +
    (!draft && !runs.length ? 'Create a batch to prepare several tickets together and answer their questions once.' : '') +
    '</div>';
}

function tickets() {
  const groups = new Map();
  for (const run of state.runs) {
    run.tickets.forEach((ticket, i) => {
      const key = group === 'Status' ? stages[run.phase] || 'Finished' : run.batch ? run.id : 'Individual tickets';
      if (!groups.has(key)) groups.set(key, {
        name: key === run.id ? title(run.tickets[0]) + ' · ' + date(run) : key, rows: []
      });
      const to = needsAnswer(run) ? run.id : run.id + '/' + i;
      groups.get(key).rows.push(row(to, ticket, date(run), status(run, i)));
    });
  }
  return '<header><h1>Tickets</h1><label>Group by <select id="group"><option>Batch</option><option ' +
    (group === 'Status' ? 'selected' : '') + '>Status</option></select></label></header>' +
    ([...groups.values()].map(g => '<section><h2>' + escapeText(g.name) + '</h2>' +
      g.rows.join('') + '</section>').join('') || 'Run a ticket or start a batch to see it here.');
}

function draft() {
  const items = state.draft.map((t, i) => {
    const tool = (symbol, label, action, disabled) => '<button aria-label="' + label + ' ticket ' + (i + 1) +
      '" data-index="' + i + '" data-action="' + action + '" ' + (disabled ? 'disabled' : '') + '>' + symbol + '</button>';
    return '<div class="edit"><span class="number">' + (i + 1) + '</span>' + link('edit/' + i, escapeText(title(t))) +
      '<div class="actions">' + tool('↑', 'Move up', 'up', i === 0) +
      tool('↓', 'Move down', 'down', i === state.draft.length - 1) + tool('×', 'Remove', 'remove') + '</div></div>';
  });
  return back('batches', 'Batches') + '<header><h1>Batch draft</h1><a class="button" href="#append">Add to draft</a></header>' +
    '<div><p class="muted">' + count(items.length) + ' · Shared across browsers for this project</p>' +
    items.join('') + '</div><footer><span>Start investigation for all tickets together.</span>' +
    '<button class="primary" data-action="start" ' + (items.length ? '' : 'disabled') + '>Start batch</button></footer>';
}

function composer(view, index) {
  const edit = view === 'edit', standalone = view === 'add';
  return back(standalone ? 'batches' : 'draft', standalone ? 'Batches' : 'Batch draft') +
    '<h1>' + (edit ? 'Edit ticket' : 'Add ticket') + '</h1><form id="compose">' +
    '<label>Ticket<textarea required name="ticket" rows="7" placeholder="What should change? How will you check it?">' +
    escapeText(edit ? state.draft[index] : '') + '</textarea></label>' +
    '<p id="stale" class="ask" role="alert" hidden>The draft changed. Copy your text before you ' +
    link('draft', 'reopen the latest draft') + '.</p><footer><span class="muted">' +
    escapeText(state.project) + ' · Local review</span><div class="actions">' +
    (standalone ? '<button class="primary" value="now">Run now</button>' : '') +
    '<button value="draft" class="' + (standalone ? '' : 'primary') + '">' +
    (edit ? 'Save changes' : 'Add to batch draft') + '</button></div></footer></form>';
}

function briefing(run) {
  const saved = JSON.parse(sessionStorage.getItem(run.id) || '[]');
  const questions = run.questions.map((q, i) => {
    const suggestions = q.suggestions.map((s, n) =>
      '<button class="suggestion" type="button" data-question="' + i + '" data-choice="' + n + '">' +
      '<b>' + escapeText(s.answer) + '</b> · ' + escapeText(s.consequence) + '</button>');
    return '<fieldset><legend>Question ' + (i + 1) + ' · ' +
      escapeText(q.tickets.map(n => title(run.tickets[n - 1])).join(' · ')) +
      '</legend><p class="text">' + escapeText(q.context) + '</p>' +
      (q.example ? '<p class="example text">' + escapeText(q.example) + '</p>' : '') +
      '<h2>' + escapeText(q.question) + '</h2>' + suggestions.join('') +
      '<label>Your answer<textarea name="answer" rows="3" required placeholder="Choose a suggestion or write your answer.">' +
      escapeText(saved[i] || '') + '</textarea></label></fieldset>';
  });
  return '<form id="briefing">' + questions.join('') +
    '<footer><span class="muted">One reply for this run. No further questions.</span>' +
    '<button class="primary">Submit answers and continue</button></footer></form>';
}

function details(name, value) {
  return '<details><summary>' + name + '</summary><p class="text">' + escapeText(value) + '</p></details>';
}

function revisions(work, review) {
  const code = value => '<code>' + escapeText(value?.trim() || 'Missing') + '</code>';
  return '<div class="revisions"><span>Implementation ' + code(work) +
    '</span><span>Review ' + code(review) + '</span></div>';
}

function combinedCheck(run) {
  if (run.phase !== 'finished' || run.tickets.length < 2) return '';
  const issue = run.combined_issue;
  return '<section class="example"><h3>Combined changes</h3>' +
    (issue ? '<p class="ask">' + escapeText(issue) + '</p>' +
      revisions(run.work.combined_revision, run.review.combined_revision) :
      '<p>Both reports name <code>' + escapeText(run.work.combined_revision) + '</code></p>') +
    '</section>';
}

function ticketResult(run, i) {
  const reports = [run.work, run.review].filter(Boolean).map(r => r.outcomes[i]);
  const issues = run.verdicts?.[i].issues || reports.map(r => r.missing).filter(Boolean);
  return '<article><header><h3>' + (i + 1) + '. ' + escapeText(title(run.tickets[i])) + '</h3>' +
    status(run, i) + '</header>' + issues.map(m => '<p class="ask text">' + escapeText(m) + '</p>').join('') +
    (run.verdicts ? revisions(reports[0].revision, reports[1].revision) : '') +
    reports.map((r, n) => details(n ? 'Independent review' : 'Implementation checks',
      run.verdicts ? r.evidence : r.evidence + '\n' + r.revision)).join('') +
    details('Original ticket', run.tickets[i]) + '</article>';
}

function runPage(run, index) {
  const single = index !== undefined;
  const tab = single || !run.batch ? 'tickets' : 'batches';
  const destination = single ? link(run.id, run.batch ? 'Open batch' : 'Open run') : status(run);
  const name = single ? 'Ticket ' + (+index + 1) : needsAnswer(run) ? 'Briefing' :
    run.phase === 'finished' ? run.verified + ' of ' + run.tickets.length + ' verified' :
    run.batch ? 'Batch progress' : 'Ticket progress';
  const heading = back(tab, tab === 'tickets' ? 'Tickets' : 'Batches') +
    '<header><h1>' + name + '</h1>' + (!single && run.phase === 'finished' ? '' : destination) + '</header>' +
    '<p class="muted">' + count(run.tickets.length) + ' · ' + date(run) + '</p>';
  if (single) {
    const problem = run.error ? '<p class="ask">' + escapeText(run.error) + '</p>' : '';
    return heading + problem + ticketResult(run, +index);
  }
  const originals = details('Original tickets', run.tickets.map((t, i) => (i + 1) + '. ' + t).join('\n\n'));
  if (needsAnswer(run)) return heading + originals + briefing(run);
  // Surface gaps before successful work while retaining the original ticket numbers.
  const indexes = run.tickets.map((_, i) => i);
  if (run.verdicts) indexes.sort((a, b) => run.verdicts[a].verified - run.verdicts[b].verified);
  const message = run.error || ({
    queued: 'Waiting for the project worker.',
    interrupted: 'The server stopped during this run. Check local changes before starting again.',
    working: run.answers ? 'Answers saved. Work continues in the same session.' : 'Investigating and working on the request.',
    reviewing: 'A fresh session is checking the work.',
    finished: 'Changes stay local. You decide what to accept.'
  })[run.phase];
  return heading + '<p role="status">' + escapeText(message) + '</p>' +
    (run.answers ? details('Submitted briefing', run.questions.map((q, i) =>
      [q.context, q.example, q.question, ...q.suggestions.map(s => s.answer + ' · ' + s.consequence),
        'Your answer · ' + run.answers[i]].join('\n')).join('\n\n')) : '') +
    combinedCheck(run) + (run.work ? indexes.map(i => ticketResult(run, i)).join('') +
      details('Local review details', run.work.review_details) +
      (run.review ? details('Independent review details', run.review.review_details) : '') : originals) +
    (run.thread ? details('Agent sessions', run.thread + (run.review_thread ? '\n' + run.review_thread : '')) : '');
}

function render() {
  if (!state) {
    page.innerHTML = '<h1>Connect to TaskWheel</h1><form id="login"><label>Project access key' +
      '<input type="password" required autocomplete="off"></label><p>Use the key file listed in your terminal.</p>' +
      '<div><button class="primary">Connect</button></div></form>';
    return;
  }
  const [id, index] = route().split('/');
  const run = state.runs.find(r => r.id === id);
  navigation(id === 'tickets' || (run && (!run.batch || index !== undefined)) ? 'tickets' : 'batches');
  // An unrelated run finishing must not reset focus, selection or unsent answers.
  const signature = JSON.stringify([route(), group, run || (['batches','tickets'].includes(id) ? state : state.version)]);
  if (signature === rendered) return;
  rendered = signature;
  if (run && (index === undefined || typeof run.tickets[+index] === 'string')) page.innerHTML = runPage(run, index);
  else if (id === 'tickets') page.innerHTML = tickets();
  else if (id === 'draft') page.innerHTML = draft();
  else if (['append','add'].includes(id) || (id === 'edit' && typeof state.draft[index] === 'string')) {
    page.innerHTML = composer(id, index);
  } else page.innerHTML = batches();
  if ($('#briefing')) updateAnswers(run);
}

function updateAnswers(run) {
  const inputs = [...page.querySelectorAll('textarea')];
  const answers = inputs.map(t => t.value);
  sessionStorage.setItem(run.id, JSON.stringify(answers));
  page.querySelectorAll('.suggestion').forEach(button => {
    const {question, choice} = button.dataset;
    const selected = run.questions[question].suggestions[choice].answer === answers[question];
    button.setAttribute('aria-pressed', selected);
  });
  $('#briefing .primary').disabled = answers.some(a => !a.trim());
}

function error(message) {
  delete warning.dataset.poll;
  warning.textContent = message;
  warning.hidden = !message;
}

async function api(action, data) {
  const headers = {Authorization: 'Bearer ' + sessionStorage.getItem(keyName)};
  if (data) headers['Content-Type'] = 'application/json';
  const response = await fetch('/' + action, {
    headers, method: data ? 'POST' : 'GET', body: JSON.stringify(data), signal: AbortSignal.timeout(15000)
  });
  if (response.status === 401) {
    sessionStorage.removeItem(keyName);
    state = null;
    rendered = '';
    render();
    throw Error('Check the access key for this project.');
  }
  if (!response.ok) throw Error(await response.json());
  return data ? null : response.json();
}

async function refresh() {
  if (busy || !sessionStorage.getItem(keyName)) return;
  const token = ++request;
  try {
    const next = await api('state');
    if (token !== request) return;
    // Preserve an open editor against remote changes. Its save uses the original version.
    if ($('#compose') && state && next.version !== state.version) {
      $('#compose button[value="draft"]').disabled = true;
      $('#stale').hidden = false;
      next.version = state.version;
      next.draft = state.draft;
    }
    state = next;
    if (warning.dataset.poll) error('');
    render();
  } catch (e) {
    if (token === request && state) {
      error('Connection lost. Showing the last saved state. Retrying…');
      warning.dataset.poll = 'true';
    } else if (token === request) error(e.message);
  }
}

async function submit(action, data) {
  try {
    await api(action, data);
  } catch (e) {
    // A dropped reply may follow a successful commit. Retry only with the same request ID.
    if (!data.id || !(e instanceof TypeError || e.name === 'TimeoutError')) throw e;
    await api(action, data);
  }
}

async function send(action, data, target) {
  if (busy) return;
  busy = true;
  const from = route();
  request++;
  page.inert = true;
  error('');
  try {
    await submit(action, data);
    if (action === 'answer') sessionStorage.removeItem(data.id);
    state = await api('state');
    if (route() === from && route() !== target) location.hash = target;
    else render();
  } catch (e) {
    error(e.message);
  } finally {
    busy = false;
    page.inert = false;
    if (!warning.hidden) refresh();
  }
}

function saveDraft(tickets) {
  return send('draft', {version:state.version, tickets}, 'draft');
}

page.addEventListener('submit', event => {
  event.preventDefault();
  const form = event.target;
  error('');
  if (form.id === 'login') {
    sessionStorage.setItem(keyName, form.querySelector('input').value.trim());
    return refresh();
  }
  if (form.id === 'briefing') {
    return send('answer', {id:route(), answers:new FormData(form).getAll('answer')}, route());
  }
  const ticket = form.elements.ticket.value;
  if (!ticket.trim()) return error('Write a ticket first.');
  if (event.submitter?.value === 'now') {
    const id = form.dataset.id ||= crypto.randomUUID();
    return send('now', {ticket, id}, id);
  }
  const tickets = [...state.draft];
  if (route().startsWith('edit/')) tickets[route().split('/')[1]] = ticket;
  else tickets.push(ticket);
  saveDraft(tickets);
});

const activeRun = () => state.runs.find(r => r.id === route());
page.addEventListener('input', () => { if ($('#briefing')) updateAnswers(activeRun()); });
page.addEventListener('change', event => {
  if (event.target.id === 'group') { group = event.target.value; render(); }
});
page.addEventListener('click', event => {
  const button = event.target.closest('button');
  if (!button || busy) return;
  const {question, choice, action, index} = button.dataset;
  if (question !== undefined) {
    const run = activeRun();
    const field = page.querySelectorAll('textarea')[question];
    field.value = run.questions[question].suggestions[choice].answer;
    updateAnswers(run);
    field.focus();
  }
  if (!action) return;
  if (action === 'start') {
    const id = button.dataset.id ||= crypto.randomUUID();
    return send('start', {version:state.version, id}, id);
  }
  const items = [...state.draft], i = Number(index);
  if (action === 'remove') items.splice(i, 1);
  else {
    const j = action === 'up' ? i - 1 : i + 1;
    [items[i], items[j]] = [items[j], items[i]];
  }
  saveDraft(items);
});

window.addEventListener('hashchange', () => { request++; error(''); render(); refresh(); });
if (sessionStorage.getItem(keyName)) refresh();
else render();
setInterval(refresh, 3000);
