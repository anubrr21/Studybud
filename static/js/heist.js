(() => {
  let s = JSON.parse($('#heistData').textContent), skew = s.now - Date.now(), joined = false, shown = '';
  const me = +document.body.dataset.user, base = `/heist/${s.id}/`, vault = $('#vault'), esc = escapeHtml, now = () => Date.now() + skew, mine = () => s.crew.find(c => c.me);
  $('#bolts').innerHTML = Array.from({ length: 12 }, (_, i) => `<circle cx="${160 + Math.cos(i / 6 * Math.PI) * 118}" cy="${160 + Math.sin(i / 6 * Math.PI) * 118}" r="7" fill="#c9c1f3"/>`).join('');
  const take = d => { s = d; skew = d.now - Date.now(); draw(); };
  const act = async (what, data) => { try { take(await post(`${base}${what}/`, data)); } catch (e) { showToast(e.why || 'That did not work. Try again.', 'warning'); } };
  const refresh = async () => { try { take(await (await fetch(`${base}state/`)).json()); } catch { } };

  function follow() {
    if (s.state !== 'running' || !mine() || joined) return;
    joined = true; const ends = s.ends - skew, left = Math.round((ends - Date.now()) / 1000), f = Focus.get();
    store.set('sb-heist', { id: s.id, ends });
    if (left > 5 && !(f?.ends && f.phase === 'work' && Math.abs(f.ends - ends) < 4000)) Focus.set({ work: 25, rest: 5, subject: '', plan: '', round: 1, ...f, phase: 'work', total: s.minutes * 60, left, ends });
    navigator.wakeLock?.request('screen').catch(() => {});
  }
  function crew() {
    const box = $('#crew'), old = Object.fromEntries($$('.fighter', box).map(el => [el.dataset.id, el]));
    box.replaceChildren(...s.crew.map(c => {
      const el = old[c.id] || Object.assign(document.createElement('div'), { className: 'fighter' }); el.dataset.id = c.id;
      if (!old[c.id]) el.innerHTML = '<span class="charge"></span><span class="face-b"></span><b></b><small></small>';
      const face = $('.face-b', el); if (JSON.stringify(face.look) !== JSON.stringify(c.buddy)) Buddy.draw(face, c.buddy);
      $('b', el).textContent = c.me ? 'You' : c.name; $('small', el).textContent = s.roles[c.role].name;
      const tag = $('.charge', el); tag.hidden = !(c.away || (s.state === 'waiting' && !c.ready)); tag.textContent = c.away ? 'Left the app!' : 'Not here'; el.classList.toggle('is-away', c.away); return el;
    }));
  }
  function controls() {
    const m = mine(), role = m && s.roles[m.role], key = [s.state, s.crew.map(c => c.id + c.role + c.ready + c.used).join(), s.frozen > now()].join('|'); if (key === shown) return; shown = key;
    const box = $('#controls');
    if (s.state === 'waiting') {
      const taken = Object.fromEntries(s.crew.map(c => [c.role, c]));
      box.innerHTML = `<div class="roles">${Object.entries(s.roles).map(([k, r]) => `<button type="button" data-role="${k}" aria-pressed="${taken[k]?.me || false}" ${taken[k] && !taken[k].me ? 'disabled' : ''}><b>${r.name}</b><span>${r.does}</span><small>${taken[k] ? taken[k].me ? 'You' : esc(taken[k].name) : 'Open'}</small></button>`).join('')}</div>
        ${s.host === me ? `<button class="btn btn--main" id="start" ${s.crew.filter(c => c.ready).length < 2 || !m ? 'disabled' : ''}>Start the heist</button>` : ''}${m ? '<button class="btn btn--quiet" id="leave">Give up your role</button>' : ''}<p class="muted">${s.host === me ? 'You start it when at least two of you are here with a role.' : 'The host starts it when everyone is ready.'} Keep StudyBuddy open for the whole job. Leaving for up to ${s.grace} seconds is fine.</p>`;
    } else if (s.state === 'running') box.innerHTML = m ? `${role.button ? `<button class="btn btn--main" id="power" ${m.used ? 'disabled' : ''}>${m.used ? 'Trick used' : role.button}</button>` : ''}<p class="muted">You’re the ${role.name}. ${role.does} Your focus timer is running, so these minutes count for everything else too.</p>` : '<p class="muted">This job already started. Catch the next one.</p>';
    else box.innerHTML = `<a class="btn btn--main" href="/heists/">Plan another</a>${s.state === 'won' ? '<a class="btn" href="/buddy/">Open the wardrobe</a>' : ''}<p class="muted">${s.state === 'won' ? 'Cracked vaults unlock the bandit mask, then the fedora, then the diamond.' : 'You got caught, but every minute you studied still counts.'}</p>`;
    $$('[data-role]', box).forEach(b => { b.onclick = () => act('join', { role: b.dataset.role }); });
    $('#start')?.addEventListener('click', () => act('start')); $('#leave')?.addEventListener('click', () => act('leave')); $('#power')?.addEventListener('click', async () => { await act('power'); Buddy.act($(`.fighter[data-id="${me}"] .face-b`), 'cheer'); });
  }
  function tick() {
    const total = s.minutes * 60000, gone = Math.max(0, Math.min(total, now() - s.starts)), run = s.state === 'running', part = s.state === 'won' ? 1 : run ? gone / total : s.state === 'lost' ? .5 : 0;
    $('#dial').setAttribute('stroke-dasharray', `${part * 100} 100`); vault.style.setProperty('--turn', `${part * 1080}deg`);
    $('#clock').textContent = s.state === 'won' ? '' : run ? (now() < s.starts ? Math.ceil((s.starts - now()) / 1000) : Focus.clock(Math.ceil((s.ends - now()) / 1000))) : `${s.minutes}:00`;
    const gone_ = s.crew.filter(c => c.away); $('#line').textContent = s.state === 'won' ? 'Cracked. Everyone got out.' : s.state === 'lost' ? 'The alarm went off. You’ve been caught.' : !run ? 'Pick a role to join the crew.' : s.frozen > now() ? `Alarm frozen for ${Math.ceil((s.frozen - now()) / 1000)} seconds.` : gone_.length ? `${gone_.map(c => c.me ? 'You' : c.name).join(' and ')} left the app. The alarm is climbing.` : 'Quiet. Keep working.';
    if (run && now() > s.ends + 700 && !tick.asked) { tick.asked = 1; setTimeout(() => { tick.asked = 0; refresh(); }, 600 + Math.random() * 600); }
  }
  function draw() {
    const before = vault.dataset.state; vault.dataset.state = s.state; vault.classList.toggle('alert', s.state === 'running' && s.crew.some(c => c.away));
    const pct = Math.min(100, s.alarm / s.limit * 100); $('#alarm').style.setProperty('--v', pct); $('#alarmText').textContent = `${Math.round(pct)}%`;
    crew(); controls(); tick(); follow();
    if (before && before !== s.state) { if (s.state === 'won') { store.set('sb-heist', null); celebrate(); setTimeout(celebrate, 800); $$('.face-b', $('#crew')).forEach((f, i) => setTimeout(() => Buddy.act(f, 'cheer'), i * 130)); } if (s.state === 'lost') { store.set('sb-heist', null); $$('.face-b', $('#crew')).forEach(f => Buddy.act(f, 'sad')); } }
  }
  Live.on('heist', d => { if (d.id === s.id) refresh(); }); Live.on('open', d => { if (d.again) refresh(); });
  document.addEventListener('heist-state', e => { if (e.detail.id === s.id) take(e.detail); });
  setInterval(tick, 500); setInterval(() => { if (document.hidden) return; if (s.state === 'waiting' && mine()) act('here'); else if (s.state === 'waiting' || (s.state === 'running' && s.crew.some(c => c.away))) refresh(); }, 6000);
  draw(); if (s.state === 'waiting' && mine()) act('here');
})();
