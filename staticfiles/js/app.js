const PLACES = {
  observatory: ['Observatory', 'Clear night, slow stars'],
  monsoon: ['Monsoon window', 'Rain on the glass'],
  chalkboard: ['Chalkboard', 'An empty lecture hall'],
  gulmohar: ['Gulmohar tree', 'Petals over the lawn'],
  notebook: ['Notebook', 'Grid paper, paper planes'],
  library: ['Old library', 'Lamplight and dust'],
  train: ['Night train', 'Hills and village lights'],
  kites: ['Kite season', 'A windy rooftop in January'],
};
const root = document.documentElement;
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const signedIn = document.body.dataset.user !== '';

const store = {
  get(k) { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } },
  set(k, v) { try { v === null ? localStorage.removeItem(k) : localStorage.setItem(k, JSON.stringify(v)); } catch { } },
};

function escapeHtml(text) {
  return String(text ?? '').replace(/[&<>"']/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
}
function icon(name) { return `<svg class="i" aria-hidden="true"><use href="#i-${name}"/></svg>`; }
function getCookie(name) {
  const hit = document.cookie.split('; ').find(c => c.startsWith(name + '='));
  return hit ? decodeURIComponent(hit.slice(name.length + 1)) : null;
}
function csrf() { return $('meta[name=csrf]').content; }
async function post(url, data = {}) {
  const res = await fetch(url, {
    method: 'POST', body: new URLSearchParams(data),
    headers: { 'X-CSRFToken': csrf(), 'X-Requested-With': 'XMLHttpRequest' },
  });
  if (res.redirected && res.url.includes('/login')) { location.href = res.url; return new Promise(() => {}); }
  if (!res.ok) throw Object.assign(new Error(res.status), { why: (await res.json().catch(() => ({}))).error });
  return res.json();
}
function hm(minutes) {
  const h = Math.floor(minutes / 60), m = Math.round(minutes % 60);
  return h ? `${h}h${m ? ` ${m}m` : ''}` : `${m}m`;
}

function showToast(message, type = 'info', _title, life = 4500, url = '') {
  if (!message || !String(message).trim()) return;
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.setAttribute('role', type === 'error' ? 'alert' : 'status');
  el.innerHTML = `${icon({ success: 'check', error: 'alert', warning: 'alert' }[type] || 'bell')}<span>${escapeHtml(message)}</span><button aria-label="Dismiss">${icon('x')}</button>`;
  const go = () => { el.classList.add('leaving'); setTimeout(() => el.remove(), 260); };
  $('button', el).onclick = go;
  if (url) { const a = document.createElement('a'); a.href = url; a.textContent = $('span', el).textContent; $('span', el).replaceChildren(a); }
  $('#toastContainer').append(el);
  setTimeout(go, life);
}

function celebrate() {
  if (isStill()) return;
  const style = getComputedStyle(root);
  const colours = ['--accent', '--accent-2', '--good', '--warn'].map(v => style.getPropertyValue(v));
  for (let i = 0; i < 70; i++) {
    const bit = document.createElement('i');
    const s = 6 + Math.random() * 8;
    bit.style.cssText = `position:fixed;left:50%;top:42%;width:${s}px;height:${s * (Math.random() < .5 ? 1 : .45)}px;background:${colours[i % 4]};z-index:9999;pointer-events:none;border-radius:2px`;
    document.body.append(bit);
    const x = (Math.random() - .5) * innerWidth * .9, y = -120 - Math.random() * 280;
    bit.animate([
      { transform: 'none', opacity: 1 },
      { transform: `translate(${x * .7}px, ${y}px) rotate(${Math.random() * 500}deg)`, opacity: 1, offset: .35, easing: 'ease-in' },
      { transform: `translate(${x}px, ${innerHeight * .7}px) rotate(${Math.random() * 1200}deg)`, opacity: 0 },
    ], { duration: 1700 + Math.random() * 1200, easing: 'cubic-bezier(.1,.8,.3,1)' }).onfinish = () => bit.remove();
  }
}

const calm = matchMedia('(prefers-reduced-motion: reduce)');
const isStill = () => calm.matches || root.classList.contains('still');
let scene = StudyScene.start($('#scene'), root.dataset.place, { still: isStill });

function setPlace(name, from) {
  if (!PLACES[name] || name === root.dataset.place) return;
  const apply = () => {
    root.dataset.place = name;
    scene.stop();
    scene = StudyScene.start($('#scene'), name, { still: isStill });
    $$('.place').forEach(b => b.setAttribute('aria-pressed', b.dataset.go === name));
  };
  try { localStorage.setItem('sb-place', name); } catch { }
  if (!document.startViewTransition || isStill()) return apply();
  root.classList.add('moving');
  const box = from?.getBoundingClientRect();
  const x = box ? box.left + box.width / 2 : innerWidth / 2, y = box ? box.top + box.height / 2 : 0;
  const reach = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
  const move = document.startViewTransition(apply);
  move.finished.finally(() => root.classList.remove('moving'));
  move.ready.then(() => root.animate(
    { clipPath: [`circle(0 at ${x}px ${y}px)`, `circle(${reach}px at ${x}px ${y}px)`] },
    { duration: 750, easing: 'cubic-bezier(.6,0,.2,1)', pseudoElement: '::view-transition-new(root)' })).catch(() => {});
}

$$('[data-places]').forEach(box => {
  box.innerHTML = Object.entries(PLACES).map(([id, [name, note]]) =>
    `<button type="button" class="place" data-place="${id}" data-go="${id}" aria-pressed="${id === root.dataset.place}"><canvas aria-hidden="true"></canvas><b>${name}</b><span>${note}</span></button>`).join('');
  let live = false;
  const wake = () => {
    if (live) return; live = true;
    $$('.place', box).forEach(b => StudyScene.start($('canvas', b), b.dataset.go, {
      still: isStill, active: () => b.matches(':hover, :focus-visible') }));
  };
  box.wake = wake;
  if (!box.closest('dialog')) wake();
  box.onclick = e => { const b = e.target.closest('.place'); if (b) setPlace(b.dataset.go, b); };
});
function openPlaces() { const d = $('#placesDialog'); d.showModal(); $('[data-places]', d).wake(); }
const motion = $('#motionSwitch');
motion.checked = !root.classList.contains('still');
motion.onchange = () => {
  root.classList.toggle('still', !motion.checked);
  try { localStorage.setItem('sb-still', motion.checked ? '' : '1'); } catch { }
};

const rotate = $('#rotateSwitch');
rotate.checked = (() => { try { return localStorage.getItem('sb-rotate') !== 'off'; } catch { return true; } })();
rotate.onchange = () => { try { localStorage.setItem('sb-rotate', rotate.checked ? 'on' : 'off'); } catch { } };

if ($('#arrival')) {
  const gate = $('#arrival'), done = () => gate.remove();
  $('p', gate).textContent = PLACES[root.dataset.place][0];
  if (isStill()) done(); else { setTimeout(() => gate.classList.add("open"), 1750); setTimeout(done, 3000); gate.onclick = done; }
}

let looking = 0;
addEventListener('pointermove', e => { if (looking) return; looking = requestAnimationFrame(() => {
  looking = 0;
  $$('.mark').forEach(m => { const b = m.getBoundingClientRect(), dx = e.clientX - b.left - b.width / 2, dy = e.clientY - b.top - b.height / 2, d = Math.hypot(dx, dy) || 1, k = Math.min(1, d / 120); m.style.setProperty('--lx', dx / d * k * 1.6 + 'px'); m.style.setProperty('--ly', dy / d * k * 2 + 'px'); });
}); }, { passive: true });

document.addEventListener('click', e => {
  const opener = e.target.closest('[data-pop]');
  $$('.pop.open').forEach(p => { if (!p.contains(e.target) || (opener && p === opener.parentElement)) { p.classList.remove('open'); $('[data-pop]', p).setAttribute('aria-expanded', 'false'); if (opener?.parentElement === p) p.dataset.was = '1'; } });
  if (opener) {
    const pop = opener.parentElement;
    if (!pop.dataset.was) { pop.classList.add('open'); opener.setAttribute('aria-expanded', 'true'); }
    delete pop.dataset.was;
  }
  const show = e.target.closest('[data-dialog]');
  if (show) { const d = document.getElementById(show.dataset.dialog); d.showModal(); }
  if (e.target.closest('[data-open-places]')) openPlaces();
  if (e.target.closest('[data-open-search]')) openPalette();
  if (e.target.closest('[data-close]') || e.target.matches('dialog.sheet')) e.target.closest('dialog')?.close();
  const like = e.target.closest('.like');
  if (like) likeRoom(like);
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') $$('.pop.open').forEach(p => { p.classList.remove('open'); $('[data-pop]', p).focus(); });
});

async function likeRoom(btn) {
  if (!signedIn) { location.href = '/login/'; return; }
  try {
    const d = await post(`/like-room/${btn.dataset.room}/`);
    btn.setAttribute('aria-pressed', d.liked);
    $('span', btn).textContent = d.total_likes;
    if (d.liked) { btn.classList.remove('pop-now'); void btn.offsetWidth; btn.classList.add('pop-now'); }
  } catch { showToast('Your like was not saved. Try again.', 'error'); }
}

const palette = $('#palette'), pIn = $('input', palette), pList = $('.palette-list', palette);
const ACTIONS = [
  ['Home', '/', 'home'], ['All rooms', '/all-rooms/', 'door'], ['Topics', '/topics/', 'tag'], ['Activity', '/activity/', 'flame'],
  ...(signedIn ? [['Start a focus session', '/focus/', 'timer'], ['Study planner', '/study-planner/', 'calendar'], ['Plan a session', '/create-study-plan/', 'plus'],
    ['Flashcards', '/flashcards/', 'cards'], ['Insights', '/insights/', 'chart'], ['Progress report', '/progress/', 'chart'], ['Your Buddy', '/buddy/', 'smile'], ['Boss battles', '/bosses/', 'flag'], ['Flashcard duels', '/duels/', 'cards'], ['Live campus', '/campus/', 'home'], ['Race your ghost', '/ghost/', 'clock'], ['Study Wrapped', '/wrapped/', 'star'], ['Heists', '/heists/', 'users'], ['Campus Wars', '/houses/', 'flag'], ['Buddy adventures', '/adventures/', 'image'], ['Memory Palace', '/palace/', 'door'], ['Teach your Buddy', '/teach/', 'mic'], ['Exam Time Machine', '/time-machine/', 'calendar'], ['Study Radio', '/radio/', 'play'], ['Time capsules', '/capsules/', 'clock'], ['Future You', '/future/', 'eye'], ['Vanishing Notes', '/vanishing/', 'image'], ['Knowledge Galaxy', '/galaxy/', 'star'], ['Sleep Echo', '/echo/', 'mute'], ['Phone Constellation', '/constellation/', 'star'], ['Focus Mirror', '/mirror/', 'eye'], ['Messages', '/chats/', 'chat'], ['Open a new room', '/create-room/', 'plus'],
    ['Notifications', '/notifications/', 'bell'], ['Edit profile', '/update-user/', 'gear']] : [['Log in', '/login/', 'user'], ['Sign up', '/register/', 'user']]),
].map(([title, url, ic]) => ({ title, url, icon: ic, kind: 'Go to' }))
  .concat(Object.entries(PLACES).map(([id, [name]]) => ({ title: name, place: id, icon: 'palette', kind: 'Study place' })));
if (signedIn) ACTIONS.push({ title: 'Ask the helper', icon: 'help', kind: 'Help', run: () => Helper.open() }, { title: 'Take the tour', icon: 'flag', kind: 'Help', run: () => Guide.welcome() });
let pItems = [], pAt = 0, pTimer, pSeq = 0;

function openPalette() { if (palette.open) return; palette.showModal(); pIn.value = ''; findNow(''); }
function drawPalette(items) {
  pItems = items; pAt = 0;
  pList.innerHTML = items.length ? items.map((x, i) =>
    `<button type="button" role="option" id="p-${i}" class="pop-item" aria-selected="${!i}" data-n="${i}">${icon(x.icon)}<span>${escapeHtml(x.title)}${x.note ? `<small>${escapeHtml(x.note)}</small>` : ''}</span><span class="kind">${x.kind}</span></button>`).join('')
    : '<p class="muted" style="padding:24px;text-align:center">Nothing matches that yet.</p>';
  pIn.setAttribute('aria-activedescendant', items.length ? 'p-0' : '');
}
function pick(n) {
  const x = pItems[n]; if (!x) return;
  if (x.place) { palette.close(); setPlace(x.place); } else if (x.run) { palette.close(); x.run(); } else location.href = x.url;
}
function mark(n) {
  if (!pItems.length) return;
  pAt = (n + pItems.length) % pItems.length;
  $$('.pop-item', pList).forEach((b, i) => b.setAttribute('aria-selected', i === pAt));
  pIn.setAttribute('aria-activedescendant', `p-${pAt}`);
  document.getElementById(`p-${pAt}`).scrollIntoView({ block: 'nearest' });
}
function findNow(q) {
  const local = ACTIONS.filter(a => (a.title + ' ' + a.kind).toLowerCase().includes(q.toLowerCase()));
  drawPalette(q ? local.slice(0, 6) : local);
  clearTimeout(pTimer);
  const seq = ++pSeq;
  if (q.length > 1) pTimer = setTimeout(async () => {
    try {
      const d = await (await fetch('/api/quick-search/?q=' + encodeURIComponent(q))).json();
      if (seq === pSeq) drawPalette([...d.results, ...local.slice(0, 6)]);
    } catch { }
  }, 160);
}
pIn.oninput = () => findNow(pIn.value.trim());
pIn.onkeydown = e => {
  if (e.key === 'ArrowDown') { e.preventDefault(); mark(pAt + 1); }
  if (e.key === 'ArrowUp') { e.preventDefault(); mark(pAt - 1); }
  if (e.key === 'Enter') { e.preventDefault(); pick(pAt); }
};
pList.onclick = e => { const b = e.target.closest('[data-n]'); if (b) pick(+b.dataset.n); };
document.addEventListener('keydown', e => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); palette.open ? palette.close() : openPalette(); }
});

