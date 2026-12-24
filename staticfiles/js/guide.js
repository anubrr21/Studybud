(() => {
  const uid = document.body.dataset.user, KEY = 'sb-tour', BOX = 'sb-guide-' + uid;
  const wait = ms => new Promise(r => setTimeout(r, ms));
  let book, layer, hole, card, step, spot, raf = 0, seq = 0, mode = '', back, mine;

  async function load() {
    if (book) return book;
    try { book = JSON.parse(sessionStorage.getItem(BOX)); } catch { }
    if (book?.v !== 1) {
      const res = await fetch('/api/tour/');
      if (!res.ok || res.redirected) throw new Error('tour');
      book = { ...await res.json(), v: 1 };
      try { sessionStorage.setItem(BOX, JSON.stringify(book)); } catch { }
    }
    return book;
  }
  const state = () => { const s = store.get(KEY); return s?.on && String(s.u) === uid ? s : null; };
  const save = s => store.set(KEY, s && { ...s, on: 1, u: uid });
  const tell = (what, seen = []) => {
    document.body.dataset.tour = what;
    fetch('/api/tour/', { method: 'POST', keepalive: true, headers: { 'X-CSRFToken': csrf() }, body: new URLSearchParams({ state: what, seen: seen.join() }) }).catch(() => {});
  };
  const stepOf = id => book.steps.find(s => s.id === id);
  const here = s => s.url === location.pathname;
  const seenBox = el => { const r = el.getBoundingClientRect(); return r.width > 4 && r.height > 4 && getComputedStyle(el).visibility !== 'hidden'; };
  const target = sel => sel ? $$(sel).find(seenBox) : null;

  async function face(el, act) {
    mine ||= (await Buddy.looks([uid]))[uid] || { n: 'Buddy', c: '#7566ee', h: '', f: '', s: 2, m: 'happy' };
    if (!el.isConnected) return;
    Buddy.draw(el, { ...mine, m: 'happy' });
    if (act) Buddy.act(el, act);
  }

  function build() {
    if (layer) return;
    layer = document.createElement('div');
    layer.className = 'tour'; layer.innerHTML = '<div class="tour-hole"></div><section class="tour-card" role="dialog" aria-modal="true" aria-labelledby="tourTitle" tabindex="-1"></section>';
    hole = $('.tour-hole', layer); card = $('.tour-card', layer); back = document.activeElement;
    document.body.append(layer); root.classList.add('touring');
    layer.addEventListener('keydown', e => {
      if (e.key === 'Escape') { e.stopPropagation(); mode === 'point' ? end() : pause(); }
      if (e.target.closest('input')) return;
      if (e.key === 'ArrowRight') $('[data-next]', card)?.click();
      if (e.key === 'ArrowLeft') $('[data-prev]', card)?.click();
      if (e.key === 'Tab') {
        const all = $$('button, a[href]', card); if (!all.length) return;
        const first = all[0], last = all[all.length - 1];
        if (e.shiftKey && (document.activeElement === first || document.activeElement === card)) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    });
    requestAnimationFrame(() => layer.classList.add('in'));
  }
  function end() {
    cancelAnimationFrame(raf); seq++; spot = null; mode = '';
    if (!layer) return;
    const old = layer; layer = null; old.classList.remove('in'); root.classList.remove('touring');
    setTimeout(() => old.remove(), 300);
    if (back?.isConnected) back.focus({ preventScroll: true });
  }
  function pause() {
    const s = state();
    end();
    if (s) { save({ ...s, paused: 1 }); tell('later', s.ids.slice(0, s.at)); pill(); }
    else if (document.body.dataset.tour === 'new') tell('later');
  }

  let shape = '';
  function follow() {
    raf = requestAnimationFrame(follow);
    if (!layer) return;
    const w = innerWidth, h = innerHeight, phone = w < 700;
    let r = null;
    if (spot?.isConnected) {
      const b = spot.getBoundingClientRect(), pad = 8;
      const l = Math.max(6, b.left - pad), t = Math.max(6, b.top - pad), rr = Math.min(w - 6, b.right + pad), bb = Math.min(h - 6, b.bottom + pad);
      if (rr - l > 8 && bb - t > 8) r = { l, t, w: rr - l, h: Math.min(bb - t, h * .62) };
    }
    const cw = card.offsetWidth, ch = card.offsetHeight, now = [r && [r.l, r.t, r.w, r.h].map(Math.round), w, h, cw, ch].join();
    if (now === shape) return; shape = now;
    layer.classList.toggle('bare', !r);
    if (r) hole.style.cssText = `left:${r.l}px;top:${r.t}px;width:${r.w}px;height:${r.h}px;border-radius:${Math.min(24, parseFloat(getComputedStyle(spot).borderRadius) + 8 || 16)}px`;
    let x = (w - cw) / 2, y = (h - ch) / 2, side = '';
    if (r) {
      const under = h - r.t - r.h, over = r.t, right = w - r.l - r.w, gap = 16;
      if (!phone && right > cw + 40 && r.h > 120) { side = 'right'; x = r.l + r.w + gap; y = r.t + Math.min(0, r.h / 2 - ch / 2) + (r.h > ch ? (r.h - ch) / 2 : 0); }
      else if (!phone && r.l > cw + 40 && r.h > 120) { side = 'left'; x = r.l - cw - gap; y = r.t + (r.h - ch) / 2; }
      else if (under > ch + gap + 8) { side = 'under'; y = r.t + r.h + gap; x = r.l + r.w / 2 - cw / 2; }
      else if (over > ch + gap + 8) { side = 'over'; y = r.t - ch - gap; x = r.l + r.w / 2 - cw / 2; }
      else { y = under >= over ? h - ch - 12 : 12; }
    } else if (phone) y = h - ch - 14;
    x = Math.max(12, Math.min(w - cw - 12, x)); y = Math.max(12, Math.min(h - ch - 12, y));
    card.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
    card.dataset.side = side;
    if (r) { card.style.setProperty('--ax', `${Math.max(24, Math.min(cw - 24, r.l + r.w / 2 - x))}px`); card.style.setProperty('--ay', `${Math.max(24, Math.min(ch - 24, r.t + r.h / 2 - y))}px`); }
  }

  async function aim(s) {
    const mark = ++seq;
    spot = null; shape = '';
    if (!s.sel) return;
    for (let i = 0; i < 24 && !target(s.sel); i++) { await wait(100); if (mark !== seq) return; }
    const el = target(s.sel); if (!el) return;
    const fixed = el.closest('.topbar, .rail'), b = el.getBoundingClientRect();
    if (!fixed && (b.top < 80 || b.bottom > innerHeight - 90)) {
      const top = scrollY + b.top - Math.max(90, (innerHeight - Math.min(b.height, innerHeight * .55)) / (innerWidth < 700 ? 5 : 2.6));
      scrollTo({ top, behavior: isStill() ? 'auto' : 'smooth' });
    }
    spot = el;
  }

  function fill(html) { card.innerHTML = html; shape = ''; cancelAnimationFrame(raf); follow(); card.focus({ preventScroll: true }); }

  function show() {
    const s = state(); if (!s) return;
    if (s.paused) { s.paused = 0; save(s); tell('going'); }
    const id = s.ids[s.at]; step = stepOf(id);
    if (!step) return finish();
    if (!here(step)) { location.href = step.url; return; }
    build(); mode = 'tour'; pillOff();
    const part = book.chapters.find(c => c.id === step.chapter), next = stepOf(s.ids[s.at + 1]), inPart = s.ids.map(stepOf).filter(x => x.chapter === step.chapter), partLast = !next || next.chapter !== step.chapter;
    const leave = next && next.url !== step.url;
    const later = s.ids.findIndex((x, i) => i > s.at && stepOf(x).chapter !== step.chapter);
    fill(`<header><span class="tour-face"></span><div><small>${icon(part.icon)}${escapeHtml(part.name)} <em>${inPart.indexOf(step) + 1} of ${inPart.length}</em></small><h2 id="tourTitle">${escapeHtml(step.title)}</h2></div><button class="icon-btn" data-stop aria-label="Pause the tour">${icon('x')}</button></header>
      <p>${escapeHtml(step.say)}</p>
      <div class="tour-line" role="img" aria-label="Stop ${s.at + 1} of ${s.ids.length}"><i style="width:${(s.at + 1) / s.ids.length * 100}%"></i></div>
      <footer>${s.at ? `<button class="btn btn--quiet btn--small" data-prev>Back</button>` : ''}${!partLast && later > 0 ? '<button class="tour-skip" data-part>Skip part</button>' : ''}<button class="btn btn--main" data-next>${next ? leave ? `<span>Next<span class="tour-to">: ${escapeHtml(next.title)}</span></span>` : 'Next' : 'Finish'}${icon(next ? 'right' : 'check')}</button></footer>`);
    face($('.tour-face', card), ['hop', 'wiggle', 'cheer', 'spin'][s.at % 4]);
    const move = at => { save({ ...s, at }); if (at % 4 === 0) tell('going', s.ids.slice(0, at)); show(); };
    $('[data-next]', card).onclick = () => next ? move(s.at + 1) : finish();
    $('[data-stop]', card).onclick = pause;
    const p = $('[data-prev]', card); if (p) p.onclick = () => move(s.at - 1);
    const k = $('[data-part]', card); if (k) k.onclick = () => move(later);
    aim(step);
  }

  function finish() {
    const s = state(), whole = s?.whole;
    tell('done', s?.ids || []); store.set(KEY, null);
    build(); mode = 'end'; spot = null; seq++;
    fill(`<div class="tour-hi"><span class="tour-face big"></span><h2 id="tourTitle">${whole ? 'That’s everything!' : 'You’ve got it!'}</h2><p>${whole ? 'You know this place better than most people do.' : 'There’s plenty more whenever you’re curious.'} If you ever get stuck, tap Ask in the header.</p>
      <div class="tour-pick"><a class="btn btn--main" href="/focus/">${icon('play')}Start my first block</a><button class="btn btn--quiet" data-ask>${icon('chat')}Ask something</button>${whole ? '' : `<button class="btn btn--quiet" data-more>${icon('flag')}See another part</button>`}</div><button class="tour-skip" data-stop>Close</button></div>`);
    face($('.tour-face', card), 'cheer'); celebrate();
    $('[data-stop]', card).onclick = end;
    $('[data-ask]', card).onclick = () => { end(); Helper.open(); };
    const m = $('[data-more]', card); if (m) m.onclick = () => welcome(true);
  }

  function begin(ids, whole) {
    if (!ids.length) return;
    save({ ids, at: 0, whole }); tell('going'); window.Helper?.close(true);
    show();
  }
  const chapter = id => load().then(() => begin(book.steps.filter(s => s.chapter === id).map(s => s.id)));
  const quick = () => load().then(() => begin(book.steps.filter(s => s.quick).map(s => s.id)));
  const all = () => load().then(() => begin(book.steps.map(s => s.id), 1));

  async function welcome(again) {
    try { await load(); } catch { return showToast('The tour could not load. Check your connection.', 'error'); }
    window.Helper?.close(true); pillOff();
    build(); mode = 'hi'; spot = null; seq++;
    const s = state(), fast = book.steps.filter(x => x.quick).length, name = document.body.dataset.name;
    fill(`<div class="tour-hi"><span class="tour-face big"></span><h2 id="tourTitle">${again === true || document.body.dataset.tour !== 'new' ? 'Where to?' : `Hi ${escapeHtml(name)}, welcome in!`}</h2>
      <p>${document.body.dataset.tour === 'new' && again !== true ? 'I’m your Buddy, and I live here. Let me show you around. I’ll take you to each page and point at the bits that matter.' : 'I’ll take you to each page and point at the bits that matter.'}</p>
      <div class="tour-pick">${s ? `<button class="btn btn--main" data-go="on">${icon('play')}Carry on from stop ${s.at + 1}</button>` : ''}<button class="btn ${s ? 'btn--quiet' : 'btn--main'}" data-go="quick">${icon('flag')}<span>The main things<small>${fast} stops</small></span></button><button class="btn btn--quiet" data-go="all">${icon('star')}<span>Everything<small>${book.steps.length} stops</small></span></button></div>
      <p class="tour-or">Or just one part</p>
      <div class="tour-parts">${book.chapters.map(c => { const n = book.steps.filter(x => x.chapter === c.id); return `<button data-part="${c.id}">${icon(c.icon)}<b>${escapeHtml(c.name)}</b><small>${n.length} stops</small></button>`; }).join('')}</div>
      <button class="tour-skip" data-stop>${document.body.dataset.tour === 'new' ? 'I’ll look around by myself' : 'Not now'}</button></div>`);
    face($('.tour-face', card), 'cheer');
    card.onclick = e => {
      const go = e.target.closest('[data-go]')?.dataset.go, part = e.target.closest('.tour-parts [data-part]')?.dataset.part;
      if (go || part) card.onclick = null;
      if (go === 'on') show(); else if (go === 'quick') quick(); else if (go === 'all') all(); else if (part) chapter(part);
      if (e.target.closest('.tour-hi > [data-stop]')) { card.onclick = null; const fresh = document.body.dataset.tour === 'new'; end(); if (fresh) { tell('later'); showToast('Tap Ask in the header whenever you want a hand.'); } }
    };
  }

  async function point(id, from) {
    try { await load(); } catch { return; }
    const s = stepOf(id); if (!s) return;
    const phone = innerWidth < 900;
    if (!here(s) && !(s.url === '/' && target(s.sel) && s.id !== 'home')) {
      try { sessionStorage.setItem('sb-point', id); } catch { }
      location.href = s.url; return;
    }
    if (phone || from) window.Helper?.close(true);
    build(); mode = 'point'; step = s;
    fill(`<header><span class="tour-face"></span><div><small>${icon(s.icon)}Here it is</small><h2 id="tourTitle">${escapeHtml(s.title)}</h2></div><button class="icon-btn" data-stop aria-label="Close">${icon('x')}</button></header><p>${escapeHtml(s.say)}</p><footer><button class="btn btn--quiet btn--small" data-ask>Ask about it</button><button class="btn btn--main" data-next>Got it${icon('check')}</button></footer>`);
    face($('.tour-face', card), 'hop');
    $('[data-next]', card).onclick = $('[data-stop]', card).onclick = end;
    $('[data-ask]', card).onclick = () => { end(); Helper.open(`How do I use ${s.title}?`); };
    layer.onclick = e => { if (e.target === layer) end(); };
    aim(s);
  }

  let tab;
  const pillOff = () => { tab?.remove(); tab = null; };
  function pill() {
    const s = state(); if (!s || tab) return;
    tab = document.createElement('div'); tab.className = 'tour-pill';
    tab.innerHTML = `<button data-on>${icon('play')}Carry on with the tour<small>${s.at + 1} of ${s.ids.length}</small></button><button data-off aria-label="End the tour">${icon('x')}</button>`;
    document.body.append(tab);
    $('[data-on]', tab).onclick = async () => { await load(); show(); };
    $('[data-off]', tab).onclick = () => { tell('later', s.ids.slice(0, s.at)); store.set(KEY, null); pillOff(); };
  }

  window.Guide = { welcome, quick, all, chapter, point, end, load, get on() { return !!layer; } };
  document.addEventListener('click', e => {
    if (e.target.closest('[data-tour-start]')) { $$('.pop.open').forEach(p => p.classList.remove('open')); welcome(true); }
  });

  (async () => {
    let only; try { only = sessionStorage.getItem('sb-point'); sessionStorage.removeItem('sb-point'); } catch { }
    const gate = $('#arrival') ? 3100 : 0;
    if (only) { await wait(250); return point(only, 1); }
    const s = state();
    if (s) {
      await load().catch(() => {}); if (!book) return;
      const now = stepOf(s.ids[s.at]);
      if (now && here(now) && !s.paused) { await wait(gate); show(); } else pill();
    } else if (document.body.dataset.tour === 'new' && location.pathname === '/') { await wait(gate + 500); welcome(); }
  })();
})();
