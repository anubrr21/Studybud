(() => {
  const d = JSON.parse($('#skyData').textContent), cv = $('#space'), x = cv.getContext('2d'), esc = escapeHtml, card = $('#starCard'), HUES = [46, 330, 190, 265, 24, 150, 215, 300, 80, 0];
  let W, H, D, yaw = .5, pitch = .55, zoom = 760, goal = { x: 0, y: 0, z: 0, zoom: 620 }, at = { x: 0, y: 0, z: 0 }, ahead = 0, spin = true, picked = null, dirty = true, shots = [];
  let seed = 7; const rnd = () => { seed = Math.imul(seed ^ (seed >>> 15), 0x2c1b3c6d) + 0x9e3779b9 >>> 0; return seed / 4294967296; }, bell = () => (rnd() + rnd() + rnd() - 1.5) / 1.5;
  const sprite = (h, l = 68, s = 95) => { const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext('2d'), r = g.createRadialGradient(32, 32, 0, 32, 32, 32); r.addColorStop(0, '#fff'); r.addColorStop(.14, `hsl(${h} ${s}% ${l + 16}%)`); r.addColorStop(.36, `hsl(${h} ${s}% ${l}% / .32)`); r.addColorStop(1, `hsl(${h} ${s}% ${l}% / 0)`); g.fillStyle = r; g.fillRect(0, 0, 64, 64); return c; };
  const glow = HUES.map(h => sprite(h)), ember = sprite(12, 42, 60), white = sprite(230, 85, 60), rose = sprite(325, 70), sea = sprite(200, 70);
  const suns = [], stars = [];
  d.groups.forEach((g, i) => {
    const a = i * 2.4, r = i ? 90 + i * 34 : 0, s = { x: Math.cos(a) * r, y: bell() * 26, z: Math.sin(a) * r, g, hue: i % HUES.length, r: 9 + Math.min(16, Math.sqrt(g.minutes) * .5 + Math.sqrt(g.stars.length)), mine: true }; suns.push(s);
    const spread = 20 + 5 * Math.sqrt(g.stars.length);
    g.stars.forEach(t => { const u = rnd() * 6.283, v = 14 + Math.abs(bell()) * spread; stars.push({ x: s.x + Math.cos(u) * v, y: s.y + bell() * spread * .45, z: s.z + Math.sin(u) * v, t, sun: s }); });
  });
  const edge = 190 + d.groups.length * 34, bridges = [];
  d.friends.forEach((f, i) => {
    const a = .9 + i * 1.7, r = edge + 90, home = { x: Math.cos(a) * r, y: 40 * (i % 2 ? -1 : 1), z: Math.sin(a) * r, friend: f, r: 15, hue: (i + 3) % HUES.length }; suns.push(home);
    f.groups.forEach((t, n) => {
      const u = n * 2.1, v = 26 + n * 7, s = { x: home.x + Math.cos(u) * v, y: home.y + bell() * 12, z: home.z + Math.sin(u) * v, r: 4 + 8 * t.bright, hue: home.hue, moon: t.name, friend: f }; suns.push(s);
      const to = suns.find(m => m.mine && m.g.name.trim().toLowerCase() === t.name.trim().toLowerCase()) || suns[0];
      if (f.learn.includes(t.name) && to?.mine) bridges.push([s, to]);
    });
  });
  const dust = Array.from({ length: 420 }, (_, i) => { const r = Math.sqrt(rnd()) * (edge + 40), a = r / 95 + (i % 3) * 2.094 + bell() * .7; return { x: Math.cos(a) * r, y: bell() * 20, z: Math.sin(a) * r }; });
  const far = Array.from({ length: 160 }, () => [rnd(), rnd(), .3 + rnd() * .7]);
  const level = t => Lab.recall(t.ago + ahead, t.s), mean = g => g.stars.length ? g.stars.reduce((a, t) => a + level(t), 0) / g.stars.length : 0;

  function size() { const b = cv.getBoundingClientRect(); D = Math.min(2, devicePixelRatio || 1); W = b.width; H = b.height; cv.width = W * D; cv.height = H * D; dirty = true; }
  let cy, sy, cp, sp;
  const see = p => { const a = p.x - at.x, b = p.y - at.y, c = p.z - at.z, u = a * cy - c * sy, w = a * sy + c * cy, v = b * cp - w * sp, z = b * sp + w * cp + zoom; if (z < 24) return null; const k = Math.min(W, H) * 1.05 / z; return [W / 2 + u * k, H * .5 + v * k, k, z]; };
  function draw() {
    cy = Math.cos(yaw); sy = Math.sin(yaw); cp = Math.cos(pitch); sp = Math.sin(pitch); shots = [];
    x.setTransform(D, 0, 0, D, 0, 0); x.globalCompositeOperation = 'source-over'; x.globalAlpha = 1; x.fillStyle = '#070418'; x.fillRect(0, 0, W, H); x.fillStyle = '#fff';
    far.forEach(([a, b, c]) => { x.globalAlpha = c * .5; x.fillRect((a * W + yaw * 60 * c % W + W) % W, b * H, 1.4, 1.4); });
    x.globalCompositeOperation = 'lighter'; const put = (img, p, r, a) => { x.globalAlpha = a; x.drawImage(img, p[0] - r, p[1] - r, r * 2, r * 2); };
    dust.forEach((t, i) => { const p = see(t); if (p) put(i % 3 ? i % 3 > 1 ? rose : white : sea, p, (i % 4 ? 26 : 60) * p[2], i % 4 ? .06 : .035); });
    bridges.forEach(([a, b]) => { const p = see(a), q = see(b); if (!p || !q) return; x.globalAlpha = .85; x.strokeStyle = '#ffd257'; x.lineWidth = 2; x.setLineDash([3, 9]); x.lineDashOffset = -performance.now() / 45 % 12; x.beginPath(); x.moveTo(p[0], p[1]); x.quadraticCurveTo((p[0] + q[0]) / 2, Math.min(p[1], q[1]) - 70, q[0], q[1]); x.stroke(); x.setLineDash([]); });
    stars.forEach(s => { const p = see(s); if (!p) return; const v = level(s.t), r = (s.t.small ? 4 : 6.5) * (.55 + v * .75) * Math.max(.7, p[2]); put(v < .35 ? ember : glow[s.sun.hue], p, Math.max(2.2, r), .16 + .84 * v * v); if (s === picked) { x.globalAlpha = 1; x.strokeStyle = '#fff'; x.lineWidth = 2; x.beginPath(); x.arc(p[0], p[1], Math.max(10, r * .8), 0, 7); x.stroke(); } shots.push([p[0], p[1], Math.max(14, r), s, p[3]]); });
    x.textAlign = 'center'; const said = [];
    suns.forEach(s => {
      const p = see(s); if (!p) return; const v = s.mine ? mean(s.g) : 1, r = s.r * p[2] * 2.1; put(s.mine && v < .35 && s.g.stars.length ? ember : glow[s.hue], p, Math.max(6, r), s.mine ? .35 + .65 * (s.g.stars.length ? v : .5) : .9);
      const name = s.mine ? s.g.name : s.moon || s.friend.name; if (s.moon && p[2] < 1.1) return; const ly = p[1] + Math.max(9, r * .55) + 16, lw = name.length * 4.4; if (said.some(q => Math.abs(q[1] - ly) < 17 && Math.abs(q[0] - p[0]) < q[2] + lw)) { shots.push([p[0], p[1], Math.max(18, r * .7), s, p[3] - 5]); return; } said.push([p[0], ly, lw]); x.globalCompositeOperation = 'source-over'; x.globalAlpha = Math.min(1, .55 + p[2] * .5); x.fillStyle = s.mine || s.moon ? '#fff' : '#ffd257'; x.font = `600 ${s.moon ? 12 : 14}px "Instrument Sans", sans-serif`; x.fillText(name.length > 26 ? name.slice(0, 25) + '…' : name, p[0], ly); x.globalCompositeOperation = 'lighter';
      shots.push([p[0], p[1], Math.max(18, r * .7), s, p[3] - 5]);
    });
    x.globalCompositeOperation = 'source-over'; x.globalAlpha = 1;
  }
  let last = 0;
  function frame(t) {
    requestAnimationFrame(frame); if (document.hidden || t - last < 15) return; last = t; const still = isStill(), k = still ? 1 : .07; let move = dirty;
    if (spin && !still && !picked) { yaw += .0011; move = true; } ['x', 'y', 'z'].forEach(a => { if (Math.abs(goal[a] - at[a]) > .2) { at[a] += (goal[a] - at[a]) * k; move = true; } }); if (Math.abs(goal.zoom - zoom) > .5) { zoom += (goal.zoom - zoom) * k; move = true; } if (bridges.length && !still) move = true;
    if (move) { dirty = false; draw(); }
  }
  const fly = (p, z) => { goal = { x: p.x, y: p.y, z: p.z, zoom: z }; dirty = true; };
  const home = () => { picked = null; card.hidden = true; fly({ x: 0, y: 0, z: 0 }, Math.max(300, edge * (d.friends.length ? 1.75 : 1.5) * (W < 700 ? 1 : .82))); };
  function open(s) {
    picked = s; card.hidden = false; dirty = true; const close = `<button class="icon-btn" id="shut" aria-label="Fly back out">${icon('x')}</button>`;
    if (s.t) { fly(s, 130); const v = Math.round(level(s.t) * 100); card.innerHTML = `${close}<small>${esc(s.sun.g.name)}</small><h2>${esc(s.t.q)}</h2><p>${s.t.s ? `${v}% chance you’d remember this ${ahead ? `in ${ahead} days` : 'right now'}.` : 'You haven’t tried this one yet, so it barely shines.'}</p>${s.t.id ? '<button class="btn btn--main" id="light">Light it up</button>' : `<a class="btn btn--main" href="/vanishing/${s.t.note}/">Open the page</a>`}`; $('#light')?.addEventListener('click', () => Lab.run([s.t], { title: s.sun.g.name, async onGrade(c, g) { const r = await Lab.grade(c, g); s.t.ago = 0; s.t.s = g ? Math.max(s.t.s, r.interval || 1) : Math.max(.2, s.t.s * .25); dirty = true; }, onEnd() { open(s); } })); }
    else if (s.mine) { fly(s, 210); const v = Math.round(mean(s.g) * 100), low = s.g.stars.filter(t => t.id && level(t) < .7).sort((a, b) => level(a) - level(b)).slice(0, 12); card.innerHTML = `${close}<h2>${esc(s.g.name)}</h2><p>${s.g.stars.length ? `${s.g.stars.length} star${s.g.stars.length > 1 ? 's' : ''}, shining at ${v}%.` : 'A sun with no stars yet. Add cards or notes to grow some.'}${s.g.minutes ? ` ${hm(s.g.minutes)} studied.` : ''}</p>${low.length ? `<button class="btn btn--main" id="light">Relight ${low.length} dim star${low.length > 1 ? 's' : ''}</button>` : ''}`; $('#light')?.addEventListener('click', () => Lab.run(low, { title: s.g.name, async onGrade(c, g) { const r = await Lab.grade(c, g); c.ago = 0; c.s = g ? Math.max(c.s, r.interval || 1) : Math.max(.2, c.s * .25); dirty = true; }, onEnd() { open(s); } })); }
    else { const f = s.friend, at_ = suns.find(q => q.friend === f && !q.moon); fly(at_, 260); card.innerHTML = `${close}<h2>${esc(f.name)}’s galaxy</h2>${f.learn.length ? `<p>Shining where yours is dark:</p><div class="chips">${f.learn.map(n => `<button class="chip" data-ask="${esc(n)}">Ask about ${esc(n)}</button>`).join('')}</div>` : '<p>Nothing here that you don’t already know.</p>'}${f.teach.length ? `<p>You could teach them ${f.teach.map(esc).join(', ')}.</p>` : ''}`; $$('[data-ask]', card).forEach(b => { b.onclick = async () => { if (!confirm(`Send ${f.name} a message asking for 10 minutes of ${b.dataset.ask}?`)) return; b.disabled = true; try { const r = await post('/galaxy/ask/', { user: f.id, subject: b.dataset.ask }); showToast(`Asked ${f.name}`, 'success', '', 7000, `/chat/${r.chat}/`); } catch (e) { b.disabled = false; showToast(e.why || 'That was not sent. Try again.', 'error'); } }; }); }
    $('#shut').onclick = () => { home(); cv.focus(); };
  }
  const hands = new Map(); let moved = 0, gap = 0;
  cv.onpointerdown = e => { cv.setPointerCapture(e.pointerId); hands.set(e.pointerId, [e.clientX, e.clientY]); if (hands.size === 1) moved = 0; spin = false; gap = 0; };
  cv.onpointermove = e => { const p = hands.get(e.pointerId); if (!p) return; const a = e.clientX - p[0], b = e.clientY - p[1]; hands.set(e.pointerId, [e.clientX, e.clientY]); moved += Math.abs(a) + Math.abs(b); if (hands.size === 2) { const [q, r] = [...hands.values()], n = Math.hypot(q[0] - r[0], q[1] - r[1]); if (gap) goal.zoom = Math.max(60, Math.min(2200, goal.zoom * gap / n)); gap = n; } else { yaw += a * .005; pitch = Math.max(-1.4, Math.min(1.4, pitch + b * .005)); } dirty = true; };
  cv.onpointerup = cv.onpointercancel = e => { const one = hands.size === 1; hands.delete(e.pointerId); gap = 0; if (!one || moved > 8 || e.type === 'pointercancel') return; const b = cv.getBoundingClientRect(), px = e.clientX - b.left, py = e.clientY - b.top, hit = shots.map(s => [Math.hypot(s[0] - px, s[1] - py) - s[2], s]).filter(s => s[0] < 0).sort((m, n) => m[0] - n[0])[0]; if (hit) open(hit[1][3]); };
  cv.addEventListener('wheel', e => { e.preventDefault(); goal.zoom = Math.max(60, Math.min(2200, goal.zoom * (e.deltaY > 0 ? 1.12 : .89))); dirty = true; }, { passive: false });
  cv.onkeydown = e => { const k = { ArrowLeft: () => yaw -= .1, ArrowRight: () => yaw += .1, ArrowUp: () => pitch -= .1, ArrowDown: () => pitch += .1, '+': () => goal.zoom *= .85, '-': () => goal.zoom *= 1.15, Escape: home }[e.key]; if (k) { e.preventDefault(); spin = false; k(); dirty = true; } };
  const list = suns.filter(s => s.mine || !s.moon); $('#placesList').innerHTML = list.map((s, i) => `<button class="chip" data-go-to="${i}">${esc(s.mine ? s.g.name : s.friend.name)}</button>`).join(''); $('#placesList').onclick = e => { const b = e.target.closest('[data-go-to]'); if (b) { spin = false; open(list[b.dataset.goTo]); } };
  function line() { const all = stars.length, dim = stars.filter(s => level(s.t) < .5).length; $('#spaceLine').textContent = !all ? 'Dark for now. Review a flashcard and your first star appears.' : ahead ? `${dim} of ${all} stars would be fading.` : dim ? `${all} stars, ${dim} fading. Tap one to relight it.` : `${all} stars, all shining.`; }
  $('#ahead').oninput = e => { ahead = +e.target.value; $('#aheadText').textContent = `${ahead} day${ahead === 1 ? '' : 's'}`; dirty = true; line(); if (picked) open(picked); };
  $('#share').onchange = async e => { try { const r = await post('/galaxy/share/', { on: e.target.checked ? 1 : 0 }); showToast(r.shared ? 'Friends can see your subjects and how bright they are. Never your cards.' : 'Your galaxy is private again.', 'success'); } catch { e.target.checked = !e.target.checked; showToast('That was not saved. Try again.', 'error'); } };
  addEventListener('resize', size); size(); line(); home(); zoom = goal.zoom * 1.8; if (isStill()) zoom = goal.zoom; requestAnimationFrame(frame);
})();