function liveLink(path, on) {
  const link = { ready: false, send(d) { if (!link.ready) return false; socket.send(JSON.stringify(d)); return true; } };
  let socket, tries = 0, opened = false, asleep = false, renewing, touched = Date.now();
  function dial(swap) {
    const s = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}${path}`);
    if (!swap) socket = s;
    s.onopen = () => {
      if (asleep) return s.close();
      const old = socket; socket = s;
      if (old !== s) old.close();
      link.ready = true; tries = 0;
      clearTimeout(renewing); renewing = setTimeout(() => dial(true), 240000);
      if (old === s) { on.open(opened); opened = true; }
    };
    s.onmessage = e => { if (socket === s) on.message(JSON.parse(e.data)); };
    s.onclose = () => {
      if (socket !== s) return;
      const was = link.ready; link.ready = false; clearTimeout(renewing);
      if (asleep) return;
      on.closed(++tries);
      setTimeout(() => { if (!asleep) dial(); }, was ? 400 : Math.min(15000, 700 * 2 ** tries));
    };
  }
  const touch = () => { touched = Date.now(); if (asleep && !document.hidden) { asleep = false; dial(); } };
  ['pointermove', 'pointerdown', 'keydown', 'focus', 'stay-live'].forEach(t => addEventListener(t, touch, { passive: true }));
  document.addEventListener('visibilitychange', touch);
  const rest = () => { asleep = true; link.ready = false; clearTimeout(renewing); socket.close(); };
  addEventListener('pagehide', () => { if (!asleep) rest(); });
  addEventListener('pageshow', e => { if (e.persisted) touch(); });
  setInterval(() => { if (!asleep && Date.now() - touched >= (document.hidden ? 120000 : 600000)) rest(); }, 15000);
  dial();
  return link;
}

const TYPES = { jpg: 'image/jpeg', jpeg: 'image/jpeg', png: 'image/png', webp: 'image/webp', gif: 'image/gif', heic: 'image/heic', heif: 'image/heif', mp4: 'video/mp4', m4v: 'video/mp4', mov: 'video/quicktime', webm: 'video/webm' };
const fileType = f => (f.type || TYPES[f.name.split('.').pop().toLowerCase()] || '').split(';')[0].replace('image/jpg', 'image/jpeg').replace('video/x-m4v', 'video/mp4');

async function shrinkPhoto(file, over = 1.5 * 1048576) {
  const type = fileType(file), heic = /^image\/hei[cf]/.test(type);
  if (!heic && (file.size <= over || !/^image\/(png|jpeg|webp)$/.test(type))) return file;
  const link = URL.createObjectURL(file);
  try {
    const pic = new Image(); pic.src = link; await pic.decode();
    const w = pic.naturalWidth, h = pic.naturalHeight, k = Math.min(1, 2400 / Math.max(w, h));
    const c = Object.assign(document.createElement('canvas'), { width: Math.round(w * k), height: Math.round(h * k) }), x = c.getContext('2d');
    x.fillStyle = '#fff'; x.fillRect(0, 0, c.width, c.height); x.drawImage(pic, 0, 0, c.width, c.height);
    const small = await new Promise(r => c.toBlob(r, 'image/jpeg', .86)); c.width = c.height = 0;
    return small && (heic || small.size < file.size) ? new File([small], file.name.replace(/\.\w+$/, '') + '.jpg', { type: 'image/jpeg' }) : file;
  } catch { return file; } finally { URL.revokeObjectURL(link); }
}

const Live = {
  hooks: {}, tries: 0,
  get ready() { return !!this.link?.ready; },
  on(t, f) { (this.hooks[t] ||= []).push(f); },
  fire(d) { (this.hooks[d.t] || []).forEach(f => f(d)); },
  send(d) { return this.ready && this.link.send(d); },
  open() {
    this.link = liveLink('/ws/live/', {
      open: again => { this.tries = 0; this.fire({ t: 'open', again }); },
      message: d => this.fire(d),
      closed: tries => { this.tries = tries; this.fire({ t: 'closed' }); },
    });
  },
};

const Focus = {
  get() { return store.get('sb-focus'); },
  set(v) { store.set('sb-focus', v); this.tick(); },
  left(s) { return s.ends ? Math.max(0, Math.round((s.ends - Date.now()) / 1000)) : s.left; },
  clock(sec) { return `${String(Math.floor(sec / 60)).padStart(2, '0')}:${String(sec % 60).padStart(2, '0')}`; },
  async finish(s, minutes) {
    try {
      const d = await post('/api/focus/log/', { minutes, subject: s.subject || '', plan: s.plan || '' });
      if (d.success) {
        showToast(`${hm(d.minutes)} of ${d.subject} logged. +${d.xp} XP`, 'success');
        if (d.leveled_up) setTimeout(() => showToast(`Level ${d.level.level}: ${d.level.name}`, 'success'), 900);
        document.dispatchEvent(new CustomEvent('focus-logged', { detail: d }));
      }
      return d;
    } catch { showToast('That session could not be saved. Check your connection.', 'error'); return null; }
  },
  tick() {
    const s = this.get(), mini = $('#miniTimer');
    if (s && s.ends && Date.now() >= s.ends) {
      const rest = s.phase === 'work';
      const long = rest && s.round % 4 === 0;
      const total = (rest ? (long ? s.rest * 3 : s.rest) : s.work) * 60;
      store.set('sb-focus', { ...s, phase: rest ? 'rest' : 'work', total, left: total, ends: null, round: rest ? s.round : s.round + 1 });
      Focus.chime();
      if (rest) { celebrate(); this.finish(s, Math.round(s.total / 60)); notify('Focus block done', `Take ${total / 60} minutes.`); }
      else { showToast('Break is over. Ready for the next block?'); notify('Break is over', 'Start the next block when you are ready.'); }
    }
    const now = this.get();
    if (mini) {
      const show = now && location.pathname !== '/focus/' && (now.ends || now.left < now.total);
      mini.hidden = !show;
      if (show) $('span', mini).textContent = this.clock(this.left(now));
    }
    document.dispatchEvent(new CustomEvent('focus-tick', { detail: now }));
    const ends = now?.phase === 'work' && now.ends || null;
    if (Live.ready && this.told !== ends && (ends || this.told)) { Live.send({ t: 'focus', ends }); this.told = ends; }
  },
  chime() {
    try {
      const a = new AudioContext();
      [523, 659, 784].forEach((f, i) => {
        const o = a.createOscillator(), g = a.createGain(), at = a.currentTime + i * .18;
        o.frequency.value = f; o.connect(g).connect(a.destination);
        g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime(.14, at + .02); g.gain.exponentialRampToValueAtTime(.001, at + 1.1);
        o.start(at); o.stop(at + 1.2);
      });
    } catch { }
  },
};
function notify(title, body) {
  if (document.body.dataset.push && window.OneSignal?.User?.PushSubscription?.optedIn) return;
  if ('Notification' in window && Notification.permission === 'granted') {
    try { new Notification(title, { body, icon: '/static/images/logo.svg' }); } catch { }
  }
}

function richText(text) {
  return escapeHtml(text).split(/```/).map((part, i, all) => {
    if (i % 2 && i < all.length - 1) return `<pre><code>${part.replace(/^\w*\n/, '')}</code></pre>`;
    const lead = i % 2 ? '```' : '';
    return lead + part.split(/(`[^`\n]+`)/).map((bit, n) => n % 2 ? `<code>${bit.slice(1, -1)}</code>`
      : bit.replace(/\*\*([^*\n]+)\*\*/g, '<b>$1</b>')
        .replace(/https?:\/\/[^\s<]+[^\s<.,;:!?)]/g, u => `<a href="${u}" target="_blank" rel="noopener noreferrer nofollow">${u}</a>`)).join('');
  }).join('');
}
function editInPlace(box, raw, save) {
  if ($('textarea', box)) return;
  box.innerHTML = '<textarea class="input" rows="2" aria-label="Edit message"></textarea><div class="row" style="margin-top:8px"><button type="button" class="btn btn--main btn--small">Save</button><button type="button" class="btn btn--quiet btn--small">Cancel</button></div>';
  const area = $('textarea', box), [yes, no] = $$('button', box), back = () => { box.innerHTML = richText(raw); };
  area.value = raw; area.focus(); no.onclick = back;
  yes.onclick = () => { const v = area.value.trim(); if (!v || v === raw || save(v)) back(); };
  area.onkeydown = e => { if (e.key === 'Escape') back(); if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); yes.onclick(); } };
}

document.addEventListener('DOMContentLoaded', () => {
  $$('#djangoMessages li').forEach(li => showToast(li.textContent, ['success', 'error', 'warning'].find(t => li.className.includes(t)) || 'info'));

  const seen = new IntersectionObserver(list => list.forEach(x => {
    if (x.isIntersecting) { x.target.classList.add('in'); seen.unobserve(x.target); }
  }), { rootMargin: '0px 0px -6% 0px' });
  $$('.reveal').forEach(el => seen.observe(el));

  $$('[data-count]').forEach(el => {
    const end = parseFloat(el.dataset.count); if (!end || isStill()) return;
    const t0 = performance.now(), dp = (el.dataset.count.split('.')[1] || '').length;
    (function step(now) {
      const k = Math.min(1, (now - t0) / 900);
      el.textContent = (end * (1 - (1 - k) ** 3)).toFixed(dp);
      if (k < 1) requestAnimationFrame(step);
    })(t0);
  });

  if (!signedIn) return;
  Focus.tick();
  setInterval(() => Focus.tick(), 500);

  const unread = async () => {
    if (document.hidden) return;
    try {
      const d = await (await fetch('/api/unread-chats-count/')).json();
      const b = $('#navUnread'), was = +b.textContent; b.hidden = !d.unread_chats_count; b.textContent = d.unread_chats_count;
      if (d.unread_chats_count > was) { b.classList.remove('bump'); void b.offsetWidth; b.classList.add('bump'); }
    } catch { }
  };
  const reminders = async () => {
    try {
      const d = await post('/check-plan-reminders/');
      d.reminders.forEach(r => {
        const when = r.minutes_until >= 90 ? `${Math.round(r.minutes_until / 60)} hours` : `${r.minutes_until} min`;
        showToast(`${r.title} starts in ${when}`, 'warning', '', 9000); notify('Study reminder', `${r.title} starts in ${when}`);
      });
    } catch { }
  };
  unread(); reminders();
  setInterval(unread, 60000); setInterval(reminders, 60000);
  window.updateUnreadCount = unread;
  Live.on('open', () => { Focus.told = true; });
  Live.on('msg', d => {
    scene.pulse();
    if (document.body.matches('.chat-page')) return;
    setTimeout(unread, 300);
    if (d.m.uid === +document.body.dataset.user || d.m.kind === 'system' || d.muted) return;
    const what = { image: 'sent a photo', voice: 'sent a voice message', file: 'sent a file', poll: 'started a poll', study: 'wants to study together' }[d.m.kind];
    showToast(`${d.who}${d.group ? ` in ${d.group}` : ''}${what ? ` ${what}` : `: ${d.m.body.slice(0, 90)}`}`, 'info', '', 5000, `/chat/${d.m.chat}/`);
  });
  Live.open();
});
