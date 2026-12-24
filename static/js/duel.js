(() => {
  let s = JSON.parse($('#duelData').textContent), skew = s.now - Date.now(), busy = false, shown = -2, phase = '', readied = false, waiting, finishing = false, hide = [], liveScore = null, liveCombo = 0, lastMine = 0;
  const stage = $('#stage'), esc = escapeHtml, now = () => Date.now() + skew, base = `/duel/${s.id}/`;
  const names = { fifty: ['50:50', 'Removes two wrong answers'], double: ['Double', 'Next right answer counts twice'], time: ['+8 sec', 'Adds eight seconds'] };
  const left = () => Math.max(0, s.me.start + s.length + (s.me.extra || 0) - now());
  const take = d => { s = { ...d, result: undefined }; skew = s.now - Date.now(); if (s.them.score >= (liveScore ?? 0)) liveScore = null; };
  const theirs = () => {
    if (!s.them.start) return 0;
    if (s.me.start && Math.abs(s.me.start - s.them.start) > 1500 && !s.me.over) return (s.them.log || []).filter(([at]) => at <= now() - s.me.start).at(-1)?.[1] || 0;
    return Math.max(liveScore ?? 0, s.them.score || 0);
  };
  function heads() {
    const box = (el, p, score, note) => {
      if (!el.firstChild) { el.innerHTML = '<span class="b"></span><div><b class="n"></b><strong class="num"></strong><small></small></div>'; Buddy.draw($('.b', el), p.buddy); $('.n', el).textContent = p.name; }
      $('strong', el).textContent = score.toLocaleString(); $('small', el).textContent = note;
    };
    box($('#meBox'), { ...s.me, name: 'You' }, s.me.score || 0, s.me.combo >= 3 ? `${s.me.combo} in a row` : '');
    const replay = s.me.start && s.them.start && Math.abs(s.me.start - s.them.start) > 1500 && !s.me.over;
    box($('#themBox'), s.them, theirs(), replay ? 'their run, replayed' : liveCombo >= 3 && !s.them.over ? `${liveCombo} in a row` : s.them.over ? 'finished' : '');
    const total = (s.me.score || 0) + theirs(); $('#duel').style.setProperty('--lead', total ? (s.me.score || 0) / total * 100 : 50);
  }
  async function send(what, data) { const d = await post(base + what + '/', data); return d; }
  async function go(alone) {
    try { take(await send('go', { alone: alone ? 1 : 0 })); readied = !s.me.start; clearInterval(waiting); if (readied) waiting = setInterval(() => send('go', {}).then(d => { take(d); draw(); }).catch(() => {}), 15000); draw(); }
    catch { showToast('That did not work. Check your connection.', 'error'); }
  }
  function lobby() {
    const played = s.them.start;
    stage.innerHTML = `<div class="duel-lobby"><h2>${esc(s.title)}</h2><p>${played ? `${esc(s.them.name)} already played. Their run is replayed next to yours, second by second.` : readied ? `Waiting for ${esc(s.them.name)} to get ready…` : 'Answer as many as you can in 60 seconds. Fast answers and streaks score more.'}</p>
      <ul>${Object.values(names).map(([n, d]) => `<li><b>${n}</b>${d}</li>`).join('')}</ul>
      <div class="row wrap" style="justify-content:center">${played ? '<button class="btn btn--main" data-alone>Beat their score</button>' : readied ? '<button class="btn" data-alone>Play now, they can answer later</button>' : `<button class="btn btn--main" data-ready>I’m ready</button><button class="btn btn--quiet" data-alone>Play now, they can answer later</button>`}</div>${s.them.ready && !readied && !played ? `<p class="good">${esc(s.them.name)} is ready and waiting.</p>` : ''}</div>`;
    $('[data-ready]', stage)?.addEventListener('click', () => go(false)); $('[data-alone]', stage)?.addEventListener('click', () => go(true));
  }
  function ask() {
    const q = s.question; if (!q || shown === q.i) return; shown = q.i; hide = [];
    stage.innerHTML = `<div class="duel-q"><p class="duel-ask">${esc(q.q)}</p><div class="duel-options">${q.options.map((o, i) => `<button type="button" data-pick="${i}"><kbd>${i + 1}</kbd><span>${esc(o)}</span></button>`).join('')}</div><div class="duel-powers">${Object.entries(names).map(([k, [n, d]]) => `<button type="button" class="chip" data-power="${k}" title="${d}" ${s.me.used.includes(k) ? 'disabled' : ''}>${n}</button>`).join('')}</div></div>`;
  }
  async function answer(i) {
    const b = $(`[data-pick="${i}"]`, stage); if (busy || !b || b.disabled || !s.question) return;
    busy = true; b.classList.add('picked'); const at = s.question.i;
    try {
      const d = await send('answer', { i: at, pick: i }), r = d.result; if (!r) { take(d); return draw(); }
      $$('[data-pick]', stage).forEach((x, n) => { x.disabled = true; x.classList.toggle('right', n === r.answer); x.classList.toggle('wrong', n === i && !r.right); });
      take(d); heads(); Buddy.act($('#meBox .b'), r.right ? (s.me.combo >= 3 ? 'cheer' : 'hop') : 'sad');
      if (r.right) { const f = document.createElement('b'); f.className = 'points'; f.textContent = `+${r.points}`; $('#meBox').append(f); setTimeout(() => f.remove(), 900); }
      await new Promise(ok => setTimeout(ok, r.right ? 260 : 800));
    } catch { showToast('That answer did not go through. Try again.', 'error'); b.classList.remove('picked'); }
    finally { busy = false; draw(); }
  }
  async function power(k) {
    if (busy) return; busy = true;
    try { const d = await send('power', { power: k }); take(d.state); if (d.hide) d.hide.forEach(n => { const b = $(`[data-pick="${n}"]`, stage); b.disabled = true; b.classList.add('gone'); }); const b = $(`[data-power="${k}"]`, stage); b.disabled = true; if (k !== 'fifty') b.classList.add('active'); heads(); }
    catch { } finally { busy = false; }
  }
  function over() {
    const line = !s.done ? `You scored ${s.me.score.toLocaleString()}` : s.won === null ? 'A draw' : s.won ? 'You won' : `${esc(s.them.name)} won`;
    stage.innerHTML = `<div class="duel-lobby"><h2 class="duel-result">${line}</h2><p>${s.done ? '' : s.them.start && !s.them.over ? `${esc(s.them.name)} is still playing…` : `${esc(s.them.name)} hasn’t played yet. We’ll tell you when they do.`}</p>
      <div class="duel-table"><span></span><b>You</b><b>${esc(s.them.name)}</b>${[['Right', 'right'], ['Wrong', 'wrong'], ['Longest streak', 'best']].map(([t, k]) => `<span>${t}</span><span class="num">${s.me[k]}</span><span class="num">${s.done ? s.them[k] : '…'}</span>`).join('')}</div>
      <div class="row wrap" style="justify-content:center">${$('#again').deck.value && s.done ? '<button class="btn btn--main" data-again>Rematch</button>' : ''}<a class="btn btn--quiet" href="/duels/">All duels</a></div></div>`;
    $('[data-again]', stage)?.addEventListener('click', () => $('#again').submit());
    if (s.done && s.won && lastMine) celebrate();
    Buddy.act($('#meBox .b'), s.done && s.won === false ? 'sad' : 'cheer');
  }
  function draw() {
    const next = !s.me.start ? 'lobby' : s.me.over ? `over${s.done}${!!s.them.over}` : now() < s.me.start ? 'count' : 'play';
    heads();
    if (next === 'lobby') lobby(); else clearInterval(waiting);
    if (next === 'play') { if (phase !== 'play') lastMine = 1; ask(); }
    if (next.startsWith('over') && next !== phase) over();
    if (next === 'count' && phase !== 'count') stage.innerHTML = '<p class="duel-count num"></p>';
    phase = next;
  }
  async function sync() { try { take(await (await fetch(base + 'state/')).json()); draw(); } catch { } }
  setInterval(() => {
    const c = $('#clock');
    if (phase === 'count') { const n = Math.ceil((s.me.start - now()) / 1000), el = $('.duel-count'); c.textContent = '60'; if (n > 0 && el) { if (el.textContent !== String(n)) { el.textContent = n; if (!isStill()) el.animate([{ transform: 'scale(1.6)', opacity: 0 }, { transform: 'none', opacity: 1 }], 300); } } else if (n <= 0) { phase = ''; if (s.question) draw(); else sync(); } }
    else if (phase === 'play') { const t = left(); c.textContent = Math.ceil(t / 1000); c.classList.toggle('low', t < 10000); heads(); if (!t && !finishing) { finishing = true; $$('[data-pick], [data-power]', stage).forEach(b => { b.disabled = true; }); setTimeout(() => { finishing = false; sync(); }, 1700); } }
    else c.textContent = phase.startsWith('over') ? '' : '60';
  }, 200);
  setInterval(() => { if (phase.startsWith('over') && !s.done) sync(); }, 5000);
  stage.onclick = e => { const p = e.target.closest('[data-pick]'), w = e.target.closest('[data-power]'); if (p) answer(+p.dataset.pick); if (w) power(w.dataset.power); };
  document.addEventListener('keydown', e => { if (phase === 'play' && /^[1-4]$/.test(e.key) && !document.querySelector('dialog[open]')) answer(+e.key - 1); });
  Live.on('duel', d => {
    if (d.id !== s.id) return;
    if (d.what === 'score') { liveScore = d.score; liveCombo = d.combo; heads(); if (d.over && s.me.over) sync(); if (Math.abs((s.me.start || 0) - (s.them.start || 0)) < 1500) Buddy.act($('#themBox .b'), d.right ? 'hop' : 'sad'); }
    else sync();
  });
  Live.on('open', d => { if (d.again) sync(); });
  draw();
})();
