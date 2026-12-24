(() => {
  const d = JSON.parse($('#tripData').textContent), esc = escapeHtml, found = d.places.filter(p => p.times), by = Object.fromEntries(d.places.map(p => [p.id, p]));
  const X = i => { const r = Math.floor(i / 4), c = i % 4; return 12 + (r % 2 ? 3 - c : c) * 25.300; }, Y = i => 13 + Math.floor(i / 4) * 24.600;
  const path = d.places.map((_, i) => `${i ? 'L' : 'M'}${X(i)} ${Y(i)}`).join('');
  $('#atlas').innerHTML = `<svg class="trail" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="${path}"/></svg>${d.places.map((p, i) => `<button type="button" class="spot ${p.times ? 'seen' : ''}" data-id="${p.id}" style="left:${X(i)}%;top:${Y(i)}%"><span>${p.times ? Play.scene(p.id) : '<b>?</b>'}</span><em>${p.times ? esc(p.name) : `${p.min}+ min`}</em></button>`).join('')}<span class="walker-b" id="walker">${Buddy.html(d.buddy)}</span>`;
  const walker = $('#walker');
  function tick() {
    const f = Focus.get(), out = f?.ends && f.phase === 'work' && f.ends > Date.now(), left = out ? Focus.left(f) : 0;
    if (out) {
      const part = 1 - left / f.total, far = d.places.findLastIndex(p => p.min <= f.total / 60), at = Math.max(0, part * Math.max(1, far)), i = Math.floor(at), k = at - i, n = Math.min(15, i + 1);
      walker.style.left = `${X(i) + (X(n) - X(i)) * k}%`; walker.style.top = `${Y(i) + (Y(n) - Y(i)) * k}%`;
    } else { walker.style.left = `${X(0)}%`; walker.style.top = `${Y(0) - 3}%`; }
    walker.classList.toggle('out', !!out);
    $('#tripLine').textContent = out ? `${d.buddy.n} is out exploring. Back in ${Focus.clock(left)}.` : `${d.buddy.n} explores while you focus. ${found.length} of ${d.places.length} places found. Longer sessions reach further.`;
  }
  $('#roomHead').textContent = `${d.buddy.n}’s room`;
  const shelf = d.places.map(p => p.times ? `<button type="button" class="keep" data-id="${p.id}" title="${esc(p.item)}">${Play.item(p.id)}</button>` : '<i class="gap"></i>');
  $('#den').innerHTML = `<div class="shelves">${[0, 8].map(n => `<div class="plank">${shelf.slice(n, n + 8).join('')}</div>`).join('')}</div><button type="button" class="den-buddy" id="denBuddy" aria-label="Play with ${esc(d.buddy.n)}">${Buddy.svg(d.buddy)}</button>${found.length ? '' : '<p>Nothing here yet. Focus for 10 minutes and it’ll bring something home.</p>'}`;
  $('#cards').innerHTML = d.cards.map(c => `<button type="button" class="mini-card" data-id="${c.id}" data-when="${new Date(c.at).toLocaleDateString([], { day: 'numeric', month: 'short' })}, ${c.min} minutes">${Play.scene(c.id)}<b>${esc(by[c.id].name)}</b><small>${new Date(c.at).toLocaleDateString([], { day: 'numeric', month: 'short' })}</small></button>`).join('') || '<p class="muted">Your first postcard arrives after a focus block of 10 minutes or more.</p>';
  document.addEventListener('click', e => {
    if (e.target.closest('#denBuddy')) return Buddy.act($('#denBuddy'), 'cheer');
    const b = e.target.closest('.spot, .keep, .mini-card'); if (!b) return; const p = by[b.dataset.id];
    if (!p.times) return showToast(`Undiscovered. A focus block of ${p.min} minutes or more might reach it.`);
    $('#lookBody').innerHTML = `${Play.postcard(p, d.buddy, b.dataset.when || `${p.item}. Visited ${p.times} time${p.times > 1 ? 's' : ''}.`)}<div class="row" style="justify-content:center;margin-top:16px"><button class="btn btn--quiet" data-close>Close</button></div>`; $('#look').showModal(); $('#look [data-close]').onclick = () => $('#look').close();
  });
  document.addEventListener('focus-logged', e => { if (e.detail.trip) $('#tripLine').textContent = 'It’s back! Reload to see what it brought.'; });
  tick(); setInterval(tick, 1000);
})();
