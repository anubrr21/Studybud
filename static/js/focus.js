(() => {
  const given = document.currentScript.dataset;
  const TICKS = 90, ticks = $('#ticks'), subject = $('#subject'), plan = $('#plan');
  ticks.innerHTML = Array.from({ length: TICKS }, (_, i) => {
    const a = i / TICKS * Math.PI * 2 - Math.PI / 2, r = i % 15 ? 88 : 83;
    return `<line x1="${100 + Math.cos(a) * r}" y1="${100 + Math.sin(a) * r}" x2="${100 + Math.cos(a) * 96}" y2="${100 + Math.sin(a) * 96}"/>`;
  }).join('');
  const marks = $$('line', ticks);
  const fresh = (work, rest) => ({ phase: 'work', total: work * 60, left: work * 60, ends: null, round: 1, work, rest, subject: subject.value.trim(), plan: plan?.value || '' });
  const untouched = s => !s.ends && s.phase === 'work' && s.left === s.total;

  let s = Focus.get();
  if (!s) store.set('sb-focus', s = fresh(25, 5));
  if (given.plan && untouched(s)) {
    s = fresh(+given.work || +s.work, +given.break || s.rest); plan.value = given.plan; s.plan = given.plan; store.set('sb-focus', s);
  } else {
    if (s.subject) subject.value = s.subject;
    if (plan && [...plan.options].some(o => o.value === String(s.plan))) plan.value = s.plan;
  }

  const asked = new URLSearchParams(location.search).get('subject');
  if (asked && (untouched(s) || !s.subject)) { subject.value = asked.slice(0, 100); s = { ...s, subject: subject.value }; store.set('sb-focus', s); }

  let shape = '';
  function draw(v) {
    s = v || Focus.get(); if (!s) return;
    const left = Focus.left(s), shown = Focus.clock(left), on = Math.ceil(left / s.total * TICKS);
    if ($('#time').textContent !== shown) $('#time').textContent = shown;
    marks.forEach((m, i) => m.classList.toggle('on', i < on));
    const now = [!!s.ends, s.phase, s.round, s.left, s.work, s.rest].join();
    if (now === shape) return; shape = now;
    $('#dial').classList.toggle('running', !!s.ends);
    $('#phase').textContent = s.phase === 'work' ? 'Focus' : 'Break';
    $('#round').textContent = `Block ${(s.round - 1) % 4 + 1} of 4`;
    $('#go').innerHTML = s.ends ? icon('pause') + 'Pause' : icon('play') + (s.left < s.total ? 'Resume' : s.phase === 'work' ? 'Start' : 'Start break');
    $$('#lengths [data-work]').forEach(c => c.classList.toggle('active', +c.dataset.work === s.work && +c.dataset.rest === s.rest));
    $('#custom').classList.toggle('active', !$('#lengths [data-work].active'));
  }
  document.addEventListener('focus-tick', e => { draw(e.detail); document.title = e.detail?.ends ? `${Focus.clock(Focus.left(e.detail))} ${e.detail.phase === 'work' ? 'Focus' : 'Break'}` : 'Focus'; });
  draw();

  function toggle() {
    s = Focus.get();
    if (s.ends) Focus.set({ ...s, left: Focus.left(s), ends: null });
    else {
      Focus.set({ ...s, ends: Date.now() + s.left * 1000, subject: subject.value.trim(), plan: plan?.value || '' });
      audio?.resume(); awake();
      if ('Notification' in window && Notification.permission === 'default') Notification.requestPermission();
    }
  }
  $('#go').onclick = toggle;
  $('#reset').onclick = () => { s = Focus.get(); Focus.set({ ...s, left: s.total, ends: null }); };
  $('#skip').onclick = async () => {
    s = Focus.get(); const spent = Math.floor((s.total - Focus.left(s)) / 60), work = s.phase === 'work';
    const total = (work ? s.rest : s.work) * 60;
    Focus.set({ ...s, phase: work ? 'rest' : 'work', total, left: total, ends: null, round: work ? s.round : s.round + 1 });
    if (work && spent) await Focus.finish(s, spent); else if (work) showToast('Under a minute, so nothing was logged.');
  };
  document.addEventListener('keydown', e => { if (e.code === 'Space' && !e.target.closest('input, select, button, textarea, a, dialog')) { e.preventDefault(); toggle(); } });

  function setLength(work, rest) {
    s = Focus.get();
    if (!untouched(s) && !confirm('Start over with the new length? This block will not be logged.')) return;
    Focus.set(fresh(work, rest));
  }
  $('#lengths').onclick = e => {
    const c = e.target.closest('.chip'); if (!c) return;
    if (c.id === 'custom') { $('#customRow').hidden = !$('#customRow').hidden; return; }
    $('#customRow').hidden = true; setLength(+c.dataset.work, +c.dataset.rest);
  };
  $('#cSet').onclick = () => {
    const w = +$('#cWork').value, r = +$('#cRest').value || 5;
    if (!(w >= 1 && w <= 180 && r >= 1 && r <= 60)) return showToast('Focus can be 1 to 180 minutes, breaks 1 to 60.', 'warning');
    setLength(Math.round(w), Math.round(r));
  };
  const keep = () => { s = Focus.get(); Focus.set({ ...s, subject: subject.value.trim(), plan: plan?.value || '' }); };
  subject.onchange = keep;
  if (plan) plan.onchange = () => { const o = plan.selectedOptions[0]; if (o.dataset.subject) subject.value = o.dataset.subject; keep(); };
  document.addEventListener('focus-logged', e => {
    const d = e.detail; $('#todayTotal').textContent = d.today_minutes; $('#noLog').hidden = true;
    $('#log').insertAdjacentHTML('afterbegin', `<div class="topic-line"><span style="color:inherit">${escapeHtml(d.subject)}</span><span class="muted num">${d.minutes} min</span></div>`);
  });

  let lock; async function awake() { try { lock = await navigator.wakeLock?.request('screen'); } catch { } }
  document.addEventListener('visibilitychange', () => { if (!document.hidden && Focus.get()?.ends) awake(); });

  let rest; const wake = () => { document.body.classList.remove('zen'); clearTimeout(rest); rest = setTimeout(() => { if (Focus.get()?.ends && !document.querySelector('dialog[open]') && !document.activeElement?.closest('.focus-side')) document.body.classList.add('zen'); }, 6000); };
  ['pointermove', 'keydown', 'pointerdown', 'focusin'].forEach(t => addEventListener(t, wake, { passive: true })); wake();

  let audio; const playing = {};
  function noise(kind) {
    const len = audio.sampleRate * 6, buf = audio.createBuffer(2, len, audio.sampleRate);
    for (let ch = 0; ch < 2; ch++) {
      const d = buf.getChannelData(ch); let b = 0;
      for (let i = 0; i < len; i++) {
        const w = Math.random() * 2 - 1;
        if (kind === 'brown') { b = (b + .02 * w) / 1.02; d[i] = b * 3.2; }
        else if (kind === 'fire') { d[i] = Math.random() < .00022 ? w : (b *= .985, b); if (Math.abs(d[i]) > .3 && d[i] === w) b = w * .8; }
        else d[i] = w * .5;
      }
      const fade = 4000; for (let i = 0; i < fade; i++) { const k = i / fade; d[len - fade + i] = d[len - fade + i] * (1 - k) + d[i] * k; }
    }
    const src = audio.createBufferSource(); src.buffer = buf; src.loop = true; src.start(); return src;
  }
  const filter = (type, f, q = .7) => { const n = audio.createBiquadFilter(); n.type = type; n.frequency.value = f; n.Q.value = q; return n; };
  function lfo(param, speed, depth) { const o = audio.createOscillator(), g = audio.createGain(); o.frequency.value = speed; g.gain.value = depth; o.connect(g).connect(param); o.start(); }
  const build = {
    rain(out) { noise('white').connect(filter('highpass', 900)).connect(filter('lowpass', 7500)).connect(gain(.32)).connect(out); noise('brown').connect(gain(.35)).connect(out); },
    brown(out) { noise('brown').connect(out); },
    waves(out) { const g = gain(.5), f = filter('lowpass', 700); noise('white').connect(f).connect(g).connect(out); lfo(g.gain, .09, .38); lfo(f.frequency, .09, 380); },
    fire(out) { noise('fire').connect(filter('bandpass', 1500, .4)).connect(gain(1.6)).connect(out); noise('brown').connect(filter('lowpass', 220)).connect(gain(.7)).connect(out); },
  };
  function gain(v) { const g = audio.createGain(); g.gain.value = v; return g; }
  function volume(kind, v) {
    if (v && !audio) audio = new AudioContext();
    if (!audio) return;
    if (v && !playing[kind]) { playing[kind] = gain(0); playing[kind].connect(audio.destination); build[kind](playing[kind]); }
    playing[kind]?.gain.setTargetAtTime((v / 100) ** 2 * .8, audio.currentTime, .15);
  }
  const PLAN_SOUND = { rain: 'rain', nature: 'waves', white: 'brown' };
  if (PLAN_SOUND[given.sound]) { const i = $(`[data-sound=${PLAN_SOUND[given.sound]}]`); i.value = 45; $('#go').addEventListener('click', () => volume(i.dataset.sound, +i.value), { once: true }); }
  $$('[data-sound]').forEach(i => i.oninput = () => volume(i.dataset.sound, +i.value));
})();
