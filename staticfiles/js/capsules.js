(() => {
  const esc = escapeHtml, form = $('#buryForm'); let rec, take;
  const art = '<svg viewBox="0 0 100 130" aria-hidden="true"><g class="cap-lid"><path d="M18 52V46a32 32 0 0 1 64 0v6z" fill="#7566ee"/><path d="M12 50h76v12H12z" fill="#5a4ccc"/><circle cx="50" cy="30" r="7" fill="#ffd257"/></g><path d="M18 62h64v28a32 32 0 0 1-64 0z" fill="#8d80f5"/><path d="M34 92v-8a16 16 0 0 1 32 0v8z" fill="#ffd257"/><path d="M50 80v12" stroke="#1b1445" stroke-width="4" stroke-linecap="round"/><path d="M26 126h48" stroke="#000" stroke-width="6" opacity=".18" stroke-linecap="round"/></svg>';
  $$('.cap-art').forEach(e => { e.innerHTML = art; });
  const locks = () => { const v = form.lock.value; $$('[data-for]', form).forEach(f => { f.hidden = !f.dataset.for.split(' ').includes(v); }); $('#amountLabel').textContent = { hours: 'More hours', streak: 'Days in a row', level: 'Level' }[v] || ''; }; form.lock.onchange = locks; locks();
  $('#voice').onclick = async () => {
    const label = $('#voice span'); if (rec) return rec.stop();
    try { rec = await Play.record({ limit: 90, onLevel: (_, s) => { label.textContent = `Stop, ${Focus.clock(Math.max(0, Math.ceil(90 - s)))} left`; } }); } catch (e) { return showToast(e.why || 'Recording did not start.', 'warning'); }
    take = await rec.done; rec = null; label.textContent = 'Record again'; const p = $('#voicePlay'); if (p.src) URL.revokeObjectURL(p.src); p.src = URL.createObjectURL(take.blob); p.hidden = false;
  };
  $('#bury').addEventListener('close', () => rec?.stop());
  form.onsubmit = async e => {
    e.preventDefault(); if (rec) { rec.stop(); return showToast('Recording stopped. Listen back, then seal it.'); } const b = $('button.btn--main', form); b.disabled = true;
    try { await Play.upload('/api/capsules/', take?.blob, Object.fromEntries([...new FormData(form)])); showToast('Sealed. No peeking.', 'success'); setTimeout(() => location.reload(), 700); }
    catch (x) { b.disabled = false; showToast(x.why || 'That was not sealed. Try again.', 'error'); }
  };
  document.addEventListener('click', async e => {
    const b = e.target.closest('[data-cap]'); if (!b) return; const id = b.dataset.cap, fresh = b.classList.contains('ready');
    try {
      const d = await post(`/capsule/${id}/open/`); if (fresh) { b.classList.add('opening'); if (!isStill()) await new Promise(r => setTimeout(r, 900)); celebrate(); }
      const at = new Date(d.at).toLocaleDateString([], { day: 'numeric', month: 'long', year: 'numeric' });
      $('#letterBody').innerHTML = `<h2 id="letterFrom">${d.from ? `From ${esc(d.from)}` : 'From you'}, ${at}</h2>${d.text ? `<p class="letter-text">${esc(d.text)}</p>` : ''}${d.audio ? `<audio controls src="/capsule/${id}/audio/"></audio>` : ''}<button class="btn btn--quiet" id="shutLetter">Close</button>`;
      $('#letter').showModal(); $('#shutLetter').onclick = () => $('#letter').close(); if (fresh) $('#letter').addEventListener('close', () => location.reload(), { once: true });
    } catch (x) { showToast(x.why || 'That did not open. Try again.', 'warning'); }
  });
})();
