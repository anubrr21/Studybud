(() => {
  const L = '#ffd257', W = '#fff';
  const ART = {
    future: `<circle cx="50" cy="44" r="33" fill="#b9a8ff"/><path d="M27 42a24 24 0 0 1 18-20" stroke="${W}" stroke-width="6" fill="none" stroke-linecap="round"/><path d="M36 62V48a14 14 0 0 1 28 0v14z" fill="#5a4ccc"/><circle cx="45" cy="49" r="3.500" fill="${L}"/><circle cx="55" cy="49" r="3.500" fill="${L}"/><path d="M22 76h56l8 16H14z" fill="${L}"/>`,
    notes: `<path d="M18 8h52l14 14v70H18z" fill="${W}"/><path d="M28 32h30M28 46h12M54 46h18M28 60h22M28 74h8" stroke="#1f5f8a" stroke-width="6" stroke-linecap="round"/><path d="M46 46h2M58 60h14M44 74h28M64 32h8" stroke="#a9cbe0" stroke-width="6" stroke-linecap="round" stroke-dasharray="1 9"/>`,
    galaxy: `<g fill="none" stroke-linecap="round" stroke-width="6"><path d="M50 50c4-10 20-8 20 6 0 18-30 26-44 8-14-20 4-50 34-46" stroke="#ff9ec4"/><path d="M50 50c-4 10-20 8-20-6 0-18 30-26 44-8 14 20-4 50-34 46" stroke="#8fe6ff"/></g><circle cx="50" cy="50" r="8" fill="${L}"/><circle cx="16" cy="22" r="3" fill="${W}"/><circle cx="86" cy="78" r="3" fill="${W}"/>`,
    echo: `<path d="M58 14a36 36 0 1 0 28 54A30 30 0 0 1 58 14z" fill="${L}"/><path d="M66 34q8 8 0 18M76 26q14 16 0 34" stroke="${W}" stroke-width="5" fill="none" stroke-linecap="round"/>`,
    sky: `<path d="M20 70L38 30 62 44 82 18M62 44l10 36" stroke="${W}" stroke-width="3" stroke-dasharray="2 7" stroke-linecap="round" fill="none"/>${[[20, 70, 9], [38, 30, 11], [62, 44, 8], [82, 18, 10], [72, 80, 10]].map(([x, y, r]) => `<path transform="translate(${x} ${y}) scale(${r / 10})" d="M0-12l3 9 9 3-9 3-3 9-3-9-9-3 9-3z" fill="${L}"/>`).join('')}`,
    mirror: `<ellipse cx="50" cy="42" rx="31" ry="35" fill="${L}"/><ellipse cx="50" cy="42" rx="23" ry="27" fill="#c9f4ff"/><path d="M36 60V44a14 14 0 0 1 28 0v16z" fill="#5a4ccc"/><circle cx="45" cy="46" r="3" fill="${L}"/><circle cx="55" cy="46" r="3" fill="${L}"/><path d="M50 76v18" stroke="${L}" stroke-width="10" stroke-linecap="round"/>`,
  };
  $$('[data-lab]').forEach(el => { el.innerHTML = `<svg viewBox="0 0 100 100" aria-hidden="true">${ART[el.dataset.lab]}</svg>`; });

  let lock, wanted = false;
  const hold = async () => { try { lock = await navigator.wakeLock?.request('screen'); } catch { } };
  document.addEventListener('visibilitychange', () => { if (wanted && !document.hidden) hold(); });
  const NOTES = [0, 2, 4, 7, 9, 12, 14, 16];

  const Lab = window.Lab = {
    recall: (days, s) => s ? 1 / (1 + Math.max(0, days) / (9 * s)) : .05,
    awake(on) { wanted = on; if (on) hold(); else { lock?.release().catch(() => {}); lock = null; } },
    cue(ac, out, id, at = ac.currentTime, vol = .2) {
      let x = Math.imul(id + 77, 0x9e3779b1) >>> 0; const roll = n => { x = Math.imul(x ^ (x >>> 15), 0x2c1b3c6d) >>> 0; return x % n; };
      const kind = roll(4), root = 57 + roll(5) * 2, gap = [.16, .24, .34][roll(3)], tune = Array.from({ length: 3 + roll(2) }, () => NOTES[roll(8)]);
      tune.forEach((n, i) => {
        const f = 440 * 2 ** ((root + n - 69) / 12), t = at + i * gap;
        [[1, 1], [[2, .3], [3.93, .22], [1.005, .8], [.5, .5]][kind]].forEach(([k, v]) => {
          const o = ac.createOscillator(), g = ac.createGain(), len = [1.6, .5, 2, .9][kind]; o.type = kind === 3 ? 'triangle' : 'sine'; o.frequency.value = f * k;
          g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(vol * v, t + (kind === 2 ? .12 : .01)); g.gain.exponentialRampToValueAtTime(.0001, t + len); o.connect(g).connect(out); o.start(t); o.stop(t + len + .05);
        });
      });
    },
    run(cards, { title = 'Review', grades = [['Forgot', 0], ['Hard', 1], ['Good', 2], ['Easy', 3]], onShow, onGrade, onEnd } = {}) {
      const box = document.createElement('dialog'); box.className = 'sheet runner'; box.setAttribute('aria-labelledby', 'runQ'); document.body.append(box); let i = 0, stopped = true;
      const show = () => {
        const c = cards[i]; box.innerHTML = `<div class="sheet-head"><p class="muted">${escapeHtml(title)}, ${i + 1} of ${cards.length}</p><button class="icon-btn" data-shut aria-label="Stop here">${icon('x')}</button></div><div class="sheet-body relic"><h2 id="runQ">${escapeHtml(c.q)}</h2><div data-back hidden><p class="relic-a">${escapeHtml(c.a)}</p><div class="row wrap" style="justify-content:center">${grades.map(([t, g], n) => `<button class="btn ${n === grades.length - (grades.length > 2 ? 2 : 1) ? 'btn--main' : ''}" data-g="${g}">${t}</button>`).join('')}</div></div><button class="btn btn--main" data-flip>Show the answer</button></div>`;
        $('[data-shut]', box).onclick = () => box.close(); $('[data-flip]', box).onclick = e => { e.target.hidden = true; $('[data-back]', box).hidden = false; $('.btn--main[data-g]', box).focus(); }; onShow?.(c);
        $$('[data-g]', box).forEach(b => { b.onclick = async () => {
          $$('[data-g]', box).forEach(x => { x.disabled = true; });
          try { await onGrade(c, +b.dataset.g); } catch { $$('[data-g]', box).forEach(x => { x.disabled = false; }); return showToast('That answer was not saved. Try again.', 'error'); }
          if (++i < cards.length) { show(); $('[data-flip]', box).focus(); } else { stopped = false; box.close(); }
        }; });
      };
      box.onclose = () => { box.remove(); onEnd?.({ done: i, stopped }); }; show(); box.showModal(); $('[data-flip]', box).focus();
    },
    async grade(c, g) { const r = await post(`/flashcard/${c.id}/grade/`, { grade: g }); document.dispatchEvent(new CustomEvent('card-hit', { detail: r.hits || [] })); return r; },
  };
})();
