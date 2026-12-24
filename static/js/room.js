(() => {
  const { room, host, topic } = document.currentScript.dataset;
  const me = +document.body.dataset.user;
  const read = id => JSON.parse(document.getElementById(id).textContent);
  const list = $('#threads'), body = $('#body'), reply = $('#replying'), typing = $('#typing');
  const faces = read('faceData'), REACT = ['👍', '❤️', '😂', '🔥', '🎯', '🤔'];
  let parent = null, online = [], focus = read('focusData'), lastTyped = 0;
  const typers = new Map();

  const tool = (act, ic, label) => `<button type="button" data-act="${act}" aria-label="${label}" title="${label}">${icon(ic)}</button>`;
  const dayOf = at => new Date(at * 1000).toDateString();
  let last = null;

  function add(m, live) {
    if (document.getElementById(`m-${m.id}`)) return;
    if (!last || dayOf(last.at) !== dayOf(m.at)) {
      const d = new Date(m.at * 1000), today = new Date().toDateString() === d.toDateString();
      list.insertAdjacentHTML('beforeend', `<div class="day-line">${today ? 'Today' : d.toLocaleDateString(undefined, { day: 'numeric', month: 'long' })}</div>`);
      last = null;
    }
    const joined = last && last.uid === m.uid && m.at - last.at < 300 && !m.parent;
    const el = document.createElement('article');
    el.className = `msg${m.uid === me ? ' own' : ''}${joined ? ' grouped' : ''}${live ? ' arrive' : ''}`;
    el.id = `m-${m.id}`; el.dataset.raw = m.body; el.dataset.name = m.name; el.dataset.pinned = m.pinned ? 1 : '';
    el.innerHTML = `<a href="/profile/${m.uid}/" tabindex="-1" aria-hidden="true"><img class="av" src="${escapeHtml(faces[m.uid] || '/static/images/avatar.svg')}" alt=""></a>
      <div style="min-width:0"><div class="who"><a href="/profile/${m.uid}/">${escapeHtml(m.name)}</a><time>${new Date(m.at * 1000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}</time></div>
      ${m.parent ? `<button type="button" class="quoted" data-jump="${m.parent.id}"><b>${escapeHtml(m.parent.username)}</b> ${escapeHtml(m.parent.body)}</button>` : ''}
      <div class="text">${richText(m.body)}</div><div class="reacts"></div></div>
      <div class="tools">${REACT.slice(0, 4).map(r => `<button type="button" data-react="${r}" aria-label="React ${r}">${r}</button>`).join('')}
      ${tool('reply', 'reply', 'Reply')}${tool('pin', 'pin', m.pinned ? 'Unpin' : 'Pin')}${m.uid === me ? tool('edit', 'edit', 'Edit') + tool('delete', 'trash', 'Delete') : ''}</div>`;
    list.append(el); last = m;
  }
  function reactions(id, data) {
    const box = $(`#m-${id} .reacts`); if (!box) return;
    box.innerHTML = Object.entries(data).map(([r, who]) => `<button type="button" data-react="${escapeHtml(r)}" class="${who.includes(me) ? 'mine' : ''}" aria-pressed="${who.includes(me)}">${escapeHtml(r)} <span class="num">${who.length}</span></button>`).join('');
  }
  const nearEnd = () => list.scrollHeight - list.scrollTop - list.clientHeight < 140;
  const toEnd = () => { list.scrollTop = list.scrollHeight; };
  function jump(id) {
    const el = document.getElementById(`m-${id}`);
    if (!el) return showToast('That message was deleted.');
    el.scrollIntoView({ behavior: 'smooth', block: 'center' }); el.classList.add('flash'); setTimeout(() => el.classList.remove('flash'), 1600);
  }

  read('history').forEach(m => add(m));
  Object.entries(read('reactionData')).forEach(([id, d]) => reactions(id, d));
  if (!last) list.insertAdjacentHTML('beforeend', '<div class="empty" id="quiet"><h3>Quiet in here</h3><p>Say what you are working on. Your message turns the light on.</p></div>');
  toEnd(); document.fonts?.ready.then(toEnd);
  let atEnd = true;
  list.addEventListener('scroll', () => { atEnd = nearEnd(); }, { passive: true });
  new ResizeObserver(() => atEnd && toEnd()).observe(list);

  const on = {
    new_message(d) {
      const stick = nearEnd() || d.user_id === me;
      faces[d.user_id] = d.avatar; $('#quiet')?.remove(); typers.delete(d.username); showTyping();
      add({ id: d.message_id, uid: d.user_id, name: d.username, body: d.message, at: Date.now() / 1000, pinned: false, parent: d.parent_info }, true);
      if (stick) toEnd();
    },
    participants_update(d) {
      $('#peopleCount').textContent = d.count;
      $('#people').innerHTML = d.participants.map(p => `<a class="person" href="/profile/${p.id}/" data-uid="${p.id}"><span class="avatar"><img src="${escapeHtml(p.avatar)}" alt=""></span>${escapeHtml(p.username)}</a>`).join('');
      showOnline();
    },
    presence(d) { online = d.online; showOnline(); },
    pinned_messages_update(d) {
      const bar = $('#pins'); bar.hidden = !d.count;
      bar.innerHTML = icon('pin') + d.pinned_messages.map(p => `<button type="button" data-jump="${p.id}"><b>${escapeHtml(p.username)}</b> ${escapeHtml(p.body)}</button>`).join('');
    },
    pin_status_update(d) {
      const el = document.getElementById(`m-${d.message_id}`); if (!el) return;
      el.dataset.pinned = d.is_pinned ? 1 : ''; const b = $('[data-act=pin]', el); b.title = d.is_pinned ? 'Unpin' : 'Pin'; b.setAttribute('aria-label', b.title);
    },
    reactions(d) { const stick = nearEnd(); reactions(d.message_id, d.reactions); if (stick) toEnd(); },
    edited(d) { const el = document.getElementById(`m-${d.message_id}`); if (el) { el.dataset.raw = d.body; $('.text', el).innerHTML = richText(d.body); } },
    deleted(d) {
      const el = document.getElementById(`m-${d.message_id}`); if (!el) return;
      const next = el.nextElementSibling; if (next?.classList.contains('grouped') && !el.classList.contains('grouped')) next.classList.remove('grouped');
      el.remove();
    },
    typing(d) {
      if (d.user_id === me) return;
      clearTimeout(typers.get(d.username)); typers.delete(d.username);
      if (d.is_typing) typers.set(d.username, setTimeout(() => { typers.delete(d.username); showTyping(); }, 4000));
      showTyping();
    },
    focus(d) {
      const before = focus; focus = d.focus;
      if (focus) { if (focus.by_id !== me) showToast(`${focus.by} started ${focus.minutes} minutes of focus`); }
      else if (before && before.by_id !== me) showToast('The room timer was ended');
      drawFocus();
    },
  };
  function showTyping() { const n = [...typers.keys()]; typing.textContent = !n.length ? '' : n.length > 2 ? 'Several people are typing' : `${n.join(' and ')} ${n.length > 1 ? 'are' : 'is'} typing`; }
  function showOnline() { $$('#people [data-uid]').forEach(p => $('.avatar', p).classList.toggle('online', online.includes(+p.dataset.uid))); }

  const draft = `sb-room-${room}`;
  const link = liveLink(`/ws/room/${room}/`, {
    open: again => { if (again) { if (body.value) sessionStorage.setItem(draft, body.value); location.reload(); } },
    message: d => { on[d.type]?.(d); document.dispatchEvent(new CustomEvent('room-message', { detail: d })); },
    closed: tries => { if (tries === 2) showToast('Connection lost. Trying to get back in.', 'warning'); },
  });
  function send(data) {
    if (link.send(data)) return true;
    showToast('Not connected yet. Try again in a moment.', 'warning'); return false;
  }
  body.value = sessionStorage.getItem(draft) || body.value; sessionStorage.removeItem(draft);

  const grow = () => { body.style.height = 'auto'; body.style.height = body.scrollHeight + 'px'; };
  function setReply(el) {
    parent = el ? +el.id.slice(2) : null; reply.hidden = !el;
    if (el) { $('span', reply).textContent = `${el.dataset.name}: ${el.dataset.raw}`; body.focus(); }
  }
  $('button', reply).onclick = () => setReply(null);
  body.oninput = () => { grow(); if (Date.now() - lastTyped > 2000 && link.ready) { lastTyped = Date.now(); link.send({ type: 'typing', is_typing: true }); } };
  body.onkeydown = e => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); $('#composer').requestSubmit(); }
    if (e.key === 'Escape') setReply(null);
  };
  $('#composer').onsubmit = e => {
    e.preventDefault(); const text = body.value.trim();
    if (!text || !send({ type: 'message', message: text, parent_id: parent })) return;
    body.value = ''; lastTyped = 0; grow(); setReply(null);
  };

  document.addEventListener('click', e => { const j = e.target.closest('[data-jump]'); if (j) jump(j.dataset.jump); });
  list.addEventListener('click', e => {
    const el = e.target.closest('.msg'); if (!el) return;
    const id = +el.id.slice(2), r = e.target.closest('[data-react]'), act = e.target.closest('[data-act]')?.dataset.act;
    if (r) return send({ type: 'react', message_id: id, reaction: r.dataset.react });
    if (act === 'reply') setReply(el);
    if (act === 'pin') {
      if (!el.dataset.pinned && $$('#pins button').length >= 3) return showToast('A room holds three pins. Unpin one first.', 'warning');
      send({ type: el.dataset.pinned ? 'unpin_message' : 'pin_message', message_id: id });
    }
    if (act === 'delete' && confirm('Delete this message?')) send({ type: 'delete', message_id: id });
    if (act === 'edit') edit(el, id);
    if (!act && !e.target.closest('a,button,textarea') && matchMedia('(hover: none)').matches) { $$('.msg.picked').forEach(m => m !== el && m.classList.remove('picked')); el.classList.toggle('picked'); }
  });
  const edit = (el, id) => editInPlace($('.text', el), el.dataset.raw, v => send({ type: 'edit', message_id: id, body: v }));

  $$('[data-start]').forEach(b => b.onclick = () => send({ type: 'focus_start', minutes: +b.dataset.start }));
  $('#togetherStop').onclick = () => send({ type: 'focus_stop' });
  function drawFocus() {
    const left = focus ? Math.round((new Date(focus.ends) - Date.now()) / 1000) : 0;
    if (focus && left <= 0) {
      const done = focus; focus = null;
      Focus.chime(); celebrate(); notify('Room timer done', 'Nice work, everyone.');
      const here = Math.min(done.minutes, Math.round((Date.now() - joinedAt) / 60000));
      if (here > 0) Focus.finish({ subject: topic }, here); else showToast('Room timer done');
    }
    $('#together').classList.toggle('running', !!focus);
    $('#togetherIdle').hidden = !!focus; $('#togetherOn').hidden = !focus;
    if (focus) {
      $('#togetherClock').textContent = Focus.clock(left); $('#togetherBy').textContent = `Started by ${focus.by || 'someone'}`;
      $('#togetherStop').hidden = me !== focus.by_id && me !== +host;
    }
  }
  const joinedAt = Date.now();
  drawFocus(); setInterval(drawFocus, 1000);
  $('#sideToggle').onclick = e => { e.stopPropagation(); $('#roomSide').classList.toggle('open'); };
  document.addEventListener('click', e => { if (!e.target.closest('#roomSide')) $('#roomSide').classList.remove('open'); });
})();
