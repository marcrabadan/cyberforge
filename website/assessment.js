// Low-stakes self-assessment. Answers and scoring are local, so results are unverified.
const assessment = (() => {
  const root = document.getElementById('assessment');
  const storageKey = 'cyberforge.knowledge.v1';
  const levels = assessmentLevels.map(label => label.toLowerCase());
  let role = assessmentRoles[0];
  let level = -1;
  let saved = true;
  const attempts = {};
  const key = () => role.id + '/' + levels[level];
  const sample = () => role.cases[level];
  const attempt = () => attempts[key()];
  const oneOrMore = value => Array.isArray(value) ? value : [value];
  const get = selector => root.querySelector(selector);

  function validResponse(question, value) {
    if (value === null) return true; // Explicitly skipped.
    if (!question.choices) return typeof value === 'string' && /^\d{1,5}$/.test(value);
    return Array.isArray(value) && value.length > 0 &&
      (Array.isArray(question.answer) || value.length === 1) &&
      value.every((i, j) => Number.isInteger(i) && i >= 0 && i < question.choices.length &&
        (j === 0 || i > value[j - 1]));
  }

  function validRun(run, questions) {
    const timestamp = n => Number.isSafeInteger(n) && Number.isFinite(new Date(n).getTime());
    return run && Number.isSafeInteger(run.number) && run.number > 0 &&
      timestamp(run.start) && Array.isArray(run.answers) &&
      run.answers.length <= questions.length &&
      run.answers.every((value, i) => validResponse(questions[i], value)) &&
      (run.end === null || (timestamp(run.end) && run.answers.length === questions.length));
  }

  try {
    const data = JSON.parse(sessionStorage.getItem(storageKey));
    role = assessmentRoles.find(item => item.id === data?.role) || role;
    for (const track of assessmentRoles) {
      track.cases.forEach((item, index) => {
        const id = track.id + '/' + levels[index];
        const run = data?.attempts?.[id];
        if (validRun(run, item.questions)) attempts[id] = run;
      });
    }
  } catch {
    saved = false;
  }

  function persist() {
    try {
      sessionStorage.setItem(storageKey, JSON.stringify({role: role.id, attempts}));
    } catch {
      saved = false;
    }
  }

  function label(question, value) {
    if (value === null) return 'Skipped';
    return question.choices ? oneOrMore(value).map(index => question.choices[index]).join(' + ') :
      value + ' ' + question.unit;
  }

  function score(item, run) {
    if (run?.end == null) return null;
    const review = item.questions.map((q, index) => {
      const value = run.answers[index];
      const correct = value !== null && (q.choices
        ? JSON.stringify(value) === JSON.stringify(oneOrMore(q.answer))
        : value === q.answer);
      return {
        skill: q.skill, question: q.prompt, critical: Boolean(q.critical),
        response: label(q, value), expected: label(q, q.answer), correct, explanation: q.why
      };
    });
    return {
      points: review.filter(result => result.correct).length,
      possible: review.length,
      criticalGaps: review.filter(result => result.critical && !result.correct).map(result => result.skill),
      review
    };
  }

  function menu() {
    const summary = roleReport();
    return `
      <div class="heading">
        <div><div class="eyebrow">Knowledge assessment</div>
          <h1 id="assessment-title" tabindex="-1">Choose your operator role.</h1>
          <div class="sub">Read the evidence and decide what to do on shift. Start at any level.</div>
        </div>
      </div>
      <div class="role-options" role="group" aria-label="Operator role">
        ${assessmentRoles.map(item => `
          <button data-role="${item.id}" aria-pressed="${role === item}">${item.name}</button>`).join('')}
      </div>
      <div class="case-list">
        ${role.cases.map((item, index) => {
          const id = role.id + '/' + levels[index];
          const run = attempts[id];
          const result = score(item, run);
          const status = result ? `${result.points}/${result.possible} correct${result.criticalGaps.length ? ' · Critical gap' : ''}`
            : run ? `${run.answers.length}/${item.questions.length} locked` : `${item.questions.length} decisions`;
          return `<a href="#assessment/${id}" aria-label="${assessmentLevels[index]} · ${item.title} · ${status}">
            <span class="rank"><i aria-hidden="true">${'<b></b>'.repeat(index + 1)}</i>${assessmentLevels[index]}</span>
            <div><h2>${item.title}</h2><span>${item.skill}</span></div>
            <small class="${result?.criticalGaps.length ? 'warn' : ''}">${status}</small>
            <strong>${result ? 'View results' : run ? 'Resume' : 'Start case'}</strong>
          </a>`;
        }).join('')}
      </div>
      ${summary.cases.some(item => item.status !== 'Not started') ? `
        <div class="heading">
          <strong>${summary.submitted} of ${summary.cases.length} cases submitted</strong>
          <button class="btn" id="download-role">Download role report</button>
        </div>` : ''}
      <div class="rules panel">
        <div><h2>How scoring works</h2>
          <p>Each decision locks once. An exact answer earns one point. Incorrect or skipped answers earn zero. Critical gaps appear separately. Solutions unlock after you submit the case.</p>
        </div>
        <div><h2>Want guidance first?</h2>
          <p>Practice with hints and retries. Practice activity never changes these results.</p>
          <a class="btn" href="#incident">Open guided practice</a>
        </div>
      </div>`;
  }

  function evidence(item) {
    return `<div class="panel evidence"><h2>Shift brief</h2><p>${item.brief}</p>
      <div class="signal"><div class="eyebrow">Evidence</div>${item.evidence.map(line => `<div>${line}</div>`).join('')}</div>
    </div>`;
  }

  function questionForm(question, index, total) {
    const multiple = Array.isArray(question.answer);
    const inputs = question.choices ? question.choices.map((choice, i) => `
      <label class="choice">
        <input type="${multiple ? 'checkbox' : 'radio'}" name="answer" value="${i}">${choice}
      </label>`).join('') :
      `<input type="text" inputmode="numeric" name="answer" autocomplete="off" maxlength="5"
              aria-label="${question.unit}" placeholder="${question.unit}">`;
    return `<form class="panel question" id="knowledge-response">
        <div class="eyebrow">Decision ${index + 1} of ${total}</div>
        <fieldset><legend id="decision-title" tabindex="-1">${question.prompt}</legend>${inputs}</fieldset>
        <div role="alert"></div>
        <div class="controls">
          <button class="btn primary" type="submit">Lock answer</button>
          <button class="btn" type="button" id="skip-answer">I don’t know</button>
        </div>
        <p class="note">Answers and skips are final for this attempt. Feedback follows submission.</p>
      </form>`;
  }

  function pending(item, run) {
    const index = run.answers.length;
    return `<div class="assessment-grid">${evidence(item)}
      ${index < item.questions.length ? questionForm(item.questions[index], index, item.questions.length) :
        `<section class="panel"><h2 id="decision-title" tabindex="-1">Ready to submit?</h2>
         <p>Answers are locked. This case is still incomplete until you submit it.</p>
         ${item.questions.map((q, i) => `<div class="locked"><b>${q.prompt}</b><p>${label(q, run.answers[i])}</p></div>`).join('')}
         <button class="btn primary" id="submit-case">Submit assessment</button></section>`}
    </div>`;
  }

  function report(index = level) {
    const item = role.cases[index];
    const run = attempts[role.id + '/' + levels[index]];
    const result = score(item, run);
    if (!result) return null;
    return {
      type: 'Unverified browser self-assessment', version: 1, status: 'Submitted',
      role: role.name, level: assessmentLevels[index], case: item.title, attempt: run.number,
      startedAt: new Date(run.start).toISOString(), submittedAt: new Date(run.end).toISOString(),
      brief: item.brief, evidence: item.evidence, ...result
    };
  }

  function roleReport() {
    const cases = role.cases.map((item, index) => {
      const run = attempts[role.id + '/' + levels[index]];
      return report(index) || {
        level: assessmentLevels[index], case: item.title,
        status: run ? 'Incomplete' : 'Not started', locked: run?.answers.length || 0
      };
    });
    const submitted = cases.filter(item => item.status === 'Submitted').length;
    return {
      type: 'Unverified browser self-assessment', role: role.name, submitted,
      status: submitted === cases.length ? 'All cases submitted' : 'Incomplete', cases
    };
  }

  function debrief(result) {
    const missed = result.review.filter(q => !q.correct && !q.critical);
    const correct = result.review.filter(q => q.correct);
    return `<section class="result panel">
      <div><div class="eyebrow">Submitted · Attempt ${result.attempt}</div>
        <h2 tabindex="-1" id="decision-title">${result.points} / ${result.possible} correct</h2>
        ${result.criticalGaps.length ? `<p class="warn"><b>Critical gap</b> · ${result.criticalGaps.join(', ')}</p>` : ''}
        ${missed.length ? `<p>Review · ${missed.map(q => q.skill).join(', ')}</p>` : ''}
        ${correct.length ? `<p>Demonstrated · ${correct.map(q => q.skill).join(', ')}</p>` : ''}
      </div>
      <div class="controls">
        <button class="btn primary" id="download-case">Download results</button>
        <button class="btn" id="retake-case">Retake case</button>
      </div>
    </section>
    <div class="assessment-grid">
      ${evidence(sample())}
      <section class="panel review"><h2>Step-by-step solution</h2>
        ${result.review.map((q, i) => `<article>
          <div class="${q.correct ? 'good' : 'warn'}">${q.correct ? 'Correct' : q.response === 'Skipped' ? 'Skipped' : 'Incorrect'}${q.critical ? ' · Critical decision' : ''}</div>
          <h3>${i + 1}. ${q.skill}</h3>
          <p>${q.question}</p><p><b>Your answer</b> · ${q.response}</p>
          ${q.correct ? '' : `<p><b>Expected</b> · ${q.expected}</p>`}
          <p>${q.explanation}</p></article>`).join('')}
        <a class="btn" href="#assessment">Choose another case</a>
      </section>
    </div>`;
  }

  function append(response) {
    const run = attempt();
    const question = sample().questions[run.answers.length];
    if (!question || run.end !== null) return;
    if (!validResponse(question, response)) {
      get('[role=alert]').textContent = question.choices ? 'Select an answer or choose “I don’t know”.' :
        'Enter a whole number or choose “I don’t know”.';
      return;
    }
    run.answers.push(response);
    persist();
    render(true);
  }

  function download() {
    const result = level === -1 ? roleReport() : report();
    if (!result) return;
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2)], {type: 'application/json'}));
    link.download = `cyberforge-${role.id}-${levels[level] || 'summary'}-${Date.now()}.json`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }

  function start() {
    const number = (attempt()?.number || 0) + 1;
    attempts[key()] = {number, start: Date.now(), end: null, answers: []};
    persist();
  }

  function render(focus = false) {
    if (level === -1) {
      root.innerHTML = menu();
      const downloadRole = get('#download-role');
      if (downloadRole) downloadRole.onclick = download;
      for (const button of root.querySelectorAll('[data-role]')) {
        button.onclick = () => {
          role = assessmentRoles.find(item => item.id === button.dataset.role);
          persist();
          render();
          get('[aria-pressed=true]').focus({preventScroll: true});
        };
      }
    } else {
      if (!attempt()) start();
      const result = report();
      root.innerHTML = `
        <div class="heading"><div>
          <div class="eyebrow">${role.name} · ${assessmentLevels[level]}</div>
          <h1>${sample().title}</h1>
        </div><a class="btn" href="#assessment">All levels</a></div>
        ${result ? debrief(result) : pending(sample(), attempt())}`;
      if (result) {
        get('#download-case').onclick = download;
        get('#retake-case').onclick = () => {
          if (!confirm('Replace these results with a new attempt? Download them first if you need a copy.')) return;
          start();
          render(true);
        };
      } else if (get('#submit-case')) {
        get('#submit-case').onclick = () => {
          attempt().end = Date.now();
          persist();
          render(true);
        };
      } else {
        get('#skip-answer').onclick = () => append(null);
        get('form').onsubmit = event => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          const q = sample().questions[attempt().answers.length];
          const input = form.get('answer');
          append(q.choices ? form.getAll('answer').map(Number) :
            /^\d{1,5}$/.test(input) ? String(Number(input)) : '');
        };
      }
      if (focus) get('#decision-title').focus();
    }
    const note = document.createElement('p');
    note.className = 'note';
    note.textContent = (saved ? 'This tab keeps the latest attempt for each case.' :
      'Browser storage unavailable. Reloading clears your attempts.') +
      ' These fictional cases sample specific skills. Results are self-reported and cannot establish job seniority.';
    root.append(note);
  }

  return function openAssessment(route) {
    const [, roleId, levelId] = route.split('/');
    const selected = assessmentRoles.find(item => item.id === roleId);
    level = selected ? levels.indexOf(levelId) : -1;
    if (selected) role = selected;
    render();
  };
})();
