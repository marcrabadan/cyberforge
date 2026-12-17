// Rebuild the exercise from decisions. Saved data cannot supply HTML, scores or completion flags.
const practice = (() => {
  const el = id => document.getElementById(id);
  const key = 'cyberforge.practice.v1';
  const runs = new Map(scenarios.map(scenario => [scenario, []]));
  let current = scenarios[0];

  function save() {
    try {
      sessionStorage.setItem(key, JSON.stringify({
        selected: current.id,
        runs: Object.fromEntries(scenarios.map(s => [s.id, runs.get(s)]))
      }));
    } catch {
      el('storage-note').textContent = 'Storage unavailable. Refreshing this page will clear your practice log.';
    }
  }

  function restore() {
    try {
      const data = JSON.parse(sessionStorage.getItem(key));
      current = scenarios.find(s => s.id === data?.selected) || current;
      for (const scenario of scenarios) {
        const events = data?.runs?.[scenario.id];
        if (Array.isArray(events)) runs.set(scenario, events);
      }
    } catch {
      // Storage may be disabled. The in-memory exercise remains playable.
    }
  }

  function answerLabel(step, answer) {
    if (!step.choices) return step.answer;
    const indexes = Array.isArray(answer) ? answer : [answer];
    return indexes.map(index => step.choices[index]).join(' + ');
  }

  function progress(scenario) {
    const log = [];
    let completed = 0;
    let minutes = 0;
    let retries = 0;
    let assisted = false;
    let escalated = false;
    let due = false;
    for (const event of runs.get(scenario)) {
      const step = scenario.steps[completed];
      if (!step) break;
      const record = (action, outcome, detail) => log.push({
        minute: minutes, phase: step.phase, action, outcome, detail
      });
      if (event === 'hint' || event === 'solution') {
        assisted = true;
        record(event === 'hint' ? 'Hint opened' : 'Solution opened', 'Guidance',
          event === 'hint' ? step.hint : 'Walkthrough consulted before completion.');
        continue;
      }
      if (due) {
        if (event === 'escalate') {
          escalated = true;
          due = false;
          record('Send status update', 'Escalated', 'Lead notified. Continue with the remaining checks.');
        }
        continue;
      }
      let action;
      let correct;
      if (step.choices) {
        if (!Array.isArray(event) || !event.length ||
            !event.every(i => Number.isInteger(i) && i >= 0 && i < step.choices.length)) continue;
        action = answerLabel(step, event);
        const expected = Array.isArray(step.answer) ? step.answer : [step.answer];
        correct = event.length === expected.length && expected.every((i, index) => event[index] === i);
      } else {
        // Keep arbitrary operator input out of session storage and downloads.
        if (event !== 'match' && event !== 'mismatch') continue;
        correct = event === 'match';
        action = correct ? 'Verified ' + step.answer : 'Record mismatch';
      }
      minutes += correct ? 2 : 3;
      if (correct) {
        record(action, 'Accepted', step.effect);
        completed++;
      } else {
        retries++;
        record(action, 'Held for review', step.reject);
      }
      due = !escalated && minutes >= scenario.target && completed < scenario.steps.length;
    }
    const done = completed === scenario.steps.length;
    const status = done ? 'Practice complete' : due ? 'Update required' : log.length ? 'In progress' : 'Ready';
    return {log, completed, minutes, retries, assisted, escalated, due, done, status};
  }

  function record(event) {
    runs.get(current).push(event);
    save();
    render();
    el('decision').focus({preventScroll: true});
    el('task').scrollIntoView({block: 'nearest'});
  }

  function question(step) {
    const multi = Array.isArray(step.answer);
    const inputs = step.choices ? step.choices.map((choice, i) => `
      <label class="choice">
        <input type="${multi ? 'checkbox' : 'radio'}" name="choice" value="${i}" ${multi ? '' : 'required'}>
        ${choice}
      </label>`).join('') :
      `<input type="text" name="entry" aria-label="${step.placeholder}" placeholder="${step.placeholder}"
              autocomplete="off" maxlength="24" required pattern=".*\\S.*">`;
    return `
      <div class="signal"><div class="eyebrow">${step.signal}</div>
        ${step.evidence.map(line => `<div>${line}</div>`).join('')}
      </div>
      <form id="response">
        <fieldset><legend>${step.prompt}</legend>${inputs}</fieldset>
        <div id="selection-error" role="alert"></div>
        <div class="controls">
          <button type="submit" class="btn primary">Submit decision</button>
          <button type="button" class="btn" id="hint">Show hint</button>
        </div>
      </form>`;
  }

  function bindForm(step) {
    el('hint').onclick = () => {
      if (el('hint-text')) {
        el('hint-text').remove();
        el('hint').textContent = 'Show hint';
        return;
      }
      el('hint').textContent = 'Hide hint';
      const note = document.createElement('p');
      note.id = 'hint-text';
      note.className = 'sub';
      note.setAttribute('role', 'status');
      note.textContent = step.hint;
      el('response').append(note);
      runs.get(current).push('hint');
      save();
      renderLog(progress(current));
    };
    el('response').onsubmit = event => {
      event.preventDefault();
      const data = new FormData(event.currentTarget);
      if (!step.choices) {
        const value = data.get('entry').trim().toUpperCase();
        record(value === step.answer.toUpperCase() ? 'match' : 'mismatch');
        return;
      }
      const selected = data.getAll('choice').map(Number);
      if (!selected.length) {
        el('selection-error').textContent = 'Select the controls you want to apply.';
        return;
      }
      record(selected);
    };
  }

  function debrief(run) {
    const next = scenarios[scenarios.indexOf(current) + 1];
    const review = [...new Set(run.log.filter(e => e.outcome === 'Held for review').map(e => e.phase))];
    return `<p>${current.result}</p>
      <p>${run.minutes <= current.target ? 'Within the practice target.' : 'Practice target exceeded.'}
        ${run.assisted ? 'Guidance used.' : 'Completed without hints or solutions.'}</p>
      <p>${review.length ? 'Review these decisions in the solution below — ' + review.join(', ') + '.' :
        'All decisions were accepted on the first attempt.'}</p>
      <div class="controls">${next ? `<a class="btn primary" href="#${next.id}">Next level · ${next.name}</a>` :
        '<a class="btn primary" href="#labs">Browse the catalog</a>'}
        <button class="btn" id="replay">Play again</button></div>`;
  }

  function renderLog(run) {
    const states = scenarios.map(progress);
    el('running').textContent = states.filter(state => state.log.length && !state.done).length;
    el('levels').innerHTML = scenarios.map((s, i) => `
      <a href="#${s.id}" ${current === s ? 'aria-current="true"' : ''}>
        <span>${s.level}</span><strong>${s.name}</strong>
        <small>${states[i].completed} / ${s.steps.length} steps · ${states[i].status}</small>
      </a>`).join('');
    el('run-stats').innerHTML = `
      <div class="entry">Simulated time <b>${run.minutes} / ${current.target} min</b></div>
      <div class="entry">Retries <b>${run.retries}</b></div>
      <div class="entry">Guidance <b>${run.assisted ? 'Used' : 'None'}</b></div>
      <p class="note">Accepted decisions take 2 minutes. A held decision costs 3 minutes and leaves the action unapplied. At the target time, send an update if work remains.</p>`;
    el('timeline').innerHTML = run.log.slice().reverse().map(e => `
      <div class="time"><small>T+${e.minute} min · ${e.outcome}</small>${e.action}</div>`).join('') ||
      '<div class="time"><small>T+0 min</small>Awaiting your first decision.</div>';
    el('restart').disabled = !run.log.length;
    el('export').disabled = !run.log.length;
  }

  function render() {
    const run = progress(current);
    const step = current.steps[run.completed];
    const last = run.log.filter(e => e.outcome !== 'Guidance').at(-1);
    renderLog(run);
    el('brief').innerHTML = `<strong>${current.role}</strong> · ${current.objective}
      <progress aria-label="Steps completed" value="${run.completed}" max="${current.steps.length}"></progress>`;
    const title = run.done ? 'Practice complete' : run.due ? 'Status update required' :
      `Step ${run.completed + 1} of ${current.steps.length} · ${step.phase}`;
    el('task').innerHTML = `
      <h2 id="decision" tabindex="-1">${title}</h2>
      ${last ? `<div role="status" class="feedback ${last.outcome === 'Held for review' ? 'warn' : 'good'}">
        <b>${last.outcome}</b> · ${last.detail}</div>` : ''}
      ${run.done ? debrief(run) : run.due ? `
        <p>The practice time target has been reached. Send the lead your progress before continuing.</p>
        <p>${current.name} · ${run.completed} of ${current.steps.length} checks passed. Next task — ${step.phase}. Recovery remains open.</p>
        <button class="btn primary" id="escalate">Send simulated update</button>` : question(step)}`;
    if (run.done) el('replay').onclick = restart;
    else if (run.due) el('escalate').onclick = () => record('escalate');
    else bindForm(step);
    el('solution').innerHTML = current.steps.map((s, i) => `
      <li><b>${s.phase}</b><p>${s.guide}</p>
        <small>Expected result · ${s.effect}</small></li>`).join('');
    el('guide').open = run.done;
  }

  function restart() {
    if (!progress(current).done && !confirm('Clear this level’s decisions and restart?')) return;
    runs.set(current, []);
    save();
    render();
    el('decision').focus();
  }

  el('restart').onclick = restart;
  el('guide').ontoggle = () => {
    if (el('guide').open && !progress(current).done) {
      runs.get(current).push('solution');
      save();
      renderLog(progress(current));
    }
  };
  el('export').onclick = () => {
    const run = progress(current);
    const data = {
      type: 'Fictional browser practice', scenario: current.name, level: current.level,
      status: run.status, completedSteps: run.completed, totalSteps: current.steps.length,
      simulatedMinutes: run.minutes, targetMinutes: current.target, retries: run.retries,
      guidanceUsed: run.assisted, decisions: run.log
    };
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], {type: 'application/json'}));
    link.download = current.id + '-practice.json';
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };

  restore();
  render();
  return {
    select(scenario) {
      if (scenario) current = scenario;
      save();
      render();
    },
    currentId: () => current.id,
    link(name) {
      const scenario = scenarios.find(s => s.name === name);
      return scenario ? `<a class="btn" href="#${scenario.id}">Play · ${scenario.level}</a>` :
        '<span class="tag">Catalog preview</span>';
    }
  };
})();
