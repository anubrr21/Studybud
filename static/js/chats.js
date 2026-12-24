(() => {
  const given = document.currentScript.dataset, me = +document.body.dataset.user, mine = given.mine;
  const data = JSON.parse($('#inboxData').textContent), themes = JSON.parse($('#themesData').textContent);
  const chats = new Map(data.chats.map(c => [c.id, c])), people = data.people;
  const online = new Set(), focus = {}, typing = {}, cache = {}, waiting = new Map();
  const list = $('#threads'), body = $('#body'), box = $('#convos'), menu = $('#menu'), sheet = $('#sheet'), info = $('#info');
  let open = null, show = 'all', query = '', found = null, reply = null, editing = null, divider = 0, missed = 0;
  const QUICK = ['👍', '❤️', '😂', '😮', '🙏', '🔥'];
  const EMOJI = '😀 😄 😂 🤣 😊 😍 🥰 😘 😎 🤓 🤔 🫠 😅 😉 🙃 😴 🥱 😮 😱 😭 😢 😤 😡 🤯 🥳 😇 🤝 👍 👎 👏 🙌 🙏 💪 ✌️ 🤞 👌 👀 🧠 ❤️ 🧡 💛 💚 💙 💜 💔 🔥 ✨ ⭐ 💯 🎉 🎯 🏆 📚 📖 📝 ✏️ 📐 📎 📌 💡 🔬 🧪 🧮 💻 ⏰ ⏳ ☕ 🍵 🍕 🍜 🍫 🌙 ☀️ 🌧️ 🌸 🐛 ✅ ❌ ❓ ❗'.split(' ');

  const esc = escapeHtml, who = id => people[id] || { name: 'Someone', face: '/static/images/avatar.svg' };
  const name = c => c.group ? c.name : who(c.other).name;
  const others = c => c.members.filter(m => m.id !== me), admin = c => c.members.some(m => m.id === me && m.admin);
  const clock = t => new Date(t).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
  const daysAgo = t => Math.round((new Date().setHours(0, 0, 0, 0) - new Date(t).setHours(0, 0, 0, 0)) / 864e5);
  const dayName = t => { const n = daysAgo(t), d = new Date(t); return !n ? 'Today' : n === 1 ? 'Yesterday' : n < 7 ? d.toLocaleDateString([], { weekday: 'long' }) : d.toLocaleDateString([], { day: 'numeric', month: 'long', year: n > 300 ? 'numeric' : undefined }); };
  const when = t => daysAgo(t) ? (daysAgo(t) < 7 ? dayName(t) : new Date(t).toLocaleDateString([], { day: 'numeric', month: 'short' })) : clock(t);
  const mmss = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  const size = n => n > 1048576 ? (n / 1048576).toFixed(1) + ' MB' : Math.ceil((n || 0) / 1024) + ' KB';
  const hue = id => `hsl(${id * 67 % 360} var(--name-sl))`;
  const get = async url => { const r = await fetch(url), d = await r.json(); if (!r.ok) throw new Error(d.error); return d; };
  async function send(url, fields = {}) {
    const r = await fetch(url, { method: 'POST', body: fields instanceof FormData ? fields : new URLSearchParams(fields), headers: { 'X-CSRFToken': csrf() } });
    let d = {}; try { d = await r.json(); } catch { }
    if (!r.ok) throw new Error(d.error || 'That was not saved. Try again.');
    return d;
  }
  const attempt = async f => { try { return await f(); } catch (e) { showToast(e.message || 'That did not work. Try again.', 'error'); } };
  const live = d => Live.send(d) || (showToast('Not connected yet. Try again in a moment.', 'warning'), false);
  const face = (c, cls = '') => c.group ? `<span class="who-face arch ${cls}" style="--h:${c.id * 67 % 360}" aria-hidden="true">${esc([...c.name][0]?.toUpperCase() || '?')}</span>`
    : `<span class="who-face ${cls} ${online.has(c.other) ? 'online' : ''} ${focus[c.other] > Date.now() ? 'focusing' : ''}"><img src="${esc(who(c.other).face)}" alt=""></span>`;
  function ticks(m) {
    if (m.pending) return icon('clock');
    const o = others(chats.get(m.chat)), read = o.length && o.every(p => p.read >= m.id), got = o.length && o.every(p => p.got >= m.id);
    return `<span class="ticks ${read ? 'read' : ''}" title="${read ? 'Read' : got ? 'Delivered' : 'Sent'}">${icon(got || read ? 'double' : 'sent')}</span>`;
  }
  const kindIcon = { image: 'image', file: 'copy', voice: 'mic', poll: 'chart', study: 'timer', progress: 'star' };
  const plain = m => m.gone ? 'This message was deleted' : m.kind === 'poll' ? m.data.q : m.kind === 'voice' ? `Voice message, ${mmss(m.data.seconds || 0)}` : m.kind === 'image' ? m.body || 'Photo' : isVideo(m) ? m.body || 'Video' : m.kind === 'file' ? m.file?.name || 'File' : m.kind === 'study' ? `Study together, ${m.data.minutes} min` : m.kind === 'progress' ? `Progress, ${m.data.label.toLowerCase()}` : m.body;

  function typingText(c) {
    const t = Object.entries(typing[c.id] || {}); if (!t.length) return '';
    const verb = t[0][1].voice ? 'recording' : 'typing';
    return c.group ? (t.length > 1 ? `${t.length} people are typing` : `${who(t[0][0]).name} is ${verb}`) : verb[0].toUpperCase() + verb.slice(1);
  }
  function preview(c) {
    const t = typingText(c); if (t) return `<em>${esc(t)}<i class="dots"><i></i><i></i><i></i></i></em>`;
    const draft = c.id !== open && (store.get('sb-drafts') || {})[c.id]; if (draft) return `<em>Draft:</em> ${esc(draft.slice(0, 80))}`;
    const m = c.last; if (!m) return 'Say hello';
    if (m.kind === 'system') return esc(m.body);
    return `${m.uid === me && !m.gone ? ticks(m) : ''}${c.group && !m.gone ? esc(m.uid === me ? 'You' : who(m.uid).name) + ': ' : ''}${!m.gone && kindIcon[m.kind] ? icon(kindIcon[m.kind]) : ''}${esc(plain(m).slice(0, 90))}`;
  }
  function row(c) {
    return `<a class="convo ${c.id === open ? 'open' : ''} ${c.unread ? 'unread' : ''}" href="/chat/${c.id}/" data-chat="${c.id}">${face(c)}
      <span class="convo-text"><b>${esc(name(c))}</b><span class="last">${preview(c)}</span></span>
      <span class="convo-end"><time>${c.last ? when(c.last.at) : ''}</time><span>${c.muted ? icon('mute') : ''}${c.pinned ? icon('pin') : ''}${c.unread ? `<b class="count ${c.muted ? 'quiet' : ''}">${c.unread > 99 ? '99+' : c.unread}</b>` : ''}</span></span></a>`;
  }
  let drawing = 0;
  const draw = () => { cancelAnimationFrame(drawing); if (document.hidden) drawList(); else drawing = requestAnimationFrame(drawList); };
  function drawList() {
    const q = query.toLowerCase(), before = {};
    $$('.convo[data-chat]', box).forEach(r => { before[r.dataset.chat] = r.offsetTop; });
    const rows = [...chats.values()].filter(c => q ? name(c).toLowerCase().includes(q) : show === 'archived' ? c.archived : !c.archived && (show === 'unread' ? c.unread || c.id === open : show === 'groups' ? c.group : true))
      .sort((a, b) => b.pinned - a.pinned || b.at - a.at);
    let html = rows.map(row).join('');
    if (q) html = (html ? `<h2>Chats</h2>${html}` : '') + (found?.length ? `<h2>Messages</h2>${found.map(hit).join('')}` : found && !html ? '<p class="muted hint">Nothing matches that.</p>' : '');
    else if (!html) html = `<p class="muted hint">${{ all: 'No conversations yet. Start one with the pencil above.', unread: 'You have read everything.', groups: 'No groups yet. Start one for your class or project.', archived: 'Nothing archived.' }[show]}</p>`;
    box.innerHTML = html;
    if (!isStill()) $$('.convo[data-chat]', box).forEach(r => { const d = before[r.dataset.chat] - r.offsetTop; if (d) r.animate([{ transform: `translateY(${d}px)` }, { transform: 'none' }], { duration: 420, easing: 'cubic-bezier(.2,.8,.2,1)' }); });
    const all = [...chats.values()], n = all.filter(c => c.unread && !c.muted && !c.archived).length, nav = $('#navUnread');
    $('#archivedChip').hidden = !all.some(c => c.archived);
    nav.hidden = !n; nav.textContent = n; document.title = (n ? `(${n}) ` : '') + (open ? name(chats.get(open)) : 'Chats');
  }
  const hit = m => { const c = chats.get(m.chat); return c ? `<a class="convo" href="/chat/${c.id}/" data-hit="${m.id}" data-in="${c.id}">${face(c)}<span class="convo-text"><b>${esc(name(c))}</b><span class="last">${lit(plain(m))}</span></span><span class="convo-end"><time>${when(m.at)}</time></span></a>` : ''; };
  const lit = (text, q = query) => { const at = text.toLowerCase().indexOf(q.toLowerCase()); if (at < 0) return esc(text); const from = Math.max(0, at - 20); return (from ? '…' : '') + esc(text.slice(from, at)) + `<mark>${esc(text.slice(at, at + q.length))}</mark>` + esc(text.slice(at + q.length, at + 120)); };
  let findTimer;
  $('#find').oninput = e => {
    query = e.target.value.trim(); found = null; draw(); clearTimeout(findTimer);
    if (query.length > 1) findTimer = setTimeout(async () => { const q = query; try { const d = await get('/api/chats/search/?q=' + encodeURIComponent(q)); if (q === query) { found = d.messages; draw(); } } catch { } }, 200);
  };
  $('#show').onclick = e => { const c = e.target.closest('.chip'); if (!c) return; show = c.dataset.show; $$('#show .chip').forEach(x => x.classList.toggle('active', x === c)); draw(); };
  box.onclick = e => {
    const a = e.target.closest('a'); if (!a || e.ctrlKey || e.metaKey) return; e.preventDefault();
    if (a.dataset.hit) go(+a.dataset.in).then(() => jump(+a.dataset.hit)); else go(+a.dataset.chat);
  };

  const bars = (peaks, n = 40) => { const p = peaks?.length ? peaks : Array(n).fill(25); return p.map((v, i) => `<i style="--v:${Math.max(8, v)}" data-i="${i}"></i>`).join(''); };
  const isVideo = m => m.kind === 'file' && /^video\/(mp4|webm|quicktime)$/.test(m.file?.type || '');
  function inner(m) {
    if (m.gone) return `<p class="gone">${icon('x')}${m.uid === me ? 'You deleted this message' : 'This message was deleted'}</p>`;
    const url = m.local || `/chat-file/${m.id}/`, text = m.body ? `<div class="text">${richText(m.body)}</div>` : '';
    if (m.kind === 'image') return `<button type="button" class="photo-btn" data-photo="${url}"><img class="photo" src="${url}" alt="${esc(m.file?.name || 'Photo')}"></button>${text}`;
    if (isVideo(m)) return `<video class="photo" src="${url}#t=0.01" controls playsinline preload="metadata" aria-label="${esc(m.file.name || 'Video')}"></video>${text}`;
    if (m.kind === 'file') return `<a class="file" href="${url}">${icon('copy')}<span>${esc(m.file?.name || 'File')}<small>${size(m.file?.size)}</small></span></a>${text}`;
    if (m.kind === 'voice') return `<div class="voice" data-src="${url}" data-seconds="${m.data.seconds || 0}"><button type="button" class="play" aria-label="Play voice message">${icon('play')}</button><div class="wave">${bars(m.data.peaks)}</div><button type="button" class="speed" aria-label="Playback speed">1x</button><span class="num len">${mmss(m.data.seconds || 0)}</span></div>`;
    if (m.kind === 'poll') {
      const votes = Object.values(m.data.votes), voters = votes.length, my = m.data.votes[me] || [];
      return `<div class="poll"><b>${esc(m.data.q)}</b><small>${m.data.many ? 'Pick one or more' : 'Pick one'}</small>${m.data.options.map((o, i) => { const n = votes.filter(v => v.includes(i)).length; const names = Object.entries(m.data.votes).filter(([, v]) => v.includes(i)).map(([u]) => +u === me ? 'You' : who(u).name).join(', ');
        return `<button type="button" data-vote="${i}" aria-pressed="${my.includes(i)}" title="${esc(names)}"><span>${my.includes(i) ? icon('check') : '<i class="ring"></i>'}${esc(o)}<b class="num">${n}</b></span><span class="meter"><i style="--v:${voters ? n / voters * 100 : 0}"></i></span></button>`; }).join('')}<small>${voters ? `${voters} ${voters === 1 ? 'person' : 'people'} voted` : 'No votes yet'}</small></div>`;
    }
    if (m.kind === 'progress') return Progress.card(m.data, { own: m.uid === me, name: who(m.uid).name }) + text;
    if (m.kind === 'study') return `<div class="study-card" data-ends="${m.data.ends}" data-minutes="${m.data.minutes}">${icon('timer')}<div><b class="num">${Focus.clock(m.data.minutes * 60)}</b><small>${m.data.minutes} minutes together</small></div><button type="button" class="btn btn--small" data-join>${m.uid === me ? 'Open timer' : 'Join'}</button></div>`;
    const big = /^(\p{Extended_Pictographic}|\uFE0F|\u200D|\p{Emoji_Modifier}|\s){1,12}$/u.test(m.body);
    return `<div class="text ${big ? 'big' : ''}">${richText(m.body)}</div>`;
  }
  function bubble(m, prev, fresh) {
    const day = !prev || new Date(prev.at).toDateString() !== new Date(m.at).toDateString() ? `<div class="day-line"><span>${dayName(m.at)}</span></div>` : '';
    const line = divider && m.id === divider ? '<div class="new-line" id="newLine"><span>New messages</span></div>' : '';
    if (m.kind === 'system') return `${day}${line}<div class="sys" data-id="${m.id}"><span>${esc(m.body)}</span></div>`;
    const c = chats.get(m.chat), own = m.uid === me, next = !day && !line && prev?.uid === m.uid && prev.kind !== 'system', shown = c.group && !own && !next;
    const reacts = Object.entries(m.react || {}), count = reacts.reduce((n, [, w]) => n + w.length, 0);
    return `${day}${line}<article class="bub ${own ? 'own' : ''} ${next ? 'next' : ''} ${fresh ? 'arrive' : ''} k-${m.kind} ${reacts.length ? 'has-reacts' : ''}" data-id="${m.id}">
      ${c.group && !own ? `<span class="bub-face">${next ? '' : `<img src="${esc(who(m.uid).face)}" alt="">`}</span>` : ''}
      <div class="bub-in">${shown ? `<a class="by" style="color:${hue(m.uid)}" href="/profile/${m.uid}/">${esc(who(m.uid).name)}</a>` : ''}${m.fwd && !m.gone ? `<small class="fwd">${icon('forward')}Forwarded</small>` : ''}${m.parent && !m.gone ? `<button type="button" class="quoted" data-jump="${m.parent.id}" style="--q:${hue(m.parent.uid)}"><b>${esc(m.parent.uid === me ? 'You' : who(m.parent.uid).name)}</b><span>${esc(m.parent.text)}</span></button>` : ''}${inner(m)}${m.up === undefined ? '' : `<span class="sending" role="progressbar" aria-label="Sending" style="--v:${m.up}"><i></i></span>`}
        <span class="stamp">${m.star && !m.gone ? icon('star') : ''}${m.pinned ? icon('pin') : ''}${m.edited && !m.gone ? 'Edited ' : ''}<time>${clock(m.at)}</time>${own && !m.gone ? ticks(m) : ''}</span>
        ${m.pending || m.gone ? '' : `<button type="button" class="more" data-menu aria-label="Message options">${icon('down')}</button>`}
        ${reacts.length ? `<button type="button" class="react-pill" data-who title="${esc(reacts.map(([r, w]) => `${r} ${w.join(', ')}`).join('\n'))}">${reacts.slice(0, 4).map(([r]) => `<i>${esc(r)}</i>`).join('')}${count > 1 ? `<span class="num">${count}</span>` : ''}</button>` : ''}
      </div></article>`;
  }
  const msgs = () => cache[open]?.messages || [];
  const node = id => list.querySelector(`[data-id="${id}"]`);
  const nearEnd = () => list.scrollHeight - list.scrollTop - list.clientHeight < 140;
  const toEnd = smooth => list.scrollTo({ top: list.scrollHeight, behavior: smooth && !isStill() ? 'smooth' : 'instant' });
  function drawAll() {
    const c = chats.get(open), all = msgs();
    list.innerHTML = (cache[open].more ? '<div class="older"><i class="dots"><i></i><i></i><i></i></i></div>' : '') + all.map((m, i) => bubble(m, all[i - 1])).join('') + typingBubble(c);
    if (!all.length) list.innerHTML = `<div class="hello">${face(c, 'xl')}<h2>${c.group ? esc(c.name) : `Say hello to ${esc(name(c))}`}</h2><p class="muted">${c.group ? 'Nothing here yet.' : 'Ask what they are studying.'}</p>${c.group ? '' : '<button type="button" class="btn btn--quiet" data-wave>Send a wave 👋</button>'}</div>`;
  }
  function typingBubble(c) { const t = typingText(c); return t ? `<div class="bub typing-bub" id="typingBub"><div class="bub-in">${c.group ? `<small>${esc(t)}</small>` : `<span class="sr">${esc(t)}</span>`}<i class="dots"><i></i><i></i><i></i></i></div></div>` : ''; }
  function redraw(m) {
    const all = msgs(), i = all.findIndex(x => x.id === m.id), el = node(m.id); if (i < 0 || !el) return;
    const t = document.createElement('template'); t.innerHTML = bubble(m, all[i - 1]); el.replaceWith($(`[data-id="${m.id}"]`, t.content));
  }
  function redrawTicks() { msgs().forEach(m => { if (m.uid === me && !m.pending) { const t = node(m.id)?.querySelector('.ticks'); if (t) { const n = document.createElement('template'); n.innerHTML = ticks(m); if (t.className !== n.content.firstChild.className || t.title !== n.content.firstChild.title) t.replaceWith(n.content); } } }); }
  function append(m, fresh = true) {
    const all = msgs(), stick = nearEnd() || m.uid === me; $('.hello', list)?.remove();
    all.push(m); $('#typingBub')?.remove();
    list.insertAdjacentHTML('beforeend', bubble(m, all[all.length - 2], fresh) + typingBubble(chats.get(open)));
    if (stick) { toEnd(true); const pic = node(m.id)?.querySelector('.photo'); ['load', 'loadedmetadata'].forEach(t => pic?.addEventListener(t, () => toEnd(), { once: true })); }
    else if (m.uid !== me) { missed++; end(); }
  }
  function end() { const near = nearEnd(); if (near) missed = 0; $('#toEnd').hidden = near; $('#toEnd b').hidden = !missed; $('#toEnd b').textContent = missed; }
  $('#toEnd').onclick = () => { missed = 0; toEnd(true); };

  function header() {
    const c = chats.get(open); if (!c) return;
    $('#headFace').innerHTML = face(c); $('#headName').textContent = name(c); Buddy.perch($('#perch'), c.members.map(m => m.id).filter(id => id !== me));
    const p = !c.group && who(c.other), f = !c.group && focus[c.other] > Date.now();
    $('#headState').textContent = typingText(c) || (c.group ? groupLine(c) : f ? `Focusing until ${clock(focus[c.other])}` : online.has(c.other) ? 'Online' : p.seen ? `Last seen ${daysAgo(p.seen) ? dayName(p.seen).toLowerCase().replace(/^./, daysAgo(p.seen) > 1 ? x => x.toUpperCase() : x => x) + ' at ' : 'today at '}${clock(p.seen)}` : 'Offline');
    const pin = msgs().filter(m => m.pinned).pop(); $('#pinBar').hidden = !pin; if (pin) { $('#pinBar span').textContent = plain(pin); $('#pinBar').dataset.jump = pin.id; }
  }
  const groupLine = c => { const on = others(c).filter(m => online.has(m.id)).length; return `${c.members.length} people${on ? `, ${on} online` : ''}`; };
  function colours() {
    const c = chats.get(open), t = themes.find(x => x.id === c?.theme), el = $('#talk'); el.removeAttribute('style'); el.toggleAttribute('data-own-theme', !!t && t.name !== 'Default');
    if (!t || t.name === 'Default') return;
    const pen = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
    const light = v => { pen.fillStyle = v; pen.fillRect(0, 0, 1, 1); const [r, g, b] = [...pen.getImageData(0, 0, 1, 1).data].map(x => (x /= 255) <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * g + .0722 * b; };
    [['--dm-me', '--on-me', t.message_bubble_user], ['--dm-them', '--on-them', t.message_bubble_other], ['--dm-bg', '--dm-ink', t.background_color]].forEach(([k, ink, v]) => { el.style.setProperty(k, v); el.style.setProperty(ink, light(v) > .18 ? '#14161f' : '#ffffff'); });
  }
  let seq = 0;
  let parcel = null;
  async function go(id, push = true) {
    if (id && !chats.has(id)) return;
    keepDraft(); const turn = ++seq; stopVoice(); if (recorder) finishRecording(false); closeInfo(); setReply(null); menu.hidden = true;
    open = id || null; missed = 0; found = null; if (query && id) { query = ''; $('#find').value = ''; }
    document.body.classList.toggle('chat-open', !!open); $('#talkIn').hidden = !open; $('#talkEmpty').hidden = !!open;
    if (push) history.pushState({ chat: open }, '', open ? `/chat/${open}/` : '/chats/');
    draw(); if (!open) return;
    const c = chats.get(open), unread = c.unread; body.value = (store.get('sb-drafts') || {})[open] || ''; grow(); header(); colours();
    if (!cache[id]) {
      list.innerHTML = '<div class="older"><i class="dots"><i></i><i></i><i></i></i></div>';
      try { cache[id] = await get(`/api/chats/${id}/history/`); Object.entries(cache[id].people).forEach(([k, v]) => { people[k] ||= v; }); } catch { if (turn === seq) list.innerHTML = '<p class="muted hint">Messages could not be loaded. Check your connection and open the chat again.</p>'; return; }
      if (turn !== seq) return;
    }
    const incoming = msgs().filter(m => m.uid !== me && m.kind !== 'system'); divider = unread ? incoming[Math.max(0, incoming.length - unread)]?.id || 0 : 0;
    if (parcel) deliver(); drawAll(); header(); toEnd(); const line = $('#newLine'); if (line) list.scrollTop = line.offsetTop - 90; end();
    list.animate(isStill() ? [] : [{ opacity: 0, transform: 'translateY(10px)' }, { opacity: 1, transform: 'none' }], { duration: 260, easing: 'ease-out' });
    readNow(); if (matchMedia('(hover: hover)').matches) body.focus();
    try { const x = await get(`/api/chats/${id}/extras/`); c.theme = x.theme; if (turn === seq) colours(); } catch { }
  }
  addEventListener('popstate', e => go(e.state?.chat || +location.pathname.match(/chat\/(\d+)/)?.[1] || null, false));
  $('#back').onclick = () => go(null);
  function readNow() { const c = chats.get(open); if (!c || document.hidden) return; if (Live.send({ t: 'read', chat: open })) { c.unread = 0; draw(); } }
  document.addEventListener('visibilitychange', readNow); addEventListener('focus', readNow);
  let loading = false;
  async function older(since) {
    const c = cache[open], id = open; if (!c?.more || loading) return; loading = true;
    try {
      const d = await get(`/api/chats/${id}/history/?before=${c.messages[0].id}${since ? `&since=${since}` : ''}`);
      Object.entries(d.people).forEach(([k, v]) => { people[k] ||= v; });
      c.messages.unshift(...d.messages); c.more = d.more;
      if (id === open) { const h = list.scrollHeight - list.scrollTop; drawAll(); list.scrollTop = list.scrollHeight - h; }
    } catch { showToast('Older messages could not be loaded.', 'error'); }
    loading = false;
  }
  list.addEventListener('scroll', () => { end(); if (list.scrollTop < 120) older(); menu.hidden = true; }, { passive: true });
  let atEnd = true; list.addEventListener('scroll', () => { atEnd = nearEnd(); }, { passive: true }); new ResizeObserver(() => { if (atEnd) toEnd(); }).observe(list);
  async function jump(id) {
    if (!msgs().some(m => m.id === id)) await older(id);
    const el = node(id); if (!el) return showToast('That message is no longer here.');
    el.scrollIntoView({ block: 'center', behavior: isStill() ? 'auto' : 'smooth' }); el.classList.add('flash'); setTimeout(() => el.classList.remove('flash'), 1700);
  }
  $('#pinBar').onclick = e => jump(+e.currentTarget.dataset.jump);

  Live.on('online', d => { online.clear(); d.users.forEach(u => online.add(u)); Object.assign(focus, d.focus); draw(); header(); });
  Live.on('presence', d => { online[d.on ? 'add' : 'delete'](d.user); focus[d.user] = d.focus; if (people[d.user] && !d.on) people[d.user].seen = d.seen; draw(); header(); });
  Live.on('open', async d => {
    if (d.again) {
      try { const id = open; for (const k in cache) if (+k !== id && ![...waiting.values()].some(m => m.chat === +k)) delete cache[k]; await Promise.all([...chats.keys()].slice(0, 30).map(refresh)); if (id) await catchUp(id); } catch { }
      showToast('Back online', 'success');
    }
    readNow();
  });
  async function catchUp(id) {
    const fresh = await get(`/api/chats/${id}/history/`); Object.entries(fresh.people).forEach(([k, v]) => { people[k] ||= v; });
    waiting.forEach((m, key) => { if (m.chat !== id) return; if (m.up === undefined) waiting.delete(key); else fresh.messages.push(m); });
    cache[id] = fresh; if (open !== id) return;
    const stick = nearEnd(), top = list.scrollTop; drawAll(); header(); stick ? toEnd() : list.scrollTop = top; readNow();
  }
  Live.on('closed', () => { if (Live.tries === 2) showToast('Connection lost. Trying again.', 'warning'); $('#headState').textContent = 'Connecting'; });
  Live.on('refused', d => { showToast(d.why, 'error'); if (d.key) settle(d.key); });
  function settle(key) { const w = waiting.get(key); if (!w) return; waiting.delete(key); const all = cache[w.chat]?.messages; if (all) all.splice(all.findIndex(m => m.id === key), 1); if (w.local) URL.revokeObjectURL(w.local); if (w.chat === open) node(key)?.remove(); return w; }
  Live.on('msg', async d => {
    const m = d.m; let c = chats.get(m.chat); if (!c) { await refresh(m.chat); c = chats.get(m.chat); if (!c) return; }
    if (typing[m.chat]) delete typing[m.chat][m.uid];
    const p = c.members.find(x => x.id === m.uid); if (p) p.read = p.got = Math.max(p.read, m.id);
    c.last = m; c.at = m.at; if (!c.muted) c.archived = false; if (m.chat === open) Buddy.act($(`#perch [data-uid="${m.uid}"]`), 'hop');
    const known = d.key && waiting.has(d.key) && cache[m.chat]?.messages.some(x => x.id === d.key), here = open === m.chat;
    if (cache[m.chat] && !cache[m.chat].messages.some(x => x.id === m.id)) {
      if (known) { const w = waiting.get(d.key), all = cache[m.chat].messages, i = all.findIndex(x => x.id === d.key); waiting.delete(d.key); all[i] = m; m.file && w.local && (m.local = w.local); const el = here && node(d.key); if (el) { const t = document.createElement('template'); t.innerHTML = bubble(m, all[i - 1]); el.replaceWith($(`[data-id="${m.id}"]`, t.content)); if (nearEnd()) toEnd(); } }
      else if (here) append(m); else cache[m.chat].messages.push(m);
    }
    if (m.uid !== me && m.kind !== 'system') {
      if (here && !document.hidden) readNow(); else { c.unread++; Live.send({ t: 'got', chat: m.chat }); if (!d.muted) { ping(); if (document.hidden) notify(d.group || d.who, `${d.group ? d.who + ': ' : ''}${plain(m).slice(0, 120)}`); } }
    }
    draw(); header(); if (here) redrawTicks();
  });
  Live.on('change', d => { const m = d.m, all = cache[m.chat]?.messages, i = all ? all.findIndex(x => x.id === m.id) : -1, c = chats.get(m.chat); if (i > -1) { m.star = all[i].star; const stick = nearEnd(); all[i] = m; if (m.chat === open) { redraw(m); header(); if (stick) toEnd(); } } if (c?.last?.id === m.id) { c.last = m; draw(); } });
  Live.on('hide', d => { const all = cache[d.chat]?.messages; if (all) { cache[d.chat].messages = all.filter(m => m.id !== d.id); if (d.chat === open) drawAll(); } refresh(d.chat); });
  Live.on('star', d => { const m = cache[d.chat]?.messages.find(x => x.id === d.id); if (m) { m.star = d.on; if (d.chat === open) redraw(m); } });
  Live.on('tick', d => { const p = chats.get(d.chat)?.members.find(x => x.id === d.user); if (!p) return; p.got = d.got; p.read = d.read; if (d.user === me && chats.get(d.chat).unread) refresh(d.chat); if (d.chat === open) redrawTicks(); draw(); });
  Live.on('typing', d => {
    const t = typing[d.chat] ||= {}; clearTimeout(t[d.user]?.timer); delete t[d.user];
    if (d.on) t[d.user] = { voice: d.voice, timer: setTimeout(() => { delete t[d.user]; shown(d.chat); }, 6000) }; shown(d.chat);
  });
  function shown(id) { draw(); if (id !== open) return; header(); const stick = nearEnd(), c = chats.get(id), old = $('#typingBub'), html = typingBubble(c); if (old && html) old.outerHTML = html; else if (old) old.remove(); else if (html && msgs().length) list.insertAdjacentHTML('beforeend', html); if (stick) toEnd(); }
  Live.on('chat', d => refresh(d.chat)); Live.on('theme', d => { const c = chats.get(d.chat); if (c) { c.theme = d.theme; if (d.chat === open) colours(); } });
  Live.on('left', d => { const c = chats.get(d.chat); chats.delete(d.chat); delete cache[d.chat]; if (open === d.chat) { open = null; go(null); } if (c) showToast(`You are no longer in ${name(c)}.`); draw(); });
  async function refresh(id) { try { const d = await get(`/api/chats/${id}/`), c = d.chats[0]; if (!c) return; Object.assign(people, d.people); const old = chats.get(id); if (old) c.theme = old.theme; if (id === open && !document.hidden) c.unread = 0; const last = cache[id]?.messages.at(-1); if (cache[id] && c.last === null) { cache[id] = { messages: [], more: false }; if (id === open) drawAll(); } else if (last && old && old.unread && !c.unread) divider = 0; chats.set(id, c); draw(); if (id === open) { header(); if (!info.hidden) drawInfo(); } } catch { } }
  function ping() { try { const a = new AudioContext(), o = a.createOscillator(), g = a.createGain(), t = a.currentTime; o.frequency.setValueAtTime(660, t); o.frequency.setValueAtTime(880, t + .09); o.connect(g).connect(a.destination); g.gain.setValueAtTime(.09, t); g.gain.exponentialRampToValueAtTime(.001, t + .35); o.start(t); o.stop(t + .4); o.onended = () => a.close(); } catch { } }

  let told = 0, quietTimer;
  const grow = () => { body.style.height = 'auto'; body.style.height = body.scrollHeight + 'px'; const has = !!body.value.trim() || !!editing; $('#sendBtn').hidden = !has; $('#micBtn').hidden = has; };
  function keepDraft() { if (!open || editing) return; const d = store.get('sb-drafts') || {}; if (body.value.trim()) d[open] = body.value; else delete d[open]; store.set('sb-drafts', d); quiet(); }
  addEventListener('pagehide', keepDraft);
  const quiet = () => { clearTimeout(quietTimer); if (told && open) Live.send({ t: 'typing', chat: open, on: false }); told = 0; };
  body.oninput = () => { grow(); if (editing) return; if (body.value && Date.now() - told > 2500) { told = Date.now(); Live.send({ t: 'typing', chat: open, on: true }); } clearTimeout(quietTimer); quietTimer = setTimeout(quiet, 3000); };
  body.onkeydown = e => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && matchMedia('(hover: hover)').matches) { e.preventDefault(); $('#composer').requestSubmit(); }
    if (e.key === 'Escape') setReply(null);
    if (e.key === 'ArrowUp' && !body.value) { const m = msgs().filter(x => x.uid === me && x.kind === 'text' && !x.gone && !x.pending).pop(); if (m) { e.preventDefault(); startEdit(m); } }
  };
  function bar(title, text) { $('#replying').hidden = !title; $('#replying b').textContent = title || ''; $('#replying small').textContent = text || ''; }
  function setReply(m) { if (editing) { editing = null; body.value = ''; grow(); } reply = m; bar(m && (m.uid === me ? 'You' : who(m.uid).name), m && plain(m)); if (m) body.focus(); }
  function startEdit(m) { reply = null; editing = m; bar('Edit message', m.body); body.value = m.body; grow(); body.focus(); }
  $('#replying button').onclick = () => setReply(null);
  const pending = (kind, extra) => { const key = `p${Date.now()}${Math.random().toString(36).slice(2, 6)}`, at = extra.chat || open, m = { id: key, chat: open, uid: me, kind, body: '', at: Date.now(), react: {}, data: {}, pending: true, parent: null, ...extra }; waiting.set(key, m); if (at === open) append(m); else cache[at]?.messages.push(m); return m; };
  $('#composer').onsubmit = e => {
    e.preventDefault(); const text = body.value.trim(); if (!text || !open) return;
    if (editing) { const m = editing; if (text !== m.body && !live({ t: 'edit', id: m.id, body: text })) return; editing = null; body.value = ''; bar(); return grow(); }
    if (!Live.ready) return live({}); quiet();
    const up = reply && { id: reply.id, uid: reply.uid, text: plain(reply).slice(0, 120) }, m = pending('text', { body: text, parent: up });
    Live.send({ t: 'send', chat: open, body: text, parent: up?.id, key: m.id }); body.value = ''; setReply(null); $('#emojiBox').hidden = true; keepDraft(); grow();
    const b = $('#sendBtn'); if (!isStill()) b.animate([{ transform: 'none' }, { transform: 'translate(10px,-8px) scale(.8)' }, { transform: 'none' }], { duration: 300, easing: 'ease-out' });
  };

  const eBox = $('#emojiBox'); eBox.innerHTML = EMOJI.map(x => `<button type="button">${x}</button>`).join('');
  $('#emojiBtn').onclick = () => { eBox.hidden = !eBox.hidden; $('#emojiBtn').setAttribute('aria-expanded', !eBox.hidden); };
  eBox.onclick = e => { if (!e.target.matches('button')) return; const at = body.selectionStart; body.setRangeText(e.target.textContent, at, body.selectionEnd, 'end'); body.oninput(); if (matchMedia('(hover: hover)').matches) body.focus(); };

  const most = +$('#file').dataset.max;
  const pictured = /^image\/(png|jpeg|gif|webp)$/, filmed = /^video\/(mp4|webm|quicktime)$/;
  async function offer(files) {
    files = [...files]; if (!files.length || !open) return;
    if (files.some(f => f.size > 4 * 1048576)) showToast('Getting your files ready.');
    for (let i = 0; i < files.length; i++) files[i] = await shrinkPhoto(files[i]);
    if (!open) return;
    const large = files.find(f => f.size > most); if (large) return showToast(`${large.name} is ${size(large.size)}. Files can be up to ${Math.floor(most / 1048576)} MB.`, 'warning');
    const local = files.map(f => pictured.test(fileType(f)) || filmed.test(fileType(f)) ? URL.createObjectURL(f) : '');
    dialog(files.length > 1 ? `Send ${files.length} files` : 'Send file', `<div class="previews">${files.map((f, i) => !local[i] ? `<p class="file">${icon('copy')}<span>${esc(f.name)}<small>${size(f.size)}</small></span></p>` : pictured.test(fileType(f)) ? `<img src="${local[i]}" alt="">` : `<video src="${local[i]}#t=0.01" muted playsinline controls preload="metadata"></video>`).join('')}</div><form class="row"><input class="input" id="caption" placeholder="Add a caption" aria-label="Caption" maxlength="1000"><button class="btn btn--main">Send</button></form>`);
    $('form', sheet).onsubmit = async e => { e.preventDefault(); const caption = $('#caption').value.trim(), chat = open; sheet.close(); for (let i = 0; i < files.length; i++) await upload(files[i], i ? '' : caption, local[i], null, chat); };
  }
  function progress(m, part) { m.up = Math.round(part * 100); node(m.id)?.querySelector('.sending')?.style.setProperty('--v', m.up); }
  const pause = ms => new Promise(r => setTimeout(r, ms));
  const put = (url, headers, data, method, m) => new Promise((ok, no) => {
    const x = new XMLHttpRequest(); x.open(method, url); Object.entries(headers).forEach(h => x.setRequestHeader(...h));
    x.upload.onprogress = e => m && e.lengthComputable && progress(m, e.loaded / e.total * .97);
    x.onload = () => { let d = {}; try { d = JSON.parse(x.responseText); } catch { } if (x.status < 300) return ok(d); const err = new Error(typeof d.error === 'string' ? d.error : 'The file was not sent. Try again.'); err.final = x.status < 500; err.taken = /already exists/i.test(x.responseText); no(err); };
    x.onerror = () => no(new Error('The connection dropped, so the file was not sent. Try again.')); x.send(data);
  });
  async function keepTrying(f) { for (let n = 1; ; n++) try { return await f(); } catch (e) { if (e.final || n === 4) throw e; await pause(n * 1500); } }
  async function upload(file, caption, local, voice, chat = open) {
    const type = fileType(file), shown = voice ? 'voice' : pictured.test(type) ? 'image' : 'file';
    const extra = { chat, up: 0, body: caption || '', local: local || (voice ? URL.createObjectURL(file) : ''), file: { name: file.name, size: file.size, type }, data: voice || {} };
    const m = pending(shown, extra), f = new FormData(), at = `/api/chats/${chat}/upload/`; f.append('caption', caption || ''); f.append('key', m.id);
    if (voice) { f.append('voice', 1); f.append('seconds', voice.seconds); f.append('peaks', voice.peaks.join()); }
    let lock; try { lock = await navigator.wakeLock?.request('screen'); } catch { }
    try {
      const token = { 'X-CSRFToken': csrf() }; let d;
      if ('direct' in $('#file').dataset) {
        const go = new FormData(); go.append('name', file.name); go.append('size', file.size); go.append('type', type);
        const to = await keepTrying(() => put(at + 'start/', token, go, 'POST'));
        await keepTrying(() => put(to.url, to.headers, file, 'PUT', m).catch(e => { if (!e.taken) throw e; }));
        f.append('ticket', to.ticket); d = await keepTrying(() => fetch(at, { method: 'POST', body: f, headers: token }).then(async r => { const v = await r.json().catch(() => ({})); if (r.ok) return v; const err = new Error(v.error || 'The file was not sent. Try again.'); err.final = r.status < 500; throw err; }));
      } else { f.append('file', file); d = await put(at, token, f, 'POST', m); }
      Live.fire({ t: 'msg', m: d.m, key: m.id });
    } catch (e) { settle(m.id); showToast(e.message || 'The file was not sent. Try again.', 'error'); } finally { lock?.release().catch(() => {}); }
  }
  $('#attach').onclick = () => $('#file').click(); $('#file').onchange = e => { offer(e.target.files); e.target.value = ''; };
  body.onpaste = e => { if (e.clipboardData.files.length) { e.preventDefault(); offer(e.clipboardData.files); } };
  const talk = $('#talk'), drop = $('#dropNote'); let over = 0;
  talk.ondragenter = e => { if (open && e.dataTransfer.types.includes('Files')) { over++; drop.hidden = false; } }; talk.ondragleave = () => { if (--over <= 0) { over = 0; drop.hidden = true; } };
  talk.ondragover = e => e.preventDefault(); talk.ondrop = e => { e.preventDefault(); over = 0; drop.hidden = true; offer(e.dataTransfer.files); };

  $('#pollBtn').onclick = () => {
    dialog('New poll', `<form class="stack"><label class="field" style="margin:0">Question<input name="q" required maxlength="200" placeholder="When should we meet?"></label><div class="stack" id="opts" style="gap:8px"></div><label class="switch">Allow more than one answer <input type="checkbox" name="many"></label><button class="btn btn--main">Send poll</button></form>`);
    const opts = $('#opts'), add = () => { opts.insertAdjacentHTML('beforeend', `<input class="input" maxlength="100" placeholder="Choice ${opts.children.length + 1}" aria-label="Choice ${opts.children.length + 1}">`); }; add(); add();
    opts.oninput = () => { if (opts.lastChild.value && opts.children.length < 10) add(); };
    $('form', sheet).onsubmit = e => { e.preventDefault(); const f = e.target; attempt(async () => { await send(`/api/chats/${open}/poll/`, { question: f.q.value, options: $$('input', opts).map(i => i.value).join('\n'), many: f.many.checked }); sheet.close(); }); };
  };
  $('#duelInvite').onclick = () => {
    const c = chats.get(open), others = c.members.filter(m => m.id !== me); if (!c.group) { location.href = `/duels/?with=${c.other}`; return; }
    dialog('Who do you want to duel?', others.map(m => `<a class="pop-item" href="/duels/?with=${m.id}"><span>${esc(who(m.id).name)}</span></a>`).join(''));
  };
  $('#heistInvite').onclick = () => { location.href = `/heists/?chat=${open}`; };
  $('#bossInvite').onclick = () => { location.href = `/bosses/?chat=${open}`; };
  $('#progressBtn').onclick = () => Progress.share({ chat: open, to: name(chats.get(open)) });
  list.addEventListener('click', e => { const b = e.target.closest('[data-pg]'); if (!b) return; const m = msgs().find(x => x.id === +b.closest('[data-id]').dataset.id); if (!m) return; b.dataset.pg === 'back' ? Progress.share({ chat: open, to: name(chats.get(open)), period: m.data.key === 'custom' ? 'week' : m.data.key }) : Progress.show(m.data, who(m.uid).name); });
  $('#focusInvite').onclick = () => { dialog('Study together', `<p class="muted">Everyone here can join the same countdown. Your timer starts when you pick a length.</p><div class="chips" style="margin-top:16px">${[15, 25, 50, 90].map(n => `<button type="button" class="chip" data-min="${n}">${n} minutes</button>`).join('')}</div>`); sheet.querySelector('.chips').onclick = e => { const n = +e.target.dataset?.min; if (!n) return; sheet.close(); if (live({ t: 'study', chat: open, minutes: n })) startFocus(Date.now() + n * 60000, n); }; };
  function startFocus(ends, minutes) { const s = Focus.get(); if (s?.ends && s.phase === 'work' && !confirm('Your focus timer is already running. Replace it?')) return; Focus.set({ phase: 'work', total: minutes * 60, left: minutes * 60, ends, round: 1, work: minutes, rest: 5, subject: chats.get(open)?.group ? chats.get(open).name.slice(0, 100) : '', plan: '' }); showToast('Timer started. It follows you in the top bar.', 'success'); }
  setInterval(() => $$('.study-card').forEach(el => { const left = Math.round((el.dataset.ends - Date.now()) / 1000); if (left > 0) $('b', el).textContent = Focus.clock(left); else if (!el.classList.contains('over')) { el.classList.add('over'); $('b', el).textContent = 'Finished'; $('button', el).hidden = true; } }), 500);

  let recorder, recPeaks = [], recStart = 0, recLoop;
  $('#micBtn').onclick = async () => {
    if (!navigator.mediaDevices || !window.MediaRecorder) return showToast('This browser cannot record audio.', 'warning');
    let stream; try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); } catch { return showToast('Allow the microphone to record a voice message.', 'warning'); }
    const a = new AudioContext(), meter = a.createAnalyser(), wave = $('#recWave'), c = wave.getContext('2d'), buf = new Uint8Array(512), chunks = []; a.createMediaStreamSource(stream).connect(meter); meter.fftSize = 512;
    recorder = new MediaRecorder(stream); recorder.ondataavailable = e => chunks.push(e.data); recPeaks = []; recStart = Date.now(); const chat = open;
    recorder.onstop = () => {
      stream.getTracks().forEach(t => t.stop()); a.close(); clearInterval(recLoop); const keep = recorder.keep; recorder = null; $('#recording').hidden = true; $('#composer').hidden = false; Live.send({ t: 'typing', chat, on: false });
      const seconds = Math.round((Date.now() - recStart) / 1000); if (!keep || chat !== open) return; if (seconds < 1) return showToast('Too short. Record for at least a second.');
      const n = 40, peaks = Array.from({ length: n }, (_, i) => { const part = recPeaks.slice(Math.floor(i * recPeaks.length / n), Math.max(Math.floor((i + 1) * recPeaks.length / n), Math.floor(i * recPeaks.length / n) + 1)); return Math.round(Math.max(0, ...part)); });
      const type = chunks[0].type || 'audio/webm'; upload(new File(chunks, `voice.${type.includes('mp4') ? 'm4a' : type.includes('ogg') ? 'ogg' : 'webm'}`, { type }), '', '', { seconds, peaks });
    };
    recorder.start(); $('#composer').hidden = true; $('#recording').hidden = false; wave.width = wave.clientWidth * 2; wave.height = wave.clientHeight * 2; let n = 0;
    recLoop = setInterval(() => {
      meter.getByteTimeDomainData(buf); recPeaks.push(Math.min(100, Math.max(...buf.map(v => Math.abs(v - 128))) * 1.6)); const s = (Date.now() - recStart) / 1000; $('#recTime').textContent = mmss(s);
      c.clearRect(0, 0, wave.width, wave.height); c.fillStyle = getComputedStyle(root).getPropertyValue('--accent'); recPeaks.slice(-Math.floor(wave.width / 10)).forEach((p, i) => { const h = Math.max(4, p / 100 * wave.height); c.beginPath(); c.roundRect(i * 10, (wave.height - h) / 2, 6, h, 3); c.fill(); });
      if (!(n++ % 40)) Live.send({ t: 'typing', chat, on: true, voice: true }); if (s >= 300) finishRecording(true);
    }, 60);
  };
  function finishRecording(keep) { if (recorder) { recorder.keep = keep; recorder.stop(); } }
  $('#recStop').onclick = () => finishRecording(false); $('#recSend').onclick = () => finishRecording(true);

  const player = new Audio(); let playing = null;
  const vEl = () => playing && node(playing)?.querySelector('.voice');
  function stopVoice() { player.pause(); paintVoice(true); playing = null; }
  function paintVoice(reset) { const v = vEl(); if (!v) return; const all = +v.dataset.seconds || player.duration || 1, at = reset ? 0 : player.currentTime, k = at / all; $$('.wave i', v).forEach((b, i, l) => b.classList.toggle('on', i / l.length < k)); $('.len', v).textContent = mmss(at || all); $('.play', v).innerHTML = icon(player.paused || reset ? 'play' : 'pause'); }
  player.ontimeupdate = () => paintVoice(); player.onpause = () => paintVoice(); player.onplay = () => paintVoice();
  player.onended = () => { const was = playing; paintVoice(true); playing = null; const all = msgs(), next = all[all.findIndex(m => m.id === was) + 1]; if (next?.kind === 'voice') toggleVoice(next.id); };
  player.onerror = () => { if (playing) { showToast('This voice message could not be played.', 'error'); playing = null; } };
  function toggleVoice(id, at) { const v = node(id).querySelector('.voice'); if (playing !== id) { stopVoice(); playing = id; player.src = v.dataset.src; player.playbackRate = parseFloat($('.speed', v).textContent); player.play().catch(() => {}); } else if (at === undefined) player.paused ? player.play() : player.pause(); if (at !== undefined) player.currentTime = at * (+v.dataset.seconds || 0); }

  const byId = id => msgs().find(m => String(m.id) === String(id));
  function openMenu(el, x, y) {
    const m = byId(el.dataset.id); if (!m || m.pending || m.gone || m.kind === 'system') return; const own = m.uid === me, c = chats.get(open);
    const act = (a, ic, label, cls = '') => `<button type="button" role="menuitem" class="pop-item ${cls}" data-act="${a}">${icon(ic)}${label}</button>`;
    menu.innerHTML = `<div class="quick">${QUICK.map(r => `<button type="button" data-react="${r}" class="${m.react[r]?.includes(mine) ? 'on' : ''}" aria-label="React ${r}">${r}</button>`).join('')}<button type="button" data-act="all" aria-label="More reactions">${icon('plus')}</button></div><div class="menu-list">${act('reply', 'reply', 'Reply')}${m.kind === 'text' || m.body ? act('copy', 'copy', 'Copy') : ''}${['poll', 'study', 'progress'].includes(m.kind) ? '' : act('forward', 'forward', 'Forward')}${act('star', 'star', m.star ? 'Remove star' : 'Star')}${act('pin', 'pin', m.pinned ? 'Unpin' : 'Pin')}${own && m.kind === 'text' ? act('edit', 'edit', 'Edit') : ''}${own ? act('info', 'info', c.group ? 'Read by' : 'Message info') : ''}${act('delete', 'trash', 'Delete', 'danger')}</div>`;
    menu.dataset.id = m.id; menu.hidden = false; const w = menu.offsetWidth, h = menu.offsetHeight;
    menu.style.left = Math.max(8, Math.min(x, innerWidth - w - 8)) + 'px'; menu.style.top = Math.max(8, Math.min(y, innerHeight - h - 8)) + 'px'; $('button', menu).focus({ preventScroll: true });
  }
  const closeMenu = () => { menu.hidden = true; };
  document.addEventListener('pointerdown', e => { if (!menu.contains(e.target)) closeMenu(); if (!eBox.contains(e.target) && !e.target.closest('#emojiBtn')) eBox.hidden = true; });
  document.addEventListener('keydown', e => { if (e.key !== 'Escape') return; if (!menu.hidden) return closeMenu(); if (!eBox.hidden) { eBox.hidden = true; return; } if (!info.hidden && !sheet.open) closeInfo(); });
  menu.onclick = e => {
    const m = byId(menu.dataset.id), r = e.target.closest('[data-react]'), act = e.target.closest('[data-act]')?.dataset.act; if (!m) return;
    if (r) { live({ t: 'react', id: m.id, emoji: r.dataset.react }); return closeMenu(); }
    if (act === 'all') { $('.menu-list', menu).innerHTML = `<div class="all-emoji">${EMOJI.map(x => `<button type="button" data-react="${x}">${x}</button>`).join('')}</div>`; return; }
    if (!act) return; closeMenu();
    if (act === 'reply') setReply(m); if (act === 'edit') startEdit(m); if (act === 'star' || act === 'pin') live({ t: act, id: m.id });
    if (act === 'copy') navigator.clipboard.writeText(m.body).then(() => showToast('Copied', 'success'), () => showToast('Your browser blocked copying.', 'error'));
    if (act === 'forward') pickChats(m); if (act === 'info') messageInfo(m);
    if (act === 'delete') {
      dialog('Delete message?', `<div class="stack" style="gap:10px">${m.uid === me ? '<button class="btn btn--danger" data-all>Delete for everyone</button>' : ''}<button class="btn" data-me>Delete for me</button><button class="btn btn--quiet" data-close>Cancel</button></div>`);
      sheet.onclick = ev => { const all = ev.target.closest('[data-all]'); if (all || ev.target.closest('[data-me]')) { live({ t: 'delete', id: m.id, everyone: !!all }); sheet.close(); } };
    }
  };
  function messageInfo(m) { const o = others(chats.get(open)), read = o.filter(p => p.read >= m.id), got = o.filter(p => p.read < m.id && p.got >= m.id), rest = o.filter(p => p.got < m.id && p.read < m.id), part = (t, l) => l.length ? `<h3>${t}</h3>${l.map(p => person(p.id)).join('')}` : ''; dialog('Message info', part('Read', read) + part('Delivered', got) + part('Sent, not delivered yet', rest)); }
  const person = (id, extra = '') => `<div class="pop-item"><img class="av" src="${esc(who(id).face)}" alt=""><span>${esc(id === me ? 'You' : who(id).name)}</span>${extra}</div>`;
  list.addEventListener('contextmenu', e => { const b = e.target.closest('.bub[data-id]'); if (!b || e.target.closest('a, img') || getSelection().toString()) return; e.preventDefault(); openMenu(b, e.clientX, e.clientY); });
  list.addEventListener('dblclick', e => { const b = e.target.closest('.bub[data-id]'); if (b && !e.target.closest('button, a')) { getSelection().removeAllRanges(); const m = byId(b.dataset.id); if (m && !m.pending && !m.gone) live({ t: 'react', id: m.id, emoji: '❤️' }); } });
  list.addEventListener('click', e => {
    if (e.target.closest('[data-wave]')) { body.value = '👋'; $('#composer').requestSubmit(); return; }
    const b = e.target.closest('.bub[data-id]'); if (!b) return; const hit = s => e.target.closest(s), m = byId(b.dataset.id); if (!m) return;
    if (hit('[data-menu]')) { const r = hit('[data-menu]').getBoundingClientRect(); return openMenu(b, r.right - 230, r.bottom + 4); }
    if (hit('[data-jump]')) return jump(+hit('[data-jump]').dataset.jump);
    if (hit('[data-photo]')) { $('#viewer img').src = hit('[data-photo]').dataset.photo; return $('#viewer').showModal(); }
    if (hit('[data-vote]')) return live({ t: 'vote', id: m.id, choice: +hit('[data-vote]').dataset.vote });
    if (hit('[data-join]')) return m.uid === me ? (location.href = '/focus/') : startFocus(m.data.ends, m.data.minutes);
    if (hit('.play')) return toggleVoice(m.id);
    if (hit('.speed')) { const s = hit('.speed'), next = { '1x': '1.5x', '1.5x': '2x', '2x': '1x' }[s.textContent]; s.textContent = next; if (playing === m.id) player.playbackRate = parseFloat(next); return; }
    if (hit('.wave')) { const r = hit('.wave').getBoundingClientRect(); return toggleVoice(m.id, (e.clientX - r.left) / r.width); }
    if (hit('[data-who]')) dialog('Reactions', Object.entries(m.react).map(([r, w]) => w.map(n => `<div class="pop-item"><span class="em">${esc(r)}</span>${esc(n === mine ? 'You' : n)}</div>`).join('')).join(''));
  });
  let press, touch;
  list.addEventListener('touchstart', e => { const b = e.target.closest('.bub[data-id]'); if (!b) return; const t = e.touches[0]; touch = { b, x: t.clientX, y: t.clientY, dx: 0 }; press = setTimeout(() => { navigator.vibrate?.(12); openMenu(b, touch.x, touch.y); touch = null; }, 450); }, { passive: true });
  list.addEventListener('touchmove', e => { if (!touch) return; const t = e.touches[0], dx = t.clientX - touch.x, dy = Math.abs(t.clientY - touch.y); if (Math.abs(dx) > 8 || dy > 8) clearTimeout(press); if (dy > 24 && touch.dx < 10) { touch.b.style.transform = ''; touch = null; return; } touch.dx = Math.max(0, Math.min(76, dx)); if (touch.dx > 10) touch.b.style.transform = `translateX(${touch.dx}px)`; }, { passive: true });
  list.addEventListener('touchend', () => { clearTimeout(press); if (!touch) return; const { b, dx } = touch; touch = null; b.style.transform = ''; if (dx > 56) { const m = byId(b.dataset.id); if (m && !m.pending && !m.gone) { navigator.vibrate?.(8); setReply(m); } } });

  function dialog(title, html) { sheet.onclick = null; $('#sheetTitle').textContent = title; $('#sheetBody').innerHTML = html; if (!sheet.open) sheet.showModal(); }
  function picker(title, button, done, { skip = [], extra = '' } = {}) {
    const picked = new Map(); dialog(title, `${extra}<div class="search-box">${icon('search')}<input id="whoFind" placeholder="Search by username" aria-label="Search by username" autocomplete="off"></div><div class="chips picked-people"></div><div class="people-list"></div><button class="btn btn--main" id="pickDone" disabled>${button}</button>`);
    const area = $('.people-list', sheet); let timer, turn = 0;
    const find = async q => { const t = ++turn; try { const d = await get('/api/search-users/?q=' + encodeURIComponent(q)); if (t !== turn) return; area.innerHTML = d.users.filter(u => !skip.includes(u.id)).map(u => `<button type="button" class="pop-item" data-id="${u.id}" data-name="${esc(u.username)}" aria-pressed="${picked.has(u.id)}"><img class="av" src="${esc(u.avatar)}" alt=""><span>${esc(u.username)}</span><i class="tickbox">${icon('check')}</i></button>`).join('') || '<p class="muted hint">Nobody by that name.</p>'; } catch { area.innerHTML = '<p class="muted hint">People could not be loaded.</p>'; } };
    const chips = () => { $('.picked-people', sheet).innerHTML = [...picked].map(([id, n]) => `<button type="button" class="chip" data-off="${id}">${esc(n)}${icon('x')}</button>`).join(''); $('#pickDone').disabled = !picked.size; $$('[data-id]', area).forEach(b => b.setAttribute('aria-pressed', picked.has(+b.dataset.id))); };
    area.onclick = e => { const b = e.target.closest('[data-id]'); if (!b) return; const id = +b.dataset.id; picked.has(id) ? picked.delete(id) : picked.set(id, b.dataset.name); chips(); };
    $('.picked-people', sheet).onclick = e => { const b = e.target.closest('[data-off]'); if (b) { picked.delete(+b.dataset.off); chips(); } };
    $('#whoFind').oninput = e => { clearTimeout(timer); timer = setTimeout(() => find(e.target.value.trim()), 180); }; $('#pickDone').onclick = () => attempt(() => done([...picked.keys()])); find('');
  }
  function newChat() {
    dialog('New chat', `<button type="button" class="pop-item" id="asGroup"><span class="who-face arch">${icon('users')}</span><span>New group<small>For a class, a project or friends</small></span></button><div class="search-box" style="margin:10px 0">${icon('search')}<input id="whoFind" placeholder="Search by username" aria-label="Search by username" autocomplete="off"></div><div class="people-list"></div>`);
    let timer, turn = 0; const area = $('.people-list', sheet), find = async q => { const t = ++turn; try { const d = await get('/api/search-users/?q=' + encodeURIComponent(q)); if (t === turn) area.innerHTML = d.users.map(u => `<a class="pop-item" href="/start-chat/${u.id}/"><img class="av" src="${esc(u.avatar)}" alt=""><span>${esc(u.username)}</span></a>`).join('') || '<p class="muted hint">Nobody by that name.</p>'; } catch { area.innerHTML = '<p class="muted hint">People could not be loaded.</p>'; } };
    $('#asGroup').onclick = newGroup; $('#whoFind').oninput = e => { clearTimeout(timer); timer = setTimeout(() => find(e.target.value.trim()), 180); }; $('#whoFind').focus(); find('');
  }
  function newGroup() {
    picker('New group', 'Create group', async ids => { const d = await send('/api/chats/group/', { name: $('#gName').value, about: $('#gAbout').value, people: ids.join() }); sheet.close(); await refresh(d.id); celebrate(); go(d.id); },
      { extra: '<div class="group-form"><span class="who-face arch xl" id="gFace">?</span><div class="stack" style="gap:8px"><input class="input" id="gName" maxlength="80" placeholder="Group name" aria-label="Group name"><input class="input" id="gAbout" maxlength="300" placeholder="What is it for? (optional)" aria-label="What is it for?"></div></div>' });
    $('#gName').oninput = e => { $('#gFace').textContent = [...e.target.value.trim()][0]?.toUpperCase() || '?'; }; $('#gName').focus();
  }
  $('#newChat').onclick = newChat; $('#newGroup').onclick = newGroup; $('#talkEmpty').onclick = e => { const n = e.target.closest('[data-new]')?.dataset.new; if (n) n === 'chat' ? newChat() : newGroup(); };
  function pickChats(m) {
    const all = [...chats.values()].sort((a, b) => b.at - a.at); dialog('Forward to', `<div class="people-list">${all.map(c => `<button type="button" class="pop-item" data-id="${c.id}" aria-pressed="false">${face(c)}<span>${esc(name(c))}</span><i class="tickbox">${icon('check')}</i></button>`).join('')}</div><button class="btn btn--main" id="pickDone" disabled>Forward</button>`);
    const picked = () => $$('[data-id][aria-pressed=true]', sheet).map(b => b.dataset.id);
    $('.people-list', sheet).onclick = e => { const b = e.target.closest('[data-id]'); if (!b) return; const on = b.getAttribute('aria-pressed') === 'true'; if (!on && picked().length >= 5) return showToast('Forward to up to five chats at a time.'); b.setAttribute('aria-pressed', !on); $('#pickDone').disabled = !picked().length; };
    $('#pickDone').onclick = () => attempt(async () => { await send(`/api/chats/forward/${m.id}/`, { chats: picked().join() }); sheet.close(); showToast('Forwarded', 'success'); });
  }

  function closeInfo() { info.hidden = true; $('#inbox').classList.remove('with-info'); }
  async function openInfo(search) { if (!info.hidden && !search) return closeInfo(); info.hidden = false; $('#inbox').classList.add('with-info'); await drawInfo(); if (search) $('#inChat')?.focus(); }
  $('#infoBtn').onclick = () => openInfo(); $('#who').onclick = () => openInfo(); $('#searchHere').onclick = () => openInfo(true);
  async function drawInfo() {
    const c = chats.get(open), id = open; let x; try { x = await get(`/api/chats/${id}/extras/`); } catch { return closeInfo(); } if (id !== open) return;
    const boss = c.group && admin(c), line = m => `<button type="button" class="pop-item" data-to="${m.id}"><span>${esc(plain(m).slice(0, 100))}<small>${esc(m.uid === me ? 'You' : who(m.uid).name)}, ${when(m.at)}</small></span></button>`;
    const part = (t, l, empty) => l.length ? `<section><h3>${t}</h3>${l.map(line).join('')}</section>` : empty ? `<section><h3>${t}</h3><p class="muted small">${empty}</p></section>` : '';
    const set = (k, label) => `<label class="switch">${label} <input type="checkbox" data-set="${k}" ${c[k] ? 'checked' : ''}></label>`;
    info.innerHTML = `<header class="row between"><h2>${c.group ? 'Group' : 'Contact'}</h2><button class="icon-btn" data-shut aria-label="Close details">${icon('x')}</button></header>
      <div class="info-top">${face(c, 'xl')}<h3>${esc(name(c))}</h3><p class="muted small">${c.group ? groupLine(c) : online.has(c.other) ? 'Online' : 'Offline'}</p>${c.about ? `<p>${esc(c.about)}</p>` : ''}${c.group ? (boss ? '<button class="btn btn--quiet btn--small" data-do="edit">Edit group</button>' : '') : `<a class="btn btn--quiet btn--small" href="/profile/${c.other}/">View profile</a>`}</div>
      <section><div class="search-box">${icon('search')}<input id="inChat" type="search" placeholder="Search this chat" aria-label="Search this chat"></div><div id="inChatOut"></div></section>
      ${c.group ? `<section><div class="row between"><h3>${c.members.length} people</h3>${boss ? `<button class="btn btn--small" data-do="add">${icon('plus')}Add</button>` : ''}</div>${[...c.members].sort((a, b) => b.admin - a.admin).map(p => `<div class="pop-item member"><span class="who-face s ${online.has(p.id) || p.id === me ? 'online' : ''}"><img src="${esc(who(p.id).face)}" alt=""></span><span>${esc(p.id === me ? 'You' : who(p.id).name)}${p.admin ? '<small>Admin</small>' : ''}</span>${boss && p.id !== me ? `<button type="button" class="btn btn--small btn--quiet" data-admin="${p.id}">${p.admin ? 'Remove admin' : 'Make admin'}</button><button type="button" class="icon-btn" data-remove="${p.id}" aria-label="Remove ${esc(who(p.id).name)}">${icon('x')}</button>` : ''}</div>`).join('')}</section>
      ${x.invite ? `<section><h3>Invite link</h3><p class="muted small">Anyone with this link can join.</p><div class="row wrap" style="margin-top:10px"><button class="btn btn--small" data-invite="${esc(x.invite)}">${icon('link')}Copy link</button><button class="btn btn--quiet btn--small" data-do="link">Reset link</button></div></section>` : ''}` : ''}
      ${x.media.length ? `<section><h3>Photos</h3><div class="media">${x.media.map(m => `<button type="button" data-photo="/chat-file/${m.id}/"><img loading="lazy" src="/chat-file/${m.id}/" alt="${esc(m.file?.name || 'Photo')}"></button>`).join('')}</div></section>` : ''}
      ${x.files.length ? `<section><h3>Files</h3>${x.files.map(m => `<a class="pop-item" href="/chat-file/${m.id}/">${icon('copy')}<span style="overflow-wrap:anywhere">${esc(m.file?.name || 'File')}<small>${size(m.file?.size)}</small></span></a>`).join('')}</section>` : ''}
      ${part('Pinned', x.pinned)}${part('Starred', x.starred, 'Star a message to find it here. Only you see your stars.')}
      <section class="stack">${set('pinned', 'Keep at the top')}${set('muted', 'Mute')}${set('archived', 'Archive')}</section>
      <section><h3>Chat colours</h3><p class="muted small" style="margin-bottom:10px">Everyone in this chat sees the same colours.</p><div class="swatches">${themes.map(t => { const d = t.name === 'Default'; return `<button type="button" data-theme="${t.id}" aria-pressed="${t.id === x.theme || (d && !x.theme)}"><span class="swatch" ${d ? '' : `style="background:${esc(t.background_color)}"`}><i ${d ? '' : `style="background:${esc(t.message_bubble_other)}"`}></i><i ${d ? '' : `style="background:${esc(t.message_bubble_user)}"`}></i></span>${d ? 'Study place' : esc(t.name)}</button>`; }).join('')}</div></section>
      <section class="stack" style="gap:4px"><button class="pop-item" data-do="unread">${icon('chat')}Mark as unread</button><button class="pop-item danger" data-do="clear">${icon('trash')}Clear messages for me</button>${c.group ? `<button class="pop-item danger" data-do="leave">${icon('logout')}Leave group</button>` : ''}</section>`;
    let timer; $('#inChat').oninput = e => { const q = e.target.value.trim(); clearTimeout(timer); timer = setTimeout(async () => { const out = $('#inChatOut'); if (q.length < 2) { out.innerHTML = ''; return; } try { const d = await get(`/api/chats/search/?chat=${id}&q=${encodeURIComponent(q)}`); out.innerHTML = d.messages.map(m => `<button type="button" class="pop-item" data-to="${m.id}"><span>${lit(plain(m), q)}<small>${when(m.at)}</small></span></button>`).join('') || '<p class="muted small" style="padding:10px 0">Nothing matches that.</p>'; } catch { out.textContent = 'Search is not available right now.'; } }, 200); };
  }
  info.onchange = e => { const k = e.target.dataset.set; if (k) attempt(() => send(`/api/chats/${open}/set/`, { [k]: e.target.checked })); };
  info.onclick = e => {
    const t = s => e.target.closest(s), c = chats.get(open), group = (a, f) => attempt(() => send(`/api/chats/${c.id}/group/${a}/`, f));
    if (t('[data-shut]')) return closeInfo();
    if (t('[data-to]')) { const id = +t('[data-to]').dataset.to; if (innerWidth < 1200) closeInfo(); return jump(id); }
    if (t('[data-photo]')) { $('#viewer img').src = t('[data-photo]').dataset.photo; return $('#viewer').showModal(); }
    if (t('[data-theme]')) { $$('[data-theme]', info).forEach(b => b.setAttribute('aria-pressed', b === t('[data-theme]'))); return attempt(() => send(`/api/chats/${c.id}/theme/`, { theme_id: t('[data-theme]').dataset.theme })); }
    if (t('[data-invite]')) return navigator.clipboard.writeText(`${location.origin}/join/${t('[data-invite]').dataset.invite}/`).then(() => showToast('Invite link copied', 'success'), () => showToast('Your browser blocked copying.', 'error'));
    if (t('[data-admin]')) return group('admin', { person: t('[data-admin]').dataset.admin });
    if (t('[data-remove]')) { const p = t('[data-remove]').dataset.remove; if (confirm(`Remove ${who(p).name} from ${c.name}?`)) group('remove', { person: p }); return; }
    const act = t('[data-do]')?.dataset.do;
    if (act === 'add') picker('Add people', 'Add', async ids => { await send(`/api/chats/${c.id}/group/add/`, { people: ids.join() }); sheet.close(); }, { skip: c.members.map(m => m.id) });
    if (act === 'edit') { dialog('Edit group', `<form class="stack"><input class="input" name="name" maxlength="80" value="${esc(c.name)}" aria-label="Group name" required><textarea class="input" name="about" maxlength="300" rows="3" aria-label="What is it for?" placeholder="What is it for?">${esc(c.about)}</textarea><button class="btn btn--main">Save</button></form>`); $('form', sheet).onsubmit = ev => { ev.preventDefault(); const f = ev.target.elements; attempt(async () => { await send(`/api/chats/${c.id}/group/edit/`, { name: f.name.value, about: f.about.value }); sheet.close(); }); }; }
    if (act === 'link' && confirm('Reset the link? The old one stops working.')) group('link').then(drawInfo);
    if (act === 'leave' && confirm(`Leave ${c.name}?`)) group('leave');
    if (act === 'unread') attempt(async () => { const id = c.id; await go(null); await send(`/api/chats/${id}/set/`, { unread: 1 }); });
    if (act === 'clear' && confirm('Clear every message in this chat for you? Others keep theirs.')) attempt(async () => { await send(`/api/chats/${c.id}/set/`, { clear: 1 }); cache[c.id] = { messages: [], more: false }; drawAll(); drawInfo(); });
  };

  async function unpack() {
    if (!new URLSearchParams(location.search).has('shared')) return;
    history.replaceState({ chat: null }, '', '/chats/');
    try {
      const box = await caches.open('studybuddy-shared'), files = []; let text = '';
      for (const k of await box.keys()) {
        const r = await box.match(k); if (k.url.endsWith('/text')) text = await r.text();
        else files.push(new File([await r.blob()], decodeURIComponent(r.headers.get('x-name')), { type: r.headers.get('content-type') }));
      }
      await caches.delete('studybuddy-shared');
      if (!files.length && !text) return showToast('Nothing arrived from the other app. Try sharing it again.', 'warning');
      parcel = { files, text }; $('#parcel b').textContent = files.length > 1 ? `${files.length} files` : files[0]?.name || text.slice(0, 80); $('#parcel').hidden = false;
    } catch { showToast('That could not be shared. Use the plus button in a chat instead.', 'error'); }
  }
  async function deliver() {
    const { files, text } = parcel; parcel = null; $('#parcel').hidden = true;
    if (!files.length) { body.value = text; return grow(); }
    await offer(files); const c = $('#caption'); if (c && text) c.value = text;
  }
  $('#parcel button').onclick = () => { parcel = null; $('#parcel').hidden = true; };

  unpack(); drawList(); if (given.open) go(+given.open, false); else history.replaceState({ chat: null }, '');
})();
