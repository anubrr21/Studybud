(() => {
  const { room } = document.currentScript.dataset, me = +document.body.dataset.user, box = $('#radio'), esc = escapeHtml;
  let show = JSON.parse($('#radioData').textContent), focus = JSON.parse($('#focusData').textContent), online = null, tuned = false, ac, out, skew = show ? show.now - Date.now() : 0, last = 0, loop, noiseBuf, rec, shownKey = '';
  const beds = {}, NAMES = { lofi: ['Lamp Light', 'Slow beats'], space: ['Deep Space', 'Long, floating chords'], piano: ['Empty Piano', 'A few notes at a time'], arcade: ['Arcade', 'Quick and bright'] }, MIX = { rain: 'Rain', waves: 'Waves', fire: 'Fireplace', brown: 'Low hum' };
  const hash = n => { let x = Math.imul(n ^ 0x9e3779b9, 0x85ebca6b); x ^= x >>> 13; x = Math.imul(x, 0xc2b2ae35); return ((x ^ (x >>> 16)) >>> 0) / 4294967296; };
  const hz = m => 440 * 2 ** ((m - 69) / 12);

  function setup() {
    ac = new AudioContext(); out = ac.createGain(); out.gain.value = (+(store.get('sb-radio-vol') ?? 60) / 100) ** 2; const squash = ac.createDynamicsCompressor(); out.connect(squash).connect(ac.destination);
    noiseBuf = ac.createBuffer(1, ac.sampleRate * 5, ac.sampleRate); const d = noiseBuf.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    const echo = ac.createDelay(1), back = ac.createGain(); echo.delayTime.value = .38; back.gain.value = .32; echo.connect(back).connect(echo); echo.connect(out); setup.echo = echo;
    for (const k in MIX) {
      const src = ac.createBufferSource(), f = ac.createBiquadFilter(), g = ac.createGain(); src.buffer = noiseBuf; src.loop = true; g.gain.value = 0;
      f.type = 'lowpass'; f.frequency.value = { rain: 5200, waves: 620, fire: 900, brown: 170 }[k]; let head = src;
      if (k === 'rain' || k === 'fire') { const h = ac.createBiquadFilter(); h.type = 'highpass'; h.frequency.value = k === 'rain' ? 900 : 260; head = src.connect(h); }
      const wob = ac.createGain(); head.connect(f).connect(wob).connect(g).connect(out);
      if (k === 'waves' || k === 'fire') { const o = ac.createOscillator(), a = ac.createGain(); o.frequency.value = k === 'waves' ? .09 : 5.300; a.gain.value = k === 'waves' ? .6 : .45; wob.gain.value = .65; o.connect(a).connect(wob.gain); o.start(); }
      src.start(); beds[k] = g;
    }
  }
  function tone(at, note, len, vol, type = 'triangle', cut = 1800, wet = 0) {
    const o = ac.createOscillator(), f = ac.createBiquadFilter(), g = ac.createGain(); o.type = type; o.frequency.value = hz(note); f.type = 'lowpass'; f.frequency.value = cut;
    const soft = Math.min(len * .35, type === 'sine' && len > 2 ? 1.400 : .012); g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime(vol, at + soft); g.gain.exponentialRampToValueAtTime(.0008, at + len);
    o.connect(f).connect(g).connect(out); if (wet) { const w = ac.createGain(); w.gain.value = wet; g.connect(w).connect(setup.echo); } o.start(at); o.stop(at + len + .05);
  }
  function hit(at, kind, vol) {
    if (kind === 'kick') { const o = ac.createOscillator(), g = ac.createGain(); o.frequency.setValueAtTime(120, at); o.frequency.exponentialRampToValueAtTime(42, at + .13); g.gain.setValueAtTime(vol, at); g.gain.exponentialRampToValueAtTime(.001, at + .24); o.connect(g).connect(out); o.start(at); o.stop(at + .26); return; }
    const s = ac.createBufferSource(), f = ac.createBiquadFilter(), g = ac.createGain(), len = kind === 'snare' ? .16 : .045; s.buffer = noiseBuf; f.type = kind === 'snare' ? 'bandpass' : 'highpass'; f.frequency.value = kind === 'snare' ? 1700 : 7500; g.gain.setValueAtTime(vol, at); g.gain.exponentialRampToValueAtTime(.001, at + len); s.connect(f).connect(g).connect(out); s.start(at, hash(Math.floor(at * 10)) * 4, len + .02);
  }
  const CH = [[53, 57, 60, 64], [52, 55, 59, 62], [50, 53, 57, 60], [48, 52, 55, 59]], PENTA = [72, 74, 76, 79, 81, 84];
  const STATION = {
    lofi: { step: 60 / 74 / 4, play(n, at) { const s = n % 16, c = CH[Math.floor(n / 16) % 4], swing = s % 2 ? .035 : 0; at += swing; if (s === 0 || s === 10) c.forEach((k, i) => tone(at + i * .012, k, s ? 1 : 2.200, .055, 'triangle', 1100)); if (s === 0) tone(at, c[0] - 12, 1.200, .16, 'sine', 400); if (s === 0 || s === 7 || s === 10) hit(at, 'kick', s ? .28 : .42); if (s === 4 || s === 12) hit(at, 'snare', .13); if (s % 2 === 0) hit(at, 'hat', .025 + hash(n) * .02); if (hash(n * 7) < .13) tone(at, PENTA[Math.floor(hash(n * 13) * 5)], .9, .05, 'sine', 2600, .5); } },
    space: { step: 1, play(n, at) { const c = CH[Math.floor(n / 8) % 4]; if (n % 8 === 0) [...c, c[0] - 12, c[2] + 12].forEach((k, i) => tone(at + i * .25, k, 9, .05, 'sine', 900, .3)); if (hash(n * 5) < .32) tone(at + hash(n) * .4, PENTA[Math.floor(hash(n * 3) * 6)] + 12, 3, .022, 'sine', 5000, .8); } },
    piano: { step: .5, play(n, at) { const s = n % 16, c = CH[Math.floor(n / 16) % 4]; if (s === 0) { tone(at, c[0] - 12, 5, .12, 'triangle', 700, .2); tone(at + .02, c[2], 4, .05, 'triangle', 1200, .2); } if (s === 6) tone(at, c[3], 3.500, .05, 'triangle', 1300, .3); if (hash(n * 11) < .27) tone(at + hash(n * 2) * .06, PENTA[Math.floor(hash(n * 17) * 6)], 2.800, .05 + hash(n) * .04, 'triangle', 2400, .5); } },
    arcade: { step: 60 / 112 / 4, play(n, at) { const s = n % 16, c = CH[Math.floor(n / 16) % 4], up = [0, 1, 2, 3, 2, 1][n % 6]; tone(at, c[up] + 12 + (s > 11 ? 12 : 0), .16, .03, 'square', 2200, .25); if (s % 4 === 0) hit(at, 'kick', .3); if (s % 8 === 4) hit(at, 'snare', .1); if (s % 4 === 2) hit(at, 'hat', .04); if (s % 4 === 0) tone(at, c[0] - 12, .22, .12, 'triangle', 600); } },
  };
  function schedule() {
    if (!tuned || !show || ac.state !== 'running') return; const st = STATION[show.station], wall = (Date.now() + skew) / 1000, to = wall + 1.300; let n = Math.max(last + 1, Math.ceil(wall / st.step));
    for (; n * st.step < to; n++) { st.play(n, ac.currentTime + Math.max(0, n * st.step - wall)); last = n; }
  }
  function level() { if (!ac) return; for (const k in beds) beds[k].gain.setTargetAtTime(tuned && show ? (show.mix[k] / 100) ** 2 * { rain: .5, waves: .9, fire: .7, brown: 2 }[k] : 0, ac.currentTime, .3); }
  async function tune(on) { if (on && !ac) setup(); if (on) await ac.resume(); tuned = on; last = 0; clearInterval(loop); if (on) loop = setInterval(schedule, 250); schedule(); level(); if (!on && ac) setTimeout(() => !tuned && ac.suspend(), 900); draw(true); }
  const away = () => show && online && !online.includes(show.dj_id), dj = () => show?.dj_id === me, quiet = () => focus && new Date(focus.ends) > new Date();
  async function set(data) { try { const r = await post(`/room/${room}/radio/`, data); apply(r.show); } catch (e) { showToast(e.why || 'The station did not change. Try again.', 'warning'); } }
  function apply(s) { const same = s && show && s.station === show.station; show = s; if (s) skew = s.now - Date.now(); if (!same) last = 0; if (!s && tuned) tune(false); level(); draw(); }
  function draw(force) {
    const key = JSON.stringify([show?.station, show?.dj_id, tuned, away(), quiet(), !!rec]); if (!force && key === shownKey) return; shownKey = key;
    const pick = `<div class="stations">${Object.entries(NAMES).map(([k, [n, t]]) => `<button type="button" data-station="${k}" aria-pressed="${show?.station === k}"><b>${n}</b><small>${t}</small></button>`).join('')}</div>`;
    const shout = `<button type="button" class="btn btn--small btn--quiet" id="shout" ${quiet() ? 'disabled' : ''}>${icon('mic')}${rec ? 'Send it' : quiet() ? 'Shout-outs open at the break' : 'Shout-out'}</button>`;
    box.innerHTML = `<h2>Radio</h2>${!show ? `<p class="muted small">Pick a station and you’re the DJ. Everyone here hears it together.</p>${pick}` : `<div class="on-air ${tuned ? 'live' : ''}"><span id="djFace"></span><span><b>${NAMES[show.station][0]}</b><small>${dj() ? 'You’re the DJ' : `${esc(show.dj)} is the DJ`}</small></span><i class="beat" aria-hidden="true"><i></i><i></i><i></i><i></i></i></div>
      <button type="button" class="btn ${tuned ? '' : 'btn--main'} btn--small" id="tune">${icon(tuned ? 'mute' : 'play')}${tuned ? 'Stop listening' : 'Tune in'}</button>${tuned ? `<label class="sound"><span>Volume</span><input type="range" min="0" max="100" value="${store.get('sb-radio-vol') ?? 60}" id="vol"></label>` : ''}
      ${dj() ? `${pick}${Object.entries(MIX).map(([k, n]) => `<label class="sound"><span>${n}</span><input type="range" min="0" max="100" value="${show.mix[k] || 0}" data-mix="${k}"></label>`).join('')}<button type="button" class="btn btn--small btn--quiet" id="offAir">Go off air</button>` : away() ? `<p class="muted small">${esc(show.dj)} stepped out. Pick a station to take over.</p>${pick}` : ''}`}${shout}`;
    if (show) Buddy.looks([show.dj_id]).then(l => { const f = $('#djFace'); if (f && show && l[show.dj_id]) Buddy.draw(f, { ...l[show.dj_id], h: 'headphones' }); });
    const mix = () => Object.fromEntries(Object.keys(MIX).map(k => [k, $(`[data-mix="${k}"]`, box)?.value ?? show?.mix[k] ?? (k === 'rain' ? 25 : 0)]));
    $$('[data-station]', box).forEach(b => { b.onclick = async () => { const first = !show; await set({ station: b.dataset.station, ...mix() }); if (first && show) tune(true); }; });
    $$('[data-mix]', box).forEach(i => { i.onchange = () => set({ station: show.station, ...mix() }); }); $('#offAir')?.addEventListener('click', () => set({ off: 1 }));
    $('#tune')?.addEventListener('click', () => tune(!tuned)); $('#vol')?.addEventListener('input', e => { store.set('sb-radio-vol', +e.target.value); out.gain.setTargetAtTime((e.target.value / 100) ** 2, ac.currentTime, .05); }); $('#shout').onclick = speak;
  }
  async function speak() {
    if (rec) return rec.stop();
    try { rec = await Play.record({ limit: 7.500, onLevel: (_, s) => { const b = $('#shout'); if (b) b.lastChild.textContent = `Send it, ${Math.max(0, Math.ceil(7.500 - s))}`; } }); } catch (e) { return showToast(e.why || 'Recording did not start.', 'warning'); }
    draw(); const take = await rec.done; rec = null; draw();
    try { await Play.upload(`/room/${room}/shout/`, take.blob, {}); showToast('Shouted!', 'success'); } catch (e) { showToast(e.why || 'That did not go out. Try again.', 'warning'); }
  }
  function heard(d) {
    if (d.uid === me) return; const el = document.createElement('div'); el.className = 'wave-in shout-in'; el.setAttribute('role', 'status');
    el.innerHTML = `${Buddy.html(d.buddy)}<p><b>${esc(d.who)}</b> gave a shout-out</p><button class="btn btn--small" type="button">${icon('play')}Play</button>`; document.body.append(el);
    const a = new Audio(d.audio), play = () => { if (ac && tuned) out.gain.setTargetAtTime(.04, ac.currentTime, .1); a.play().catch(() => {}); Buddy.act($('.buddy', el), 'hop'); }; a.onended = () => { if (ac && tuned) out.gain.setTargetAtTime((+(store.get('sb-radio-vol') ?? 60) / 100) ** 2, ac.currentTime, .4); setTimeout(() => el.remove(), 900); };
    $('button', el).onclick = play; if (tuned) play(); setTimeout(() => { if (a.paused) el.remove(); }, 16000);
  }
  document.addEventListener('room-message', e => { const d = e.detail; if (d.type === 'radio') apply(d.show); if (d.type === 'shout') heard(d); if (d.type === 'presence') { online = d.online; draw(); } if (d.type === 'focus') { focus = d.focus; draw(); } });
  setInterval(() => { draw(); if (tuned) dispatchEvent(new Event('stay-live')); }, 4000); draw(); if (location.hash === '#radio') { $('#roomSide').classList.add('open'); box.scrollIntoView(); }
})();
