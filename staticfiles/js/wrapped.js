(() => {
  const w = JSON.parse($('#wrapData').textContent), esc = escapeHtml, slide = $('#slide'), story = $('#story'), LONG = 5200;
  const hours = m => m >= 60 ? (m / 60).toFixed(m % 60 && m < 6000 ? 1 : 0) : String(m), unit = m => m >= 60 ? (m === 60 ? 'hour' : 'hours') : 'minutes', plural = (n, t) => `${n.toLocaleString()} ${t}${n === 1 ? '' : 's'}`;
  const who = (m, cls = '') => Buddy.html({ ...w.buddy, m }, cls), peak = Math.max(1, ...w.bars);
  const SAME = w.total >= 600 ? `That’s ${Math.round(w.total / 150)} movies you didn’t watch.` : w.total >= 120 ? `That’s about ${Math.round(w.total / 45)} lectures, by choice.` : 'Small start. They all are.';
  const slides = !w.total && !w.cards ? [['#2c2266', `${who('new', 'xl')}<h2>Your story starts with one block</h2><p>Finish a focus session and come back. ${esc(w.buddy.n)} is saving the first page.</p>`]] : [
    ['#2c2266', `${who('happy', 'xl')}<p class="st-kick">${esc(w.label)}</p><h2>${esc(w.name)}, you left the light on</h2>`],
    ['#7566ee', `<p class="st-kick">You studied for</p><b class="st-num" data-to="${hours(w.total)}">${hours(w.total)}</b><h2>${unit(w.total)}</h2><p>${SAME}${w.before && w.total > w.before ? ` And ${hours(w.total - w.before)} ${unit(w.total - w.before)} more than the time before.` : ''}</p>`],
    ['#0e8a80', `<p class="st-kick">You showed up</p><b class="st-num">${w.days}</b><h2>${w.days === 1 ? 'day' : 'days'} out of ${w.length}</h2><div class="st-bars">${w.bars.map((m, i) => `<i style="--v:${m / peak};--n:${i / w.bars.length}"></i>`).join('')}</div>${w.top_day ? `<p>${esc(w.top_day)} was the big one: ${hours(w.top_minutes)} ${unit(w.top_minutes)}.</p>` : ''}`],
    ...(w.subjects.length ? [['#cf4a34', `<p class="st-kick">Your heart belonged to</p><h2 class="st-big">${esc(w.subjects[0].name)}</h2><ol class="st-list">${w.subjects.map((s, i) => `<li style="--v:${s.min / w.subjects[0].min};--n:${i}"><span>${esc(s.name)}</span><b>${hm(s.min)}</b></li>`).join('')}</ol>`]] : []),
    ...(w.type ? [['#1b1445', `${who('happy', 'xl')}<p class="st-kick">Your type is</p><h2 class="st-big">${w.type[0]}</h2><p>${w.type[1]}${w.longest >= 20 ? ` Longest sitting: ${hm(w.longest)}.` : ''}</p>`]] : []),
    ...(w.damage || w.duels || w.beaten || w.cards ? [['#a63fc0', `<span class="monster st-beast">${Buddy.monster(1)}</span><p class="st-kick">You also</p><ul class="st-facts">${[w.damage && `hit monsters for <b>${w.damage.toLocaleString()}</b>`, w.beaten && `beat <b>${plural(w.beaten, 'boss').replace('bosss', 'bosses')}</b>`, w.duels && `won <b>${plural(w.duels, 'duel')}</b>`, w.cards && `reviewed <b>${plural(w.cards, 'card')}</b>`].filter(Boolean).map(t => `<li>${t}</li>`).join('')}</ul>`]] : []),
    ['#ffd257', '', true],
  ];
  const last = slides.length - 1; let at = 0, began = 0, spent = 0, paused = isStill();
  $('#bars').innerHTML = slides.map(() => '<i><i></i></i>').join('');

  async function picture() {
    const W = 1080, H = 1920, c = Object.assign(document.createElement('canvas'), { width: W, height: H }), x = c.getContext('2d');
    await Promise.all([document.fonts.load('400 90px "Bagel Fat One"', 'StudyBuddy'), document.fonts.load('700 90px "Bricolage Grotesque"', 'Hours')]).catch(() => {});
    x.fillStyle = '#ffd257'; x.fillRect(0, 0, W, H);
    const arch = (l, t, a, h) => { x.beginPath(); x.moveTo(l, t + h); x.lineTo(l, t + a / 2); x.arc(l + a / 2, t + a / 2, a / 2, Math.PI, 0); x.lineTo(l + a, t + h); x.closePath(); x.fill(); };
    x.fillStyle = '#7566ee'; arch(90, 610, 900, 1310);
    const img = new Image(); img.src = 'data:image/svg+xml,' + encodeURIComponent(Buddy.svg({ ...w.buddy, m: 'happy' }).replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" width="560" height="690" ')); await img.decode(); x.drawImage(img, 260, 190, 560, 690);
    x.textAlign = 'center'; const text = (t, y, size, color, font = '700 SIZEpx "Bricolage Grotesque", sans-serif') => { let s = size; do { x.font = font.replace('SIZE', s); s -= 4; } while (x.measureText(t).width > 780 && s > 30); x.fillStyle = color; x.fillText(t, W / 2, y); };
    text(w.name, 190, 76, '#1b1445'); text(`${hours(w.total)} ${unit(w.total)}`, 1040, 150, '#ffffff'); text(`${w.label.toLowerCase()} on StudyBuddy`, 1110, 46, '#e4dfff');
    const facts = [w.type && w.type[0], w.subjects[0] && `Mostly ${w.subjects[0].name}`, `${w.days} of ${w.length} days`, w.streak > 1 && `${w.streak} days in a row`, w.damage && `${w.damage.toLocaleString()} monster damage`, w.duels && plural(w.duels, 'duel') + ' won'].filter(Boolean).slice(0, 5);
    facts.forEach((f, i) => { const y = 1190 + i * 108; x.fillStyle = 'rgb(255 255 255 / .14)'; x.beginPath(); x.roundRect(160, y, 760, 88, 24); x.fill(); text(f, y + 60, 46, '#ffffff', '600 SIZEpx "Instrument Sans", sans-serif'); });
    text('StudyBuddy', 1850, 84, '#ffd257', '400 SIZEpx "Bagel Fat One", sans-serif');
    return c;
  }
  let made; const image = () => made ||= picture();
  function show(n) {
    at = Math.max(0, Math.min(last, n)); spent = 0; began = performance.now();
    const [bg, html, card] = slides[at]; story.style.setProperty('--bg', bg); story.classList.toggle('light', !!card);
    slide.className = ''; void slide.offsetWidth; slide.className = 'in';
    if (card) { slide.innerHTML = '<div class="st-card"></div>'; image().then(c => { const i = new Image(); i.alt = `${w.name}: ${hours(w.total)} ${unit(w.total)} of study`; i.src = c.toDataURL('image/png'); $('.st-card', slide)?.append(i); }); }
    else slide.innerHTML = html;
    const num = $('[data-to]', slide); if (num && !isStill()) { const to = +num.dataset.to, dot = num.dataset.to.includes('.') ? 1 : 0, t0 = performance.now(); const step = t => { const k = Math.min(1, (t - t0) / 1200); num.textContent = (to * (1 - (1 - k) ** 3)).toFixed(dot); if (k < 1 && num.isConnected) requestAnimationFrame(step); }; requestAnimationFrame(step); }
    const b = $('.buddy', slide); if (b) setTimeout(() => Buddy.act(b, 'cheer'), 500);
  }
  (function loop(t) {
    if (!paused && !document.hidden) spent += Math.min(100, t - began); began = t;
    $$('#bars > i > i').forEach((el, i) => { el.style.transform = `scaleX(${i < at ? 1 : i > at ? 0 : at === last ? 1 : Math.min(1, spent / LONG)})`; });
    if (spent > LONG && at < last) show(at + 1); requestAnimationFrame(loop);
  })(performance.now());
  const hold = v => { paused = v; $('#hold').textContent = v ? 'Play' : 'Pause'; }; hold(paused);
  $('#hold').onclick = () => { if (at === last && paused) show(0); hold(!paused); };
  $('#next').onclick = () => show(at + 1); $('#prev').onclick = () => show(at - 1);
  document.addEventListener('keydown', e => { if (e.target.closest('input, dialog')) return; if (e.key === 'ArrowRight') show(at + 1); if (e.key === 'ArrowLeft') show(at - 1); });
  const file = async () => new File([await new Promise(async r => (await image()).toBlob(r, 'image/png'))], 'studybuddy-wrapped.png', { type: 'image/png' });
  const save = f => { const a = document.createElement('a'); a.href = URL.createObjectURL(f); a.download = f.name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000); };
  $('#saveIt').onclick = async () => save(await file());
  $('#shareIt').onclick = async () => { const f = await file(); if (navigator.canShare?.({ files: [f] })) { try { await navigator.share({ files: [f], title: 'My Study Wrapped' }); } catch (e) { if (e.name !== 'AbortError') save(f); } } else { save(f); showToast('Saved. Post the picture wherever you like.', 'success'); } };
  show(0);
})();
