(() => {
  const d = JSON.parse($('#teachData').textContent), esc = escapeHtml, lesson = $('#lesson'), pupil = $('#pupil'), room = $('#class'); let at = 0, rec, take, url;
  const ASK = ['I’ve never heard of this. Explain it like I’m five?', 'Everyone keeps saying this and I just nod. What is it?', 'Pretend I’m very small and very curious.', 'I tried to look it up but I can’t read. Tell me?'];
  Buddy.draw(pupil, { ...d.buddy, m: 'calm' });
  const parts = a => { const p = a.split(/\n+|(?<=[.;])\s+/).map(x => x.trim()).filter(Boolean); return p.length > 8 ? p.slice(0, 7).concat(p.slice(7).join(' ')) : p; };
  const step = s => { room.dataset.step = s; }, card = () => d.cards[at];
  function ask() {
    step('ask'); if (url) { URL.revokeObjectURL(url); url = null; } take = null; Buddy.draw(pupil, { ...d.buddy, m: 'calm' });
    if (!d.cards.length) { lesson.innerHTML = '<h2>I’m ready to learn</h2><p class="muted">Make a flashcard deck and I’ll ask you about it.</p><a class="btn btn--main" href="/flashcards/">Make a deck</a>'; return; }
    lesson.innerHTML = `<p class="said">${ASK[at % ASK.length]}</p><h2>${esc(card().q)}</h2><p class="muted small">From ${esc(card().deck)}. You have 90 seconds.</p><div class="row wrap"><button class="btn btn--main" id="go">${icon('mic')}Start explaining</button><button class="btn btn--quiet" id="other">Ask me another</button></div>`;
    $('#go').onclick = listen; $('#other').onclick = () => { at = (at + 1) % d.cards.length; ask(); Buddy.act(pupil, 'wiggle'); };
  }
  async function listen() {
    try { rec = await Play.record({ limit: 90, onLevel: (v, s) => { room.style.setProperty('--loud', Math.min(1, v * 2.400)); const t = $('#recTime'); if (t) t.textContent = Focus.clock(Math.max(0, Math.ceil(90 - s))); } }); } catch (e) { return showToast(e.why || 'Recording did not start.', 'warning'); }
    step('listen'); lesson.innerHTML = `<p class="said">Mm-hm. Go on…</p><h2>${esc(card().q)}</h2><p class="rec-time num" id="recTime">1:30</p><button class="btn btn--main" id="stop">I’m done</button>`; $('#stop').onclick = () => rec.stop();
    const nod = setInterval(() => Buddy.act(pupil, Math.random() < .5 ? 'hop' : 'wiggle'), 4200);
    take = await rec.done; clearInterval(nod); room.style.setProperty('--loud', 0); if (take.seconds < 2) { showToast('That was very short. Try once more.'); return ask(); } check();
  }
  function check() {
    step('check'); url = URL.createObjectURL(take.blob); const list = parts(card().a);
    lesson.innerHTML = `<p class="said">Did you say all of this? Tick what you covered.</p><audio controls src="${url}"></audio><div class="covered">${list.map((p, i) => `<label><input type="checkbox" data-part="${i}"><span>${esc(p)}</span></label>`).join('')}</div><label class="switch">Let friends hear this one <input type="checkbox" id="share"></label><div class="row wrap"><button class="btn btn--main" id="keep">Finish the lesson</button><button class="btn btn--quiet" id="again">Try again</button></div>`;
    $('#again').onclick = ask; $('#keep').onclick = async e => {
      const got = $$('[data-part]:checked', lesson).length, part = got / list.length; e.target.disabled = true;
      try {
        const saved = await Play.upload('/api/teach/', take.blob, { card: card().id, got, parts: list.length, seconds: take.seconds, shared: $('#share').checked ? 1 : 0 });
        const g = await post(`/flashcard/${card().id}/grade/`, { grade: part >= .99 ? 2 : part >= .5 ? 1 : 0 }).catch(() => null); if (g) document.dispatchEvent(new CustomEvent('card-hit', { detail: g.hits || [] }));
        d.mine.unshift(saved.take); lists(); done(got, list.length);
      } catch (x) { e.target.disabled = false; showToast(x.why || 'That lesson was not saved. Try again.', 'error'); }
    };
  }
  function done(got, of) {
    const all = got === of, half = got / of >= .5; step('done'); Buddy.draw(pupil, { ...d.buddy, m: half ? 'happy' : 'sleepy' }); Buddy.act(pupil, all ? 'cheer' : half ? 'hop' : 'sad'); if (all) celebrate();
    lesson.innerHTML = `<p class="said">${all ? 'I get it! I actually get it!' : half ? 'I think I nearly get it.' : 'I’m still a bit lost. Can we do this one again tomorrow?'}</p><h2>${got} of ${of} covered</h2><p class="muted">${all ? 'This card moves further away in your reviews.' : 'This card will come back sooner in your reviews.'}</p><div class="row wrap"><button class="btn btn--main" id="next">Teach another</button></div>`;
    $('#next').onclick = () => { at = (at + 1) % d.cards.length; ask(); };
  }
  function lists() {
    const row = t => `<article class="take" data-take="${t.id}"><div><b>${esc(t.q)}</b><small>${t.mine ? '' : `${esc(t.who)}, `}${t.got} of ${t.parts} covered, ${new Date(t.at).toLocaleDateString([], { day: 'numeric', month: 'short' })}</small></div><audio controls preload="none" src="/take/${t.id}/"></audio>${t.mine ? `<div class="row"><button class="chip" data-share aria-pressed="${t.shared}">${t.shared ? 'Friends can hear it' : 'Only you'}</button><button class="icon-btn" data-gone aria-label="Delete this lesson">${icon('trash')}</button></div>` : ''}</article>`;
    $('#mine').innerHTML = d.mine.map(row).join('') || '<p class="muted">Your explanations are kept here so you can hear yourself improve.</p>'; $('#friends').innerHTML = d.friends.map(row).join('') || '<p class="muted">When a friend shares a lesson, it lands here.</p>';
  }
  $('#mine').onclick = async e => {
    const el = e.target.closest('[data-take]'), id = +el?.dataset.take, t = d.mine.find(x => x.id === id); if (!t) return;
    try { if (e.target.closest('[data-share]')) { t.shared = (await post(`/take/${id}/share/`)).shared; lists(); } if (e.target.closest('[data-gone]') && confirm('Delete this lesson? You can’t get it back.')) { await post(`/take/${id}/remove/`); d.mine = d.mine.filter(x => x !== t); lists(); } } catch { showToast('That did not work. Try again.', 'error'); }
  };
  ask(); lists();
})();
