(() => {
  const KEYS = [['day', 'Today'], ['week', '7 days'], ['month', '30 days'], ['months', 'Months'], ['all', 'All time'], ['custom', 'Pick days']];
  const LABEL = { day: 'today', week: 'last 7 days', month: 'last 30 days', all: 'all time' };
  const time = m => { const h = Math.floor(m / 60), r = m % 60; return h && r ? `${h}h ${r}m` : h ? `${h}h` : `${r}m`; };
  const some = (n, one, many) => `${n} ${n === 1 ? one : many || one + 's'}`;
  const e = escapeHtml, n = v => +v || 0;
  const change = d => { if (!d.before) return ''; const gap = d.minutes - d.before; return gap ? `<span class="pg-gap ${gap > 0 ? 'up' : ''}">${icon('down')}${time(Math.abs(gap))} ${gap > 0 ? 'more' : 'less'} than before</span>` : '<span class="pg-gap">Same as before</span>'; };
  const chart = (rows, big) => { const top = Math.max(...rows.map(r => n(r.m)), 1), every = Math.max(1, Math.ceil(rows.length / (big ? 12 : 7))); return `<div class="pg-bars ${rows.length > 14 ? 'many' : ''}" role="img" aria-label="${e(rows.filter(r => r.m).map(r => `${r.l}: ${time(n(r.m))}`).join(', ') || 'Nothing timed')}">${rows.map((r, i) => `<span title="${e(r.l)}: ${time(n(r.m))}"><i class="${r.m && r.m === top ? 'top' : ''}" style="--v:${n(r.m) / top * 100};--n:${Math.min(i, 30)}"></i><small>${i % every ? '' : e(r.l)}</small></span>`).join('')}</div>`; };
  const tone = i => ['var(--accent)', 'var(--accent-2)', 'color-mix(in srgb, var(--accent) 48%, var(--ink))', 'color-mix(in srgb, var(--accent-2) 48%, var(--ink))'][i] || 'var(--muted)';
  const split = rows => `<div class="pg-split">${rows.map((s, i) => `<i style="--v:${n(s.percent) || 1};background:${tone(i)}"></i>`).join('')}</div><ul class="pg-keys">${rows.map((s, i) => `<li><i style="background:${tone(i)}"></i><span>${e(s.name)}</span><b>${time(n(s.minutes))}</b></li>`).join('')}</ul>`;
  const facts = d => [[some(n(d.active), 'day'), 'studied'], [some(n(d.streak), 'day'), 'streak'], d.cards ? [`${n(d.recall)}%`, `of ${some(n(d.cards), 'card')}`] : [n(d.sessions), d.sessions === 1 ? 'block' : 'blocks'], d.planned ? [`${n(d.kept)} of ${n(d.planned)}`, 'plans done'] : d.goal_percent != null ? [`${n(d.goal_percent)}%`, 'of goal'] : null].filter(Boolean);
  const wins = d => [[d.bosses, 'boss beaten', 'bosses beaten'], [d.duels, 'duel won', 'duels won'], [d.heists, 'vault cracked', 'vaults cracked']].filter(x => x[0]).map(x => `<span>${icon('star')}${some(n(x[0]), x[1], x[2])}</span>`).join('');

  function card(d, { own, name, big, still } = {}) {
    return `<div class="pg-card ${big ? 'big' : ''} ${still ? 'calm' : ''}"><div class="pg-top"><span class="pg-arch" style="--v:${Math.min(100, d.goal_percent ?? (d.minutes ? 60 : 0))}" aria-hidden="true"><i></i></span><div><small>${e(d.label)}</small><b>${time(n(d.minutes))}</b></div><em>Lv ${n(d.level?.level)}<small>${e(d.level?.name || '')}</small></em></div>
      ${change(d)}${chart(d.trend || [], big)}
      <dl>${facts(d).map(([a, b]) => `<div><dt>${b}</dt><dd>${a}</dd></div>`).join('')}</dl>
      ${big ? `${d.subjects?.length ? split(d.subjects) : ''}${d.part ? `<p class="pg-part">${icon('clock')}Studies most in the ${e(d.part.toLowerCase())}: ${n(d.share)}% of timed minutes.</p>` : ''}<div class="pg-wins">${wins(d)}</div><small class="muted">${e(d.dates)}</small>` : d.subjects?.length ? `<div class="pg-split">${d.subjects.map((s, i) => `<i style="--v:${n(s.percent) || 1};background:${tone(i)}"></i>`).join('')}</div><small class="pg-most">Mostly ${e(d.subjects[0].name)}</small>` : ''}
      ${name ? `<div class="pg-acts"><button type="button" class="btn btn--small" data-pg="open">See it all</button>${own ? '' : '<button type="button" class="btn btn--small btn--quiet" data-pg="back">Send mine</button>'}</div>` : ''}</div>`;
  }

  let box;
  function sheet(title, html) {
    if (!box) { box = document.createElement('dialog'); box.className = 'sheet pg-sheet'; box.setAttribute('aria-labelledby', 'pgTitle'); document.body.append(box); }
    box.innerHTML = `<div class="sheet-head"><h2 id="pgTitle" tabindex="-1" autofocus>${e(title)}</h2><button class="icon-btn" type="button" data-close aria-label="Close">${icon('x')}</button></div><div class="sheet-body">${html}</div>`;
    if (!box.open) box.showModal(); return $('.sheet-body', box);
  }
  function show(d, name) { sheet(`${name}’s progress`, card(d, { big: 1 })); }

  function picker(el, state, go) {
    const months = /^m\d+$/.test(state.period), kind = months ? 'months' : state.period, today = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
    el.innerHTML = `<div class="chips" role="group" aria-label="Period">${KEYS.map(([k, l]) => `<button type="button" class="chip" data-k="${k}" aria-pressed="${k === kind}">${l}</button>`).join('')}</div><div class="pg-when" ${kind === 'months' || kind === 'custom' ? '' : 'hidden'}>${kind === 'custom' ? `<label>From <input type="date" name="from" max="${today}" value="${e(state.from || '')}"></label><label>To <input type="date" name="to" max="${today}" value="${e(state.to || today)}"></label>` : `<label>How many months? <input type="range" min="2" max="12" value="${months ? state.period.slice(1) : 3}" aria-label="Months"><output>${months ? state.period.slice(1) : 3}</output></label>`}</div>`;
    el.onclick = ev => { const b = ev.target.closest('[data-k]'); if (!b) return; const k = b.dataset.k; state.period = k === 'months' ? 'm3' : k; if (k === 'custom' && !state.from) { state.to = today; state.from = new Date(Date.now() - 13 * 864e5).toISOString().slice(0, 10); } picker(el, state, go); go(); };
    let slow; const range = $('[type=range]', el);
    if (range) range.oninput = () => { $('output', el).textContent = range.value; state.period = 'm' + range.value; clearTimeout(slow); slow = setTimeout(go, 220); };
    $$('[type=date]', el).forEach(i => { i.onchange = () => { state[i.name] = i.value; if (state.from && state.to) go(); }; });
  }
  const query = s => new URLSearchParams({ period: s.period, ...(s.period === 'custom' ? { from: s.from || '', to: s.to || '' } : {}) });
  const asked = {};
  async function get(url, lane) { const mine = asked[lane] = (asked[lane] || 0) + 1, r = await fetch(url), d = await r.json().catch(() => ({})); if (mine !== asked[lane]) return null; if (!r.ok) throw Object.assign(new Error(), { why: d.error }); return d; }

  async function share({ period = 'week', from, to: name, chat, last } = {}) {
    const state = { period, from, to: last, subjects: true, hours: true }, chosen = new Set(chat ? [`c${chat}`] : []);
    const body = sheet(chat ? `Share with ${name}` : 'Share your progress', `<form class="pg-share"><div data-pick></div><div class="pg-preview" aria-live="polite"><i class="dots"><i></i><i></i><i></i></i></div>
      <div class="pg-hide"><label class="switch">Show my subjects <input type="checkbox" name="subjects" checked></label><label class="switch">Show when I study <input type="checkbox" name="hours" checked></label></div>
      ${chat ? '' : `<div class="pg-who"><div class="search-box">${icon('search')}<input type="search" placeholder="Find a person or group" aria-label="Find a person or group"></div><div class="pg-people" role="group" aria-label="Send to"></div></div>`}
      <input class="input" name="words" maxlength="500" placeholder="Add a message (optional)" aria-label="Message">
      <button class="btn btn--main" ${chat ? '' : 'disabled'}>${icon('send')}<span>Send</span></button></form>`);
    const form = $('form', body), send = $('.btn--main', form);
    const draw = async () => {
      send.disabled = true;
      try { const q = query(state); q.set('card', 1); if (!state.subjects) q.set('subjects', 0); if (!state.hours) q.set('hours', 0); const d = await get('/api/progress/?' + q, 'share'); if (!d) return; $('.pg-preview', form).innerHTML = card(d, { big: 1 }); send.disabled = !chosen.size; }
      catch (err) { $('.pg-preview', form).innerHTML = `<p class="muted">${e(err.why || 'Your numbers did not load. Check your connection.')}</p>`; }
    };
    picker($('[data-pick]', form), state, draw); draw();
    ['subjects', 'hours'].forEach(k => { form[k].onchange = () => { state[k] = form[k].checked; draw(); }; });
    if (!chat) {
      const listing = $('.pg-people', form), find = $('[type=search]', form); let rows = [];
      const fill = () => { const q = find.value.trim().toLowerCase(), got = rows.filter(r => chosen.has(r.to) || r.name.toLowerCase().includes(q)).slice(0, 40); listing.innerHTML = got.map(r => `<button type="button" data-to="${r.to}" aria-pressed="${chosen.has(r.to)}">${r.face ? `<img src="${e(r.face)}" alt="">` : `<span class="pg-group">${icon('users')}</span>`}<span>${e(r.name)}${r.note ? `<small>${e(r.note)}</small>` : ''}</span><i>${icon('check')}</i></button>`).join('') || `<p class="muted">${rows.length ? 'Nobody by that name.' : 'Start a chat or follow someone, and they show up here.'}</p>`; };
      fetch('/api/progress/people/').then(r => r.json()).then(d => { rows = d.rows; const want = (name || '').toLowerCase(); if (want) { const hit = rows.find(r => r.name.toLowerCase() === want) || rows.find(r => r.name.toLowerCase().includes(want)); if (hit) { chosen.add(hit.to); rows = [hit, ...rows.filter(r => r !== hit)]; send.disabled = !$('.pg-preview .pg-card', form); } else find.value = name; } fill(); }).catch(() => { listing.innerHTML = '<p class="muted">Your chats did not load.</p>'; });
      find.oninput = fill;
      listing.onclick = ev => { const b = ev.target.closest('[data-to]'); if (!b) return; const id = b.dataset.to; if (chosen.has(id)) chosen.delete(id); else if (chosen.size >= 5) return showToast('Up to 5 chats at once.'); else chosen.add(id); b.setAttribute('aria-pressed', chosen.has(id)); send.disabled = !chosen.size; $('span', send).textContent = chosen.size > 1 ? `Send to ${chosen.size}` : 'Send'; };
    }
    form.onsubmit = async ev => {
      ev.preventDefault(); if (send.disabled) return; send.disabled = true;
      try {
        const q = Object.fromEntries(query(state));
        const x = await post('/api/progress/share/', { period: q.period, from: q.from || '', words: form.words.value, subjects: state.subjects ? 1 : 0, hours: state.hours ? 1 : 0, to_day: q.to || '', to: [...chosen].join(',') });
        box.close(); celebrate(); showToast(chosen.size > 1 ? `Sent to ${chosen.size} chats` : 'Progress sent', 'success');
        if (!chat && x.chats.length === 1 && location.pathname !== '/progress/') location.href = `/chat/${x.chats[0]}/`;
      } catch (err) { send.disabled = false; showToast(err.why || 'That did not send. Try again.', 'error'); }
    };
  }
  const pdf = (s, place) => { const q = query(s); q.set('place', place || root.dataset.place); return '/progress/pdf/?' + q; };
  const phrase = p => LABEL[p] || (/^m\d+$/.test(p) ? `last ${p.slice(1)} months` : 'those days');
  window.Progress = { card, show, share, pdf, picker, query, get, time, chart, split, phrase };

  const page = $('#progressPage'); if (!page) return;
  const url = new URLSearchParams(location.search), state = { period: page.dataset.key, from: url.get('from') || '', to: url.get('to') || '' }, out = $('#pgOut'), save = $('#pgPdf'), names = { hour: 'hour by hour', day: 'day by day', week: 'week by week', month: 'month by month', year: 'year by year' };
  const ring = (v, big, small) => `<div class="pg-ring"><svg viewBox="0 0 80 80" aria-hidden="true"><circle cx="40" cy="40" r="33"/><circle class="on" cx="40" cy="40" r="33" pathLength="100" style="--v:${Math.min(100, v || 0)}"/></svg><b>${big}</b><span>${small}</span></div>`;
  const line = (name, v, text) => `<div class="hbar"><span style="overflow-wrap:anywhere">${e(name)}</span><span class="meter"><i style="--v:${v}"></i></span><span>${text}</span></div>`;
  async function load() {
    const q = query(state); history.replaceState(null, '', '?' + q); out.classList.add('busy'); save.href = pdf(state);
    try {
      const d = await get('/api/progress/?' + q, 'page'); if (!d) return; const peak = Math.max(...d.weekday.map(w => w.minutes), 1);
      out.innerHTML = `<section class="pg-hero"><div><small>${e(d.dates)}</small><b class="pg-huge">${time(d.minutes)}</b>${change(d)}</div><dl class="numbers"><div><dt>Days studied</dt><dd>${d.active} <small>of ${d.days}</small></dd></div><div><dt>Focus blocks</dt><dd>${d.sessions}</dd></div><div><dt>Cards reviewed</dt><dd>${d.cards}</dd></div><div><dt>Streak now</dt><dd>${d.streak} <small>${d.streak === 1 ? 'day' : 'days'}</small></dd></div></dl></section>
        <section class="panel"><h2>Study time, ${names[d.unit]}</h2>${chart(d.trend.map(b => ({ l: b.short || b.label, m: b.minutes })), 1)}</section>
        <div class="ins-grid"><section class="panel"><h2>By subject</h2>${d.subjects.length ? split(d.subjects.slice(0, 8)) : '<p class="muted">No timed study in this period.</p>'}</section>
        <section class="panel"><h2>What stands out</h2><ul class="pg-notes">${d.notes.map(t => `<li>${e(t)}</li>`).join('')}</ul></section>
        <section class="panel"><h2>Results</h2><div class="pg-rings">${ring(d.recall, d.recall === null ? '0' : d.recall + '%', d.recall === null ? 'no cards reviewed' : 'cards remembered')}${ring(d.kept_percent, `${d.kept}/${d.planned}`, 'plans finished')}${d.goal_percent === null ? '' : ring(d.goal_percent, d.goal_percent + '%', 'of your goal')}</div><div class="pg-wins">${wins(d)}</div></section>
        <section class="panel"><h2>Days of the week</h2>${d.weekday.map(w => line(w.name, w.minutes / peak * 100, time(w.minutes))).join('')}</section></div>
        ${d.decks.length ? `<section class="panel"><h2>Flashcard decks</h2>${d.decks.map(k => line(k.name, k.recall, k.recall + '%')).join('')}</section>` : ''}
        ${d.log.length ? `<section class="panel"><h2>Sessions</h2><div class="pg-log">${d.log.slice(0, 40).map(r => `<div><time>${e(r.day)}<small>${e(r.time)}</small></time><span><b>${e(r.subject)}</b><small>${e(r.title || 'Focus block')}</small></span><b>${time(r.minutes)}</b></div>`).join('')}</div>${d.log.length + d.more > 40 ? '<p class="muted">The PDF has the full list.</p>' : ''}</section>` : ''}`;
    } catch (err) { out.innerHTML = `<div class="empty"><h3>That did not load</h3><p>${e(err.why || 'Check your connection and try again.')}</p></div>`; }
    out.classList.remove('busy');
  }
  picker($('#pgPick'), state, load); load();
  $('#pgShare').onclick = () => share({ period: state.period, from: state.from, last: state.to });
  save.addEventListener('click', () => { save.href = pdf(state); showToast('Making your PDF. It lands in your downloads.', 'success'); });
  if (url.get('share')) $('#pgShare').click();
})();
