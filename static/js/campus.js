(() => {
  let d = JSON.parse($('#cityData').textContent);
  const row = $('#row'), street = $('#street'), scroll = $('#scroll'), card = $('#card'), esc = escapeHtml;
  const BLOCKS = [['Library', 4, 5, 'dome'], ['Science block', 3, 7, 'flat'], ['Clock tower', 2, 8, 'clock'], ['Hostel', 5, 5, 'gable'], ['Arts house', 4, 4, 'arch'], ['Lab tower', 3, 8, 'mast'], ['Old hall', 5, 4, 'gable'], ['Night canteen', 4, 3, 'flat']];
  const seats = BLOCKS.flatMap(([, w, h], b) => Array.from({ length: w * h }, (_, i) => [b, i])), total = seats.length;
  const spread = seed => { let x = (seed * 2654435761) % 4294967296; x = ((x ^ (x >>> 15)) * 48271) % 2147483647; return Math.abs(x); };

  const hour = new Date().getHours(), time = hour < 5 || hour >= 20 ? 'night' : hour < 8 ? 'dawn' : hour < 17 ? 'day' : 'dusk';
  $('#city').dataset.time = time;
  $('.city-stars').innerHTML = Array.from({ length: 70 }, (_, i) => `<i style="left:${spread(i + 3) % 1000 / 10}%;top:${spread(i + 91) % 600 / 10}%;--d:${spread(i) % 50 / 10}s"></i>`).join('');
  $('.city-far').innerHTML = Array.from({ length: 34 }, (_, i) => `<i style="height:${22 + spread(i + 7) % 50}%;flex:${1 + spread(i + 5) % 3}"></i>`).join('');
  const TOP = { dome: '<path d="M10 40a40 34 0 0 1 80 0zM48 6V0h4v6z"/>', flat: '<path d="M6 40V28h22v12zM60 40V20h26v20z"/>', clock: '<path d="M8 40L50 0l42 40z"/>', gable: '<path d="M0 40L50 8l50 32z"/>', arch: '<path d="M0 40V30q16-18 33 0q17-18 34 0q17-18 33 0v10z"/>', mast: '<path d="M20 40V26h60v14zM48 26V0h4v26z"/>' };
  row.innerHTML = BLOCKS.map(([name, w, h, top], b) => `<section class="block" style="--w:${w}" aria-label="${name}"><svg class="roof" viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden="true">${TOP[top]}</svg><div class="block-body">${Array.from({ length: w * h }, (_, i) => `<span class="pane" data-seat="${b}-${i}"></span>`).join('')}</div><p class="block-name">${name}</p>${top === 'clock' ? '<i class="week-flag" hidden></i>' : ''}</section>`).join('');

  function flags() {
    const w = d.war; if (!w) return;
    $$('.block', row).forEach((b, i) => { const o = w.owners[i]; b.classList.toggle('held', o !== null); b.style.setProperty('--held', o === null ? 'transparent' : w.colours[o]); $('.block-name', b).innerHTML = `${BLOCKS[i][0]}${o === null ? '' : `<small>House ${esc(w.names[o])}</small>`}`; });
    const f = $('.week-flag', row); f.hidden = w.flag === null; if (w.flag !== null) { f.style.setProperty('--held', w.colours[w.flag]); f.title = `House ${w.names[w.flag]} won last week`; }
  }
  Live.on('war', () => later());
  const taken = {};
  function draw() {
    flags();
    const now = Date.now(), people = d.studying.filter(p => p.ends > now), live = new Set(people.map(p => p.id));
    for (const id in taken) if (!live.has(+id)) delete taken[id];
    const used = new Set(Object.values(taken));
    people.forEach(p => { if (taken[p.id] !== undefined) return; let at = spread(p.id) % total; for (let n = 0; used.has(at) && n < total; n++) at = (at + 7) % total; used.add(at); taken[p.id] = at; });
    const bySeat = Object.fromEntries(people.map(p => [seats[taken[p.id]].join('-'), p])), dim = new Set(); for (let i = 0; dim.size < Math.min(d.earlier, total - people.length) && i < 900; i++) { const at = spread(i + 400) % total; if (!used.has(at)) dim.add(seats[at].join('-')); }
    $$('.pane', row).forEach(el => {
      const p = bySeat[el.dataset.seat], id = p ? String(p.id) : '';
      el.classList.toggle('dim', !p && dim.has(el.dataset.seat));
      if ((el.dataset.who || '') === id) return;
      el.dataset.who = id; el.classList.toggle('on', !!p); el.classList.toggle('mine', !!p?.me);
      el.innerHTML = p ? `<button type="button" data-id="${p.id}" aria-label="${p.me ? 'You' : esc(p.name || 'A student')}, studying">${Buddy.svg({ ...p.buddy, m: 'calm' })}</button>${p.me ? '<b>You</b>' : p.name ? `<b>${esc(p.name)}</b>` : ''}` : '';
    });
    const old = Object.fromEntries($$('.walker', street).map(w => [w.dataset.id, w]));
    street.replaceChildren(...d.strolling.map(p => old[p.id] || Object.assign(document.createElement('div'), { className: 'walker', innerHTML: `<b>${esc(p.me ? 'You' : p.name)}</b>${Buddy.html(p.buddy)}` })));
    $$('.walker', street).forEach((w, i) => { const p = d.strolling[i]; w.dataset.id = p.id; w.style.setProperty('--from', `${spread(p.id) % 70}%`); w.style.setProperty('--t', `${26 + spread(p.id + 5) % 22}s`); w.style.setProperty('--d', `-${spread(p.id + 9) % 20}s`); });
    $('.city-head .btn').hidden = people.some(p => p.me);
    const n = people.length; $('#cityLine').textContent = n ? `${n} window${n > 1 ? 's' : ''} lit right now${d.earlier ? `, ${d.earlier} more in the last day` : ''}. Tap one to say hello.` : 'Every window is dark right now. Yours could be the first.';
  }
  function open(p) {
    const left = () => Math.max(0, Math.round((p.ends - Date.now()) / 1000));
    $('#cardBody').innerHTML = `<div class="city-who">${Buddy.html({ ...p.buddy, m: 'happy' })}<h2 id="cardName">${p.me ? 'That’s you' : esc(p.name || `${p.buddy.n}’s human`)}</h2><p class="muted">Studying for another <b class="num" id="cardLeft">${Focus.clock(left())}</b></p></div><div class="row wrap" style="justify-content:center">${p.me ? '<a class="btn btn--main" href="/focus/">Open your timer</a>' : `<button class="btn btn--main" id="join">Sit down and join</button><button class="btn" id="wave">Wave 👋</button>${p.name ? `<a class="btn btn--quiet" href="/profile/${p.id}/">Profile</a>` : ''}`}<button class="btn btn--quiet" data-close>Close</button></div>`;
    card.showModal(); const t = setInterval(() => { const el = $('#cardLeft'); if (!card.open || !el) return clearInterval(t); el.textContent = Focus.clock(left()); }, 1000);
    $('[data-close]', card).onclick = () => card.close();
    $('#wave')?.addEventListener('click', async e => { const b = e.currentTarget; b.disabled = true; try { await post(`/wave/${p.id}/`); b.textContent = 'Waved'; Buddy.act($('.buddy', card), 'hop'); } catch (x) { b.disabled = false; showToast(x.why || 'They could not see that. Try again.', 'warning'); } });
    $('#join')?.addEventListener('click', () => {
      const now = Focus.get(), secs = left(); if (secs < 60) return showToast('They’re almost done. Start your own block instead.', 'info', '', 5000, '/focus/');
      if (now?.ends && now.phase === 'work' && !confirm('Your timer is already running. Switch to theirs?')) return;
      Focus.set({ work: 25, rest: 5, subject: '', plan: '', round: 1, ...now, phase: 'work', total: secs, left: secs, ends: Date.now() + secs * 1000 });
      if (!p.me) post(`/wave/${p.id}/`).catch(() => {}); showToast(`You sat down${p.name ? ` with ${p.name}` : ''}. Same finish line.`, 'success'); card.close(); setTimeout(load, 1200);
    });
  }
  card.addEventListener('click', e => { if (e.target === card) card.close(); });
  row.onclick = e => { const b = e.target.closest('[data-id]'); if (b) { const p = d.studying.find(x => x.id === +b.dataset.id); if (p) open(p); } };
  async function load() { try { d = await (await fetch('/api/campus/')).json(); draw(); } catch { } }
  let soon; const later = () => { clearTimeout(soon); soon = setTimeout(load, 700 + Math.random() * 900); };
  Live.on('campus', later); Live.on('here', later); Live.on('open', later); setInterval(() => { if (!document.hidden) load(); }, 45000); setInterval(draw, 10000);
  $('#showMe').onchange = async e => { try { await post('/api/buddy/', { hidden: e.target.checked ? 0 : 1 }); showToast(e.target.checked ? 'You’re on the campus again.' : 'Hidden. Nobody sees your window now.', 'success'); load(); } catch { e.target.checked = !e.target.checked; showToast('That was not saved. Try again.', 'error'); } };
  scroll.addEventListener('scroll', () => $('#city').style.setProperty('--x', scroll.scrollLeft), { passive: true });
  let from = null; scroll.onpointerdown = e => { if (e.pointerType === 'mouse' && !e.target.closest('button')) from = [e.clientX, scroll.scrollLeft]; };
  addEventListener('pointermove', e => { if (from) scroll.scrollLeft = from[1] - e.clientX + from[0]; }); addEventListener('pointerup', () => { from = null; });
  draw();
  const first = $('.pane.mine', row) || $('.pane.on', row); if (first) scroll.scrollLeft = first.getBoundingClientRect().left - innerWidth / 2;
})();
