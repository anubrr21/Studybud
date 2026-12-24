(() => {
  const d = JSON.parse($('#noteData').textContent), layer = $('#words'), bar = $('#gapBar'), text = $('#gapText'), queue = [...d.ask]; let at = null, right = 0, asked = 0, busy = false;
  layer.innerHTML = d.words.map((w, i) => w.gone ? `<span class="gap ${w.new ? 'new' : ''}" data-i="${i}" style="left:${w.b[0] * 100}%;top:${w.b[1] * 100}%;width:${w.b[2] * 100}%;height:${w.b[3] * 100}%;--c:${w.c};--n:${i % 14}"></span>` : '').join('');
  const cell = i => $(`[data-i="${i}"]`, layer), clean = s => s.normalize('NFKD').toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');
  const near = (a, b) => { if (a === b) return true; if (/^\d+$/.test(b)) return false; const room = b.length > 8 ? 2 : b.length > 4 ? 1 : 0; if (Math.abs(a.length - b.length) > room) return false; let row = Array.from({ length: b.length + 1 }, (_, i) => i); for (let i = 1; i <= a.length; i++) { const next = [i]; for (let j = 1; j <= b.length; j++) next[j] = Math.min(next[j - 1] + 1, row[j] + 1, row[j - 1] + (a[i - 1] !== b[j - 1])); row = next; } return row[b.length] <= room; };
  const say = () => { $('#noteLine').textContent = `${d.gone} of ${d.words.length} words have vanished. ${queue.length ? `${queue.length} to fill in today.` : d.days ? 'You’re done for today. More disappear tomorrow.' : 'It’s all in your head now.'}`; $('#fill').hidden = !queue.length || !bar.hidden; };
  function next() {
    if (at !== null) cell(at)?.classList.remove('asking'); at = queue[0]; if (at === undefined) { bar.hidden = true; at = null; say(); if (asked) { showToast(`${right} of ${asked} from memory`, 'success'); if (right === asked) celebrate(); } return; }
    bar.hidden = false; const c = cell(at); c.classList.add('asking'); c.scrollIntoView({ block: 'center', behavior: isStill() ? 'auto' : 'smooth' }); text.value = ''; $('#gapLabel').textContent = `What was here? ${queue.length} left`; text.focus({ preventScroll: true }); say();
  }
  async function answer(guess) {
    if (busy || at === null) return; busy = true; const w = d.words[at], ok = !!guess && near(clean(guess), clean(w.t)), c = cell(at);
    try { await post(`/vanishing/${d.id}/answer/`, { i: at, ok: ok ? 1 : 0 }); } catch { busy = false; return showToast('That was not saved. Try again.', 'error'); }
    c.classList.add(ok ? 'right' : 'wrong'); c.innerHTML = `<em>${escapeHtml(w.t)}</em>`; $('#gapLabel').textContent = ok ? 'Yes!' : `It was “${w.t}”. It stays visible until tomorrow.`; asked++; right += ok; queue.shift(); setTimeout(() => { busy = false; if (!ok) c.classList.add('back'); next(); }, ok ? 650 : 1900);
  }
  bar.onsubmit = e => { e.preventDefault(); if (text.value.trim()) answer(text.value); }; $('#gapSkip').onclick = () => answer(''); $('#fill').onclick = next;
  layer.onclick = e => { const g = e.target.closest('[data-i]'), i = g && +g.dataset.i; if (g && queue.includes(i) && !busy) { queue.splice(queue.indexOf(i), 1); queue.unshift(i); next(); } };
  const peek = $('#peek'), on = v => layer.classList.toggle('peeking', v); peek.onpointerdown = () => on(true); ['pointerup', 'pointerleave', 'pointercancel', 'blur'].forEach(t => peek.addEventListener(t, () => on(false))); peek.onkeydown = e => { if (e.key === ' ' || e.key === 'Enter') on(true); }; peek.onkeyup = () => on(false); peek.oncontextmenu = e => e.preventDefault();
  say();
})();
