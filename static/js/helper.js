(() => {
  const uid = document.body.dataset.user, openers = $$('[data-helper]'), OPEN = 'sb-helper-open';
  const talker = window.SpeechRecognition || window.webkitSpeechRecognition, voice = 'speechSynthesis' in window;
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const keep = (k, v) => { try { return v === undefined ? sessionStorage.getItem(k) : v === null ? sessionStorage.removeItem(k) : sessionStorage.setItem(k, v); } catch { return null; } };
  let el, list, box, sky, look, asks = [], busy = false, loaded = false, aloud = false, ears = null, last = null, back = null, watcher = null;

  const rich = text => escapeHtml(text).split(/\n{2,}/).map(p => `<p>${p.replace(/\n/g, '<br>').replace(/\*\*(.+?)\*\*/g, '<b>$1</b>')}</p>`).join('');
  const link = l => `<a class="hp-link" href="${escapeHtml(l.url)}">${icon(l.icon || 'right')}<span>${escapeHtml(l.title)}</span>${icon('right')}</a>`;
  const safe = url => /^\/(?!\/)/.test(url || '') ? url : '/';
  const near = iso => { const d = new Date(iso + 'T00:00'), t = new Date(); t.setHours(0, 0, 0, 0); const n = Math.round((d - t) / 864e5); return n === 0 ? 'Today' : n === 1 ? 'Tomorrow' : d.toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' }); };

  function build() {
    if (el) return;
    el = document.createElement('aside');
    el.className = 'helper'; el.id = 'helper'; el.setAttribute('role', 'dialog'); el.setAttribute('aria-label', 'StudyBuddy helper'); el.inert = true;
    el.innerHTML = `<div class="hp-top"><canvas aria-hidden="true"></canvas><div class="hp-grip" aria-hidden="true"></div>
        <div class="hp-tools">${voice ? `<button class="icon-btn" data-aloud aria-pressed="false" aria-label="Read answers aloud" title="Read answers aloud">${icon('mute')}</button>` : ''}<button class="icon-btn" data-tour aria-label="Take the tour" title="Take the tour">${icon('flag')}</button><button class="icon-btn" data-wide aria-label="Make it bigger" title="Make it bigger">${icon('expand')}</button><button class="icon-btn" data-wipe aria-label="Clear this conversation" title="Clear this conversation">${icon('trash')}</button><button class="icon-btn" data-shut aria-label="Close" title="Close">${icon('x')}</button></div>
        <div class="hp-hello"><button class="hp-buddy" type="button" aria-label="Say hi to your Buddy"></button><div><h2></h2><p></p></div></div></div>
      <div class="hp-list" role="log" aria-live="polite" aria-relevant="additions" tabindex="0"></div>
      <button class="hp-down" type="button" aria-label="Newest message" hidden>${icon('down')}</button>
      <form class="hp-form" autocomplete="off"><div class="hp-more" role="listbox" id="hpMore" hidden></div><div class="hp-in">${talker ? `<button class="icon-btn" type="button" data-mic aria-pressed="false" aria-label="Speak your question" title="Speak your question">${icon('mic')}</button>` : ''}<textarea rows="1" maxlength="500" placeholder="Ask me anything" aria-label="Your question" role="combobox" aria-expanded="false" aria-controls="hpMore" aria-autocomplete="list"></textarea><button class="hp-send" aria-label="Send">${icon('send')}</button></div></form>`;
    document.body.append(el);
    list = $('.hp-list', el); box = $('textarea', el);
    if (keep('sb-helper-wide')) el.classList.add('wide');
    wire();
    new MutationObserver(() => { if (el.classList.contains('open')) paint(); }).observe(root, { attributeFilter: ['data-place'] });
  }
  function paint() {
    sky?.stop(); sky = StudyScene.start($('canvas', el), root.dataset.place, { still: isStill, active: () => el.classList.contains('open') });
  }
  async function dress(mood) {
    look ||= (await Buddy.looks([uid]))[uid]; if (!look) return;
    const spot = $('.hp-buddy', el); Buddy.draw(spot, { ...look, m: mood || (look.m === 'new' ? 'calm' : look.m) }); spot.classList.add('hp-buddy');
  }
  const act = name => Buddy.act($('.hp-buddy', el), name);

  function open(question) {
    build();
    if (!el.classList.contains('open')) {
      back = document.activeElement; el.inert = false; el.classList.add('open'); root.classList.add('helping'); keep(OPEN, '1');
      openers.forEach(b => { b.setAttribute('aria-expanded', 'true'); b.classList.remove('fresh'); }); store.set('sb-asked', 1);
      paint(); dress(); setTimeout(() => act('hop'), 260);
      if (window.CloseWatcher && matchMedia('(pointer: coarse)').matches) { watcher = new CloseWatcher(); watcher.onclose = () => { watcher = null; close(); }; }
    }
    const ready = loaded ? Promise.resolve() : fetchAll();
    if (typeof question === 'string') ready.then(() => send(question));
    if (matchMedia('(pointer: fine)').matches) setTimeout(() => box.focus(), 80);
  }
  function close(quiet) {
    if (!el?.classList.contains('open')) return;
    el.classList.remove('open'); root.classList.remove('helping'); el.inert = true; keep(OPEN, null);
    openers.forEach(b => b.setAttribute('aria-expanded', 'false'));
    stopEars(); if (voice) speechSynthesis.cancel(); sky?.stop(); sky = null; watcher?.destroy(); watcher = null;
    if (quiet !== true && back?.isConnected) back.focus({ preventScroll: true });
  }

  async function fetchAll() {
    list.innerHTML = '<div class="hp-wait"><i></i><i></i><i></i></div>';
    try {
      const res = await fetch('/api/helper/?page=' + encodeURIComponent(location.pathname)); if (!res.ok || res.redirected) throw 0;
      const d = await res.json(); loaded = true; asks = [...new Set(d.asks)];
      list.innerHTML = '';
      $('.hp-hello h2', el).textContent = d.welcome.hello; $('.hp-hello p', el).textContent = 'What can I help with?';
      d.notes.forEach(n => n.mine ? mine(n.text, 1) : theirs(n, 1));
      el.classList.toggle('talking', d.notes.length > 0);
      starter(d); down(true);
    } catch { list.innerHTML = `<div class="hp-start"><p>I couldn’t load. Check your connection.</p><button class="hp-chip" data-again>Try again</button></div>`; }
  }
  function starter(d) {
    const s = document.createElement('div'); s.className = 'hp-start';
    s.innerHTML = `<p>${escapeHtml(d.welcome.line)}</p>${link(d.welcome.link)}<div class="hp-chips">${d.welcome.chips.map(c => `<button class="hp-chip" data-say="${escapeHtml(c)}">${escapeHtml(c)}</button>`).join('')}</div>`;
    if (d.can_more) s.insertAdjacentHTML('beforeend', `<div class="hp-more-card"><label class="switch"><span><b>Smarter answers</b><small>For harder questions, your question, our last few messages and a few study facts (such as your streak, plans, exam subjects and matching flashcards) go to an outside service that writes the reply. If it’s busy, a backup service gets just your question; it may keep that to improve its products, and people there may read it. Your email, username and chats are never added. Don’t type private things.</small></span><input type="checkbox" data-more ${d.more ? 'checked' : ''}></label></div>`);
    list.append(s);
  }

  const atEnd = () => list.scrollHeight - list.scrollTop - list.clientHeight < 90;
  function down(now) { list.scrollTo({ top: list.scrollHeight, behavior: now || isStill() ? 'auto' : 'smooth' }); }
  function add(node, old) { const stick = old || atEnd() || node.classList.contains('mine'); if (!old) list.querySelectorAll('.hp-chips.after').forEach(c => c.remove()); list.append(node); if (stick) down(old); }
  function mine(text, old) {
    const m = document.createElement('div'); m.className = 'hp-msg mine' + (old ? ' old' : '');
    m.innerHTML = `<button type="button" title="Ask this again, or change it" aria-label="Edit this question">${escapeHtml(text)}</button>`; add(m, old); return m;
  }
  function weave(node) {
    if (isStill()) return 0;
    const walk = document.createTreeWalker(node, NodeFilter.SHOW_TEXT), texts = []; while (walk.nextNode()) texts.push(walk.currentNode);
    let n = 0;
    texts.forEach(t => { const f = document.createDocumentFragment(); t.data.split(/(\s+)/).forEach(w => { if (!w.trim()) return f.append(w); const s = document.createElement('span'); s.className = 'w'; s.style.setProperty('--n', n++); s.textContent = w; f.append(s); }); t.replaceWith(f); });
    return Math.min(1600, n * 26);
  }

  function theirs(n, old) {
    const m = document.createElement('div'); m.className = 'hp-msg theirs' + (old ? ' old' : ''); m.dataset.id = n.id; m.said = n.text;
    m.innerHTML = `<div class="hp-bubble">${rich(n.text)}${n.note ? `<p class="hp-note">${escapeHtml(n.note)}</p>` : ''}</div>`;
    const slow = old ? 0 : weave($('.hp-bubble', m));
    const rest = document.createElement('div'); rest.className = 'hp-rest'; rest.style.setProperty('--wait', slow + 'ms');
    const made = n.card && CARDS[n.card.kind]?.(n.card, old, n); if (made) rest.append(made);
    const moves = (n.links || []).map(link).join('') + (n.show && n.kind !== 'go' ? `<button class="hp-link show" data-show="${escapeHtml(n.show)}">${icon('eye')}<span>Show me where</span></button>` : '');
    if (moves) rest.insertAdjacentHTML('beforeend', `<div class="hp-links">${moves}</div>`);
    rest.insertAdjacentHTML('beforeend', `<div class="hp-tail"><button data-copy aria-label="Copy" title="Copy">${icon('copy')}</button>${voice ? `<button data-hear aria-label="Read it aloud" title="Read it aloud">${icon('play')}</button>` : ''}<button class="up" data-vote="1" aria-pressed="${n.vote === 1}" aria-label="Good answer" title="Good answer">${icon('heart')}</button><button data-vote="-1" aria-pressed="${n.vote === -1}" aria-label="Not what I needed" title="Not what I needed">${icon('x')}</button></div>`);
    if (!old && n.chips?.length) rest.insertAdjacentHTML('beforeend', `<div class="hp-chips after">${n.chips.map(c => `<button class="hp-chip" data-say="${escapeHtml(c)}">${escapeHtml(c)}</button>`).join('')}</div>`);
    m.append(rest); add(m, old);
    if (!old && slow) setTimeout(() => { if (list.scrollHeight - list.scrollTop - list.clientHeight < 500) down(); }, slow + 60);
    return m;
  }

  const div = (cls, html) => { const d = document.createElement('div'); d.className = 'hp-card ' + cls; d.innerHTML = html; return d; };
  const bar = p => `<div class="hp-bar"><i style="--v:${Math.max(0, Math.min(100, p))}"></i></div>`;
  const fail = (e, text) => showToast(e.why || text || 'That did not work. Try again.', 'error');
  const CARDS = {
    steps: c => div('steps', `<${c.plain ? 'ul' : 'ol'}>${c.rows.map((r, i) => `<li style="--i:${i}">${escapeHtml(r)}</li>`).join('')}</${c.plain ? 'ul' : 'ol'}>`),
    todo: c => div('todo', c.rows.map((r, i) => `<div style="--i:${i}"><p>${escapeHtml(r.text)}</p>${link(r.link)}</div>`).join('')),
    week: c => {
      const top = Math.max(30, ...c.days.map(d => d.m)), r = 26, len = Math.PI * 2 * r;
      return div('week', `<svg viewBox="0 0 64 64" role="img" aria-label="${c.percent}% of the weekly goal"><circle cx="32" cy="32" r="${r}"/><circle class="on" cx="32" cy="32" r="${r}" stroke-dasharray="${len}" style="--to:${len * (1 - c.percent / 100)};--len:${len}"/><text x="32" y="37" text-anchor="middle">${c.percent}%</text></svg><div class="hp-days">${c.days.map((d, i) => `<span class="${d.now ? 'now' : ''}" title="${hm(d.m)}"><i style="--h:${Math.round(d.m / top * 100)};--i:${i}"></i>${d.d}</span>`).join('')}</div>`);
    },
    meter: c => div('meter-card', `<span>${escapeHtml(c.label)}</span>${bar(c.percent)}<span>${escapeHtml(c.end)}</span>`),
    bars: c => div('bars-card', c.rows.map(r => `<div><b>${escapeHtml(r.name)}</b><small>${escapeHtml(r.note || r.percent + '%')}</small>${bar(r.percent)}</div>`).join('')),
    decks: c => div('rows', c.rows.map(r => `<a href="${safe(r.url)}">${icon('cards')}<span><b>${escapeHtml(r.title)}</b><small>${r.n} cards</small></span><em class="${r.due ? 'hot' : ''}">${r.due ? r.due + ' due' : 'clear'}</em></a>`).join('')),
    bosses: c => div('fights', c.rows.map(r => `<a href="${safe(r.url)}"><span class="hp-beast">${Buddy.monster(r.look)}</span><span><b>${escapeHtml(r.name)}</b><small>${r.hp} of ${r.max} health, ${r.left === 0 ? 'exam today' : r.left + (r.left === 1 ? ' day' : ' days') + ' left'}</small>${bar(r.percent)}</span></a>`).join('')),
    found: c => div('found', c.rows.map(r => `<a href="${safe(r.url)}"><b>${escapeHtml(r.front)}</b><p>${escapeHtml(r.back)}</p><small>${escapeHtml(r.from)}</small></a>`).join('')),
    progress: c => {
      const d = document.createElement('div'); d.className = 'hp-progress'; d.innerHTML = Progress.card(c.data, { big: 1 }) + `<div class="hp-links"><a class="hp-link" href="${Progress.pdf({ period: c.period })}">${icon('down')}<span>Download PDF</span></a><button class="hp-link" type="button">${icon('send')}<span>Share in a chat</span></button></div>`;
      $('button', d).onclick = () => Progress.share({ period: c.period }); return d;
    },
    themes: () => {
      const d = div('themes', Object.keys(PLACES).map(id => `<button type="button" data-place="${id}" data-theme="${id}" aria-pressed="${root.dataset.place === id}"><i></i>${id[0].toUpperCase() + id.slice(1)}</button>`).join(''));
      d.onclick = e => { const b = e.target.closest('[data-theme]'); if (!b) return; setPlace(b.dataset.theme, b); $$('[data-theme]', d).forEach(x => x.setAttribute('aria-pressed', x === b)); };
      return d;
    },
    tour: () => {
      const d = div('tours', `<button class="btn btn--main btn--small" data-t="quick">${icon('flag')}The main things</button><button class="btn btn--quiet btn--small" data-t="all">${icon('star')}Everything</button><div></div>`);
      Guide.load().then(b => { $('div', d).innerHTML = b.chapters.map(c => `<button data-t="${c.id}">${icon(c.icon)}<span><b>${escapeHtml(c.name)}</b><small>${escapeHtml(c.line)}</small></span></button>`).join(''); }).catch(() => {});
      d.onclick = e => { const t = e.target.closest('[data-t]')?.dataset.t; if (t) t === 'quick' ? Guide.quick() : t === 'all' ? Guide.all() : Guide.chapter(t); };
      return d;
    },
    plans: c => {
      const d = div('rows plans', c.rows.map(r => `<div class="${r.done ? 'done' : ''}"><button type="button" data-tick="${r.id}" aria-label="Mark ${escapeHtml(r.title)} as done" ${r.done ? 'disabled' : ''}>${icon('check')}</button><a href="${safe(r.url)}"><b>${escapeHtml(r.title)}</b><small>${escapeHtml(r.when)}, ${escapeHtml(r.subject)}</small></a></div>`).join(''));
      d.onclick = async e => {
        const b = e.target.closest('[data-tick]'); if (!b || b.disabled) return; b.disabled = true;
        try { const x = await post(`/mark-plan-complete/${b.dataset.tick}/`); b.parentElement.classList.add('done'); act('cheer'); showToast(`Done. +${x.xp} XP`, 'success'); } catch (err) { b.disabled = false; fail(err); }
      };
      return d;
    },
    draft: (c, old) => {
      if (old) return null;
      const d = div('draft', `<form><label class="full">What<input name="title" maxlength="200" required value="${escapeHtml(c.title)}"></label><label class="full">Subject<input name="subject" maxlength="100" value="${escapeHtml(c.subject)}"></label><label>Day<input name="day" type="date" required value="${c.day}"></label><label>From<input name="from" type="time" required value="${c.from}"></label><label>Minutes<input name="minutes" type="number" min="5" max="720" required value="${c.minutes}"></label><p class="full"></p><button class="btn btn--main btn--small">${icon('plus')}Add to planner</button></form>`);
      const f = $('form', d), says = () => { const [h, m] = (f.from.value || '0:0').split(':').map(Number), t = h * 60 + m + (+f.minutes.value || 0), at = x => new Date(2000, 0, 1, 0, x).toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' }); $('p', f).textContent = f.day.value && f.from.value ? `${near(f.day.value)}, ${at(h * 60 + m)} to ${at(t)}` : ''; };
      f.oninput = says; says();
      f.onsubmit = async e => {
        e.preventDefault(); const b = $('button', f); b.disabled = true;
        try { const x = await post('/api/helper/plan/', Object.fromEntries(new FormData(f))); d.innerHTML = `<div class="hp-ok">${icon('check')}<span><b></b><small></small></span></div>`; $('b', d).textContent = f.title.value; $('small', d).textContent = $('p', f).textContent; d.append(Object.assign(document.createElement('div'), { className: 'hp-links', innerHTML: link({ title: 'See it in the planner', url: x.url, icon: 'calendar' }) })); act('cheer'); down(); } catch (err) { b.disabled = false; fail(err); }
      };
      return d;
    },
    newcard: (c, old) => {
      if (old) return null;
      const d = div('draft', `<form><label class="full">Front<input name="front" maxlength="1000" required value="${escapeHtml(c.front)}"></label><label class="full">Back<input name="back" maxlength="2000" required value="${escapeHtml(c.back)}"></label><label class="full">Deck<select name="deck">${c.decks.map(x => `<option value="${x.id}" ${x.id === c.deck ? 'selected' : ''}>${escapeHtml(x.title)}</option>`).join('')}</select></label><button class="btn btn--main btn--small">${icon('plus')}Add the card</button></form>`);
      const f = $('form', d);
      f.onsubmit = async e => {
        e.preventDefault(); const b = $('button', f); b.disabled = true;
        try { const x = await post('/api/helper/card/', Object.fromEntries(new FormData(f))); d.innerHTML = `<div class="hp-ok">${icon('check')}<span><b>Added</b><small>${escapeHtml(x.title)}</small></span></div><div class="hp-links">${link({ title: 'Open the deck', url: x.url, icon: 'cards' })}</div>`; act('cheer'); } catch (err) { b.disabled = false; fail(err); }
      };
      return d;
    },
    confirm: (c, old) => {
      if (old) return null;
      const d = div('ask', `<button class="btn btn--main btn--small">${icon('check')}${escapeHtml(c.yes)}</button>`);
      $('button', d).onclick = async e => { const b = e.currentTarget; b.disabled = true; try { await post('/api/weekly-goal/', { hours: c.value }); d.innerHTML = `<div class="hp-ok">${icon('check')}<span><b>Your goal is set</b></span></div>`; act('cheer'); } catch (err) { b.disabled = false; fail(err); } };
      return d;
    },
    quiz: (c, old) => {
      if (old) return null;
      const d = div('quiz', ''); let at = 0, right = 0, turned = false;
      const draw = () => {
        const q = c.rows[at];
        if (!q) { d.innerHTML = `<div class="hp-score"><b>${right} of ${c.rows.length}</b><p>${right === c.rows.length ? 'Every single one. Wow.' : right * 2 >= c.rows.length ? 'Good going. The others will come back soon.' : 'These are still settling in. Try them again later today.'}</p></div><div class="hp-chips"><button class="hp-chip" data-say="Quiz me">Another round</button><button class="hp-chip" data-say="Which cards do I keep forgetting?">Which ones do I forget?</button></div>`; act(right * 2 >= c.rows.length ? 'cheer' : 'hop'); if (right === c.rows.length) celebrate(); down(); return; }
        turned = false;
        d.innerHTML = `<div class="hp-dots">${c.rows.map((_, i) => `<i class="${i < at ? 'was' : i === at ? 'on' : ''}"></i>`).join('')}</div><button class="hp-flip" type="button" aria-label="Turn the card over"><span class="front"><small>${escapeHtml(q.deck)}</small>${escapeHtml(q.front)}<em>Say it, then tap</em></span><span class="rear" aria-hidden="true">${escapeHtml(q.back)}</span></button><div class="hp-grades" hidden>${['Again', 'Hard', 'Good', 'Easy'].map((g, i) => `<button type="button" data-g="${i}">${g}</button>`).join('')}</div>`;
      };
      const turn = () => { turned = !turned; const f = $('.hp-flip', d); f.classList.toggle('turned', turned); $('.front', f).setAttribute('aria-hidden', turned); $('.rear', f).setAttribute('aria-hidden', !turned); $('.hp-grades', d).hidden = false; down(); };
      d.onclick = async e => {
        if (e.target.closest('.hp-flip')) return turn();
        const g = e.target.closest('[data-g]'); if (!g) return;
        $$('[data-g]', d).forEach(b => { b.disabled = true; });
        try {
          const x = await post(`/flashcard/${c.rows[at].id}/grade/`, { grade: g.dataset.g });
          if (+g.dataset.g > 1) { right++; act('hop'); } if (x.hits?.length) document.dispatchEvent(new CustomEvent('card-hit', { detail: x.hits }));
          at++; draw(); $('.hp-flip', d)?.focus({ preventScroll: true });
        } catch (err) { $$('[data-g]', d).forEach(b => { b.disabled = false; }); fail(err, 'That answer was not saved. Try again.'); }
      };
      d.onkeydown = e => { if (turned && /^[1-4]$/.test(e.key)) $(`[data-g="${e.key - 1}"]`, d)?.click(); };
      draw(); return d;
    },
  };

  function timer(d, m) {
    const s = Focus.get(), running = s?.ends && s.ends > Date.now();
    const start = () => {
      Focus.set({ phase: 'work', total: d.minutes * 60, left: d.minutes * 60, ends: Date.now() + d.minutes * 60000, round: 1, work: d.minutes, rest: d.rest, subject: d.subject, plan: '' });
      if ($('#subject') && location.pathname === '/focus/') $('#subject').value = d.subject;
      act('cheer');
    };
    const row = document.createElement('div'); row.className = 'hp-links';
    const undo = () => { row.innerHTML = `<button class="hp-link">${icon('reset')}<span>Undo</span></button>`; $('button', row).onclick = () => { s ? Focus.set(s) : (store.set('sb-focus', null), Focus.tick()); row.innerHTML = '<small class="muted">Timer put back as it was.</small>'; }; };
    if (running) {
      $('.hp-bubble', m).innerHTML = `<p>Your timer’s already running, with ${Focus.clock(Focus.left(s))} left. Start over with ${d.minutes} minutes? What’s on the clock now won’t be logged.</p>`;
      row.innerHTML = `<button class="hp-link">${icon('play')}<span>Start over</span></button>`; $('button', row).onclick = () => { start(); undo(); };
    } else { start(); undo(); }
    $('.hp-rest', m).prepend(row);
  }
  function carry(d, m) {
    if (!d) return;
    if (Array.isArray(d)) return d.forEach(x => carry(x, m));
    if (d.type === 'lock') { const s = $('#rotateSwitch'); s.checked = !d.on; s.dispatchEvent(new Event('change')); if (d.place && d.place !== root.dataset.place) setPlace(d.place, $('.hp-buddy', el)); return; }
    if (d.type === 'pdf') { const a = Object.assign(document.createElement('a'), { href: Progress.pdf({ period: d.period }), download: '' }); document.body.append(a); a.click(); a.remove(); return; }
    if (d.type === 'share') { const row = document.createElement('div'), go = () => Progress.share({ period: d.period, to: d.to }); row.className = 'hp-links'; row.innerHTML = `<button class="hp-link">${icon('send')}<span>Check and send</span></button>`; $('button', row).onclick = go; $('.hp-rest', m).prepend(row); setTimeout(go, 500); return; }
    if (d.type === 'timer') return timer(d, m);
    if (d.type === 'theme') { $$('[data-theme]', m).forEach(x => x.setAttribute('aria-pressed', x.dataset.theme === d.place)); return setPlace(d.place, $('.hp-buddy', el)); }
    if (d.type === 'motion') { root.classList.toggle('still', !d.on); store.set('sb-still', null); try { localStorage.setItem('sb-still', d.on ? '' : '1'); } catch { } $('#motionSwitch').checked = d.on; return; }
    if (d.type === 'show') return setTimeout(() => Guide.point(d.id), 700);
    if (d.type === 'go') { const url = safe(d.url); if (url === location.pathname) { $('.hp-bubble', m).innerHTML = '<p>You’re already here!</p>'; return; } setTimeout(() => { location.href = url; }, isStill() ? 300 : 900); return; }
    if (d.type === 'pause' || d.type === 'resume') {
      const s = Focus.get(), on = !!s?.ends;
      if (!s || (d.type === 'pause' ? !on : on)) { $('.hp-bubble', m).innerHTML = `<p>${d.type === 'pause' ? 'No timer is running right now.' : on ? 'It’s already running.' : 'There’s no timer to carry on with.'}</p>`; return; }
      Focus.set(on ? { ...s, left: Focus.left(s), ends: null } : { ...s, ends: Date.now() + s.left * 1000 });
    }
  }

  async function send(text) {
    text = (text || '').trim(); if (!text || busy) return;
    busy = true; stopEars(); more([]); box.value = ''; grow(); el.classList.add('talking', 'thinking'); $('.hp-send', el).disabled = true;
    list.querySelectorAll('.hp-start').forEach(s => s.remove());
    const asked = mine(text), dots = document.createElement('div'); dots.className = 'hp-wait'; dots.innerHTML = '<i></i><i></i><i></i>'; dots.setAttribute('aria-label', 'Thinking'); add(dots);
    down(); act('wiggle');
    const began = Date.now();
    try {
      const clock = Focus.get(), d = await post('/api/helper/ask/', { text, page: location.pathname, place: root.dataset.place, locked: $('#rotateSwitch').checked ? 0 : 1, timer: clock?.ends > Date.now() ? 'on' : clock ? 'held' : '' });
      if (!isStill()) await wait(Math.max(0, 480 - (Date.now() - began)));
      dots.remove(); last = theirs(d); dress(d.mood); act(d.mood === 'happy' ? 'hop' : 'wiggle'); carry(d.do, last); if (aloud) hear(d.text, last);
    } catch (e) {
      dots.remove(); const m = document.createElement('div'); m.className = 'hp-msg theirs';
      m.innerHTML = `<div class="hp-bubble bad"><p>${escapeHtml(e.why || 'I couldn’t reach StudyBuddy. Check your connection.')}</p></div><div class="hp-links"><button class="hp-link">${icon('reset')}<span>Try again</span></button></div>`;
      $('button', m).onclick = () => { m.remove(); asked.remove(); send(text); }; add(m);
    }
    busy = false; el.classList.remove('thinking'); $('.hp-send', el).disabled = false;
  }

  function hear(text, m) {
    speechSynthesis.cancel(); if (!text) return;
    const u = new SpeechSynthesisUtterance(text.replace(/\*\*/g, '')); const b = m && $('[data-hear]', m);
    u.lang = /[\u0900-\u097f]/.test(text) ? 'hi-IN' : 'en-IN'; const v = speechSynthesis.getVoices().find(x => x.lang.replace('_', '-') === u.lang); if (v) u.voice = v;
    u.onstart = () => { el.classList.add('speaking'); if (b) b.innerHTML = icon('pause'); };
    u.onend = u.onerror = () => { el.classList.remove('speaking'); if (b) b.innerHTML = icon('play'); };
    speechSynthesis.speak(u);
  }
  function stopEars() { if (ears) { const e = ears; ears = null; e.onend = null; e.stop(); } el?.classList.remove('hearing'); $('[data-mic]', el || document)?.setAttribute('aria-pressed', 'false'); }
  function listen() {
    if (ears) return stopEars();
    ears = new talker(); ears.lang = 'en-IN'; ears.interimResults = true; ears.continuous = false; let final = '';
    ears.onresult = e => { let text = ''; for (const r of e.results) text += r[0].transcript; box.value = text.slice(0, 500); grow(); if (e.results[e.results.length - 1].isFinal) final = text; };
    ears.onerror = e => { stopEars(); if (e.error === 'not-allowed' || e.error === 'service-not-allowed') showToast('Allow the microphone for StudyBuddy, then try again.', 'error'); else if (e.error === 'no-speech') showToast('I didn’t hear anything. Tap the microphone and try again.'); else if (e.error !== 'aborted') showToast('Speaking isn’t working right now. You can type instead.', 'error'); };
    ears.onend = () => { stopEars(); if (final.trim()) send(final); };
    try { ears.start(); el.classList.add('hearing'); $('[data-mic]', el).setAttribute('aria-pressed', 'true'); more([]); } catch { stopEars(); }
  }

  let picks = [], pickAt = -1;
  function more(rows) {
    picks = rows; pickAt = -1; const b = $('.hp-more', el); b.hidden = !rows.length; box.setAttribute('aria-expanded', !!rows.length); box.removeAttribute('aria-activedescendant');
    b.innerHTML = rows.map((r, i) => `<button type="button" role="option" id="hpm-${i}" tabindex="-1" data-say="${escapeHtml(r)}">${icon('search')}${escapeHtml(r[0].toUpperCase() + r.slice(1))}</button>`).join('');
  }
  function guess() {
    const words = box.value.toLowerCase().split(/[^a-z0-9]+/).filter(w => w.length > 1); if (box.value.trim().length < 3 || !words.length) return more([]);
    more(asks.map(a => { const t = ' ' + a.toLowerCase(); let s = 0; for (const [i, w] of words.entries()) { if (t.includes(' ' + w)) s += w.length > 3 ? 2 : 1; else if (i < words.length - 1 || w.length > 3) s -= 1.5; } return [s, a]; }).filter(x => x[0] > 1.5).sort((a, b) => b[0] - a[0] || a[1].length - b[1].length).slice(0, 4).map(x => x[1]));
  }
  function grow() { box.style.height = 'auto'; box.style.height = Math.min(130, box.scrollHeight) + 'px'; box.style.overflowY = box.scrollHeight > 130 ? 'auto' : 'hidden'; }

  function wire() {
    const form = $('.hp-form', el);
    form.onsubmit = e => { e.preventDefault(); send(box.value); };
    box.oninput = () => { grow(); guess(); };
    box.onkeydown = e => {
      if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && picks.length) { e.preventDefault(); pickAt = (pickAt + (e.key === 'ArrowDown' ? 1 : -1) + picks.length + (pickAt < 0 && e.key === 'ArrowUp' ? 1 : 0)) % picks.length; $$('.hp-more button', el).forEach((b, i) => b.setAttribute('aria-selected', i === pickAt)); box.setAttribute('aria-activedescendant', 'hpm-' + pickAt); return; }
      if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(pickAt > -1 ? picks[pickAt] : box.value); }
      if (e.key === 'Escape' && picks.length) { e.stopPropagation(); more([]); }
    };
    list.onscroll = () => { $('.hp-down', el).hidden = atEnd(); };
    $('.hp-down', el).onclick = () => down();
    el.addEventListener('keydown', e => { if (e.key === 'Escape') { e.stopPropagation(); close(); } });
    el.addEventListener('change', async e => { if (!e.target.matches('[data-more]')) return; try { await post('/api/helper/choose/', { more: e.target.checked ? 1 : 0 }); } catch (err) { e.target.checked = !e.target.checked; fail(err); } });
    el.addEventListener('click', async e => {
      const b = e.target.closest('button, a'); if (!b) return; const d = b.dataset, m = b.closest('.hp-msg');
      if ('say' in d) send(d.say);
      if ('show' in d) Guide.point(d.show);
      if ('shut' in d) close();
      if ('again' in d) fetchAll();
      if ('tour' in d) Guide.welcome(true);
      if ('mic' in d) listen();
      if ('wide' in d) { const on = el.classList.toggle('wide'); keep('sb-helper-wide', on ? '1' : null); b.setAttribute('aria-label', on ? 'Make it smaller' : 'Make it bigger'); }
      if ('aloud' in d) { aloud = !aloud; b.setAttribute('aria-pressed', aloud); if (aloud) { showToast('I’ll read my answers aloud.'); if (last) hear(last.said, last); } else speechSynthesis.cancel(); }
      if ('hear' in d) { if (speechSynthesis.speaking && el.classList.contains('speaking')) { speechSynthesis.cancel(); el.classList.remove('speaking'); $$('[data-hear]', el).forEach(x => { x.innerHTML = icon('play'); }); } else hear(m.said, m); }
      if ('copy' in d) { try { await navigator.clipboard.writeText(m.said.replace(/\*\*/g, '')); b.innerHTML = icon('check'); setTimeout(() => { b.innerHTML = icon('copy'); }, 1400); } catch { showToast('Your browser blocked copying.', 'error'); } }
      if ('vote' in d) {
        const on = b.getAttribute('aria-pressed') === 'true';
        try { const x = await post(`/api/helper/${m.dataset.id}/vote/`, { vote: on ? 0 : d.vote }); $$('[data-vote]', m).forEach(v => v.setAttribute('aria-pressed', +v.dataset.vote === x.vote)); if (x.vote === 1) act('cheer'); if (x.vote === -1) { act('sad'); box.placeholder = 'What were you looking for?'; box.focus(); } } catch (err) { fail(err); }
      }
      if ('wipe' in d) { if (!confirm('Clear our whole conversation?')) return; try { await post('/api/helper/clear/'); el.classList.remove('talking'); last = null; await fetchAll(); } catch (err) { fail(err); } }
      if (b.matches('.mine > button')) { box.value = b.textContent; grow(); box.focus(); box.select(); }
      if (b.matches('.hp-buddy')) act(['hop', 'spin', 'wiggle', 'cheer'][Math.floor(Math.random() * 4)]);
    });
    const top = $('.hp-top', el); let y0 = null, dy = 0;
    top.addEventListener('pointerdown', e => { if (innerWidth > 700 || e.target.closest('button')) return; y0 = e.clientY; dy = 0; top.setPointerCapture(e.pointerId); el.style.transition = 'none'; });
    top.addEventListener('pointermove', e => { if (y0 === null) return; dy = Math.max(0, e.clientY - y0); el.style.transform = `translateY(${dy}px)`; });
    const drop = () => { if (y0 === null) return; y0 = null; el.style.transition = el.style.transform = ''; if (dy > 110) close(); };
    top.addEventListener('pointerup', drop); top.addEventListener('pointercancel', drop);
  }

  openers.forEach(b => {
    if (!store.get('sb-asked')) b.classList.add('fresh');
    b.onclick = () => el?.classList.contains('open') ? close() : open();
  });
  addEventListener('pointermove', e => { if (e.pointerType !== 'mouse' || isStill()) return; openers.forEach(b => { const r = b.getBoundingClientRect(), x = e.clientX - r.left - 20, y = e.clientY - r.top - r.height / 2, d = Math.hypot(x, y) || 1, k = Math.min(1, d / 160) * 2.2; b.style.setProperty('--ex', (x / d * k).toFixed(1) + 'px'); b.style.setProperty('--ey', (y / d * k).toFixed(1) + 'px'); }); }, { passive: true });
  document.addEventListener('keydown', e => { if ((e.ctrlKey || e.metaKey) && e.key === '/') { e.preventDefault(); el?.classList.contains('open') ? close() : open(); } });
  window.Helper = { open, close };
  if (keep(OPEN) && innerWidth > 1100 && !store.get('sb-tour')?.on && !keep('sb-point')) open();
})();
