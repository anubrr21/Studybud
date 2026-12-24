(() => {
  const d = JSON.parse($('#echoData').textContent), box = $('#nightSteps'); if (!d.id) return;
  const url = a => `/echo/${d.id}/${a}/`, mark = `sb-echo-${d.id}`; let ac, out, ready = store.get(mark) === 'round';
  const vol = () => (+(store.get('sb-echo-vol') ?? 25) / 100) ** 2;
  async function sound() { if (!ac) { ac = new AudioContext(); out = ac.createGain(); out.gain.value = vol(); out.connect(ac.destination); } await ac.resume(); }
  const quit = '<button class="btn btn--quiet btn--small" id="quit">Cancel this night</button>';
  function step() {
    if (d.state === 'slept') { box.innerHTML = `<h2>Good morning</h2><p>${d.plays ? `Your cards echoed ${d.plays} times. ` : 'No echoes played last night, so this one won’t count in your results. '}See what stayed.</p><button class="btn btn--main" id="test">Start the morning test</button>${quit}`; $('#test').onclick = test; }
    else if (!ready) { box.innerHTML = `<h2>In bed: ${d.cards.length} cards</h2><p>Turn your sound on. Listen to each card’s sound as you answer it.</p><button class="btn btn--main" id="round">Start the bedtime round</button>${quit}`; $('#round').onclick = round; }
    else { box.innerHTML = `<h2>Lights out</h2><ol class="night-list"><li>Plug your phone in and leave this page open.</li><li>Turn on Do Not Disturb.</li><li>Put it by your pillow, face up, not under it.</li></ol><div class="field"><label for="after">Let me fall asleep first</label><select id="after"><option value="30">30 minutes</option><option value="45" selected>45 minutes</option><option value="75">75 minutes</option></select></div><label class="sound"><span>Loudness</span><input type="range" id="loud" min="5" max="70" value="${store.get('sb-echo-vol') ?? 25}"></label><p class="muted small">You should only just hear it.</p><div class="row wrap"><button class="btn btn--main" id="sleep">Good night</button><button class="btn" id="hear">Hear one</button></div>${quit}`;
      $('#loud').oninput = e => { store.set('sb-echo-vol', +e.target.value); if (out) out.gain.value = vol(); }; $('#hear').onclick = async () => { await sound(); Lab.cue(ac, out, d.cards[Math.floor(Math.random() * d.cards.length)].id); }; $('#sleep').onclick = night; }
    $('#quit').onclick = async () => { if (!confirm('Cancel this night? Your card reviews are kept.')) return; try { await post(url('stop')); store.set(mark, null); location.reload(); } catch { showToast('That did not work. Try again.', 'error'); } };
  }
  async function round() {
    await sound(); const level = out.gain.value; out.gain.value = Math.max(level, .35);
    Lab.run(d.cards, { title: 'Bedtime round', onShow: c => Lab.cue(ac, out, c.id, ac.currentTime + .25), async onGrade(c, g) { await Lab.grade(c, g); Lab.cue(ac, out, c.id); }, onEnd({ stopped }) { out.gain.value = level; if (!stopped) { ready = true; store.set(mark, 'round'); step(); } } });
  }
  async function night() {
    await sound(); Lab.awake(true); const wait = +$('#after').value * 60000, began = Date.now(), face = $('#nightfall'); let plays = 0, quiet = 0, next = 0, sent = began, bag = [];
    if (typeof DeviceMotionEvent !== 'undefined' && DeviceMotionEvent.requestPermission) await DeviceMotionEvent.requestPermission().catch(() => {});
    const stir = () => { if (Date.now() - began > 20000) quiet = Date.now() + 240000; }, move = e => { const a = e.acceleration; if (a && Math.hypot(a.x || 0, a.y || 0, a.z || 0) > 1.6) stir(); };
    face.hidden = false; document.documentElement.requestFullscreen?.().catch(() => {}); addEventListener('devicemotion', move); face.onpointerdown = e => { if (!e.target.closest('button')) stir(); };
    const save = () => post(url('slept'), { plays, minutes: Math.round((Date.now() - began) / 60000) });
    const tick = setInterval(() => {
      const now = Date.now(), gone = now - began, on = d.cards.filter(c => c.on), part = (gone - wait) % 2400000 < 1200000;
      $('#nightClock').textContent = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }); $('#nightIn').style.translate = `${Math.sin(now / 9e5) * 12}vw ${Math.cos(now / 7e5) * 14}vh`;
      const state = gone < wait ? 'Sleep well. The echoes wait until you’re asleep.' : now < quiet ? 'Shh. Waiting for you to settle.' : gone > wait + 16200000 ? 'All done. Sleep on.' : part ? 'Echoing.' : 'Resting.'; if ($('#nightLine').textContent !== state) $('#nightLine').textContent = state;
      if (state === 'Echoing.' && now > next) { bag = bag.length ? bag : [...on].sort(() => Math.random() - .5); ac.resume(); Lab.cue(ac, out, bag.pop().id); plays++; next = now + 8000 + Math.random() * 4000; }
      if (plays && now - sent > 300000) { sent = now; save().catch(() => {}); }
    }, 1000);
    $('#wakeUp').onclick = async e => { e.target.disabled = true; try { await save(); clearInterval(tick); removeEventListener('devicemotion', move); Lab.awake(false); document.exitFullscreen?.().catch(() => {}); face.hidden = true; e.target.disabled = false; d.state = 'slept'; d.plays = plays; store.set(mark, null); step(); } catch { e.target.disabled = false; showToast('Could not save the night. Check your connection.', 'error'); } };
  }
  function test() {
    const got = {}; Lab.run([...d.cards].sort(() => Math.random() - .5), { title: 'Morning test', grades: [['Forgot', 0], ['Knew it', 2]], async onGrade(c, g) { await Lab.grade(c, g); got[c.id] = g ? 1 : 0; }, async onEnd({ stopped }) {
      if (stopped) return showToast('Finish every card so the test is fair.', 'warning');
      try { const r = await post(url('morning'), { results: Object.entries(got).map(p => p.join(':')).join() }); box.innerHTML = `<h2>What stayed overnight</h2><div class="versus"><div><b class="num">${r.on[0]} of ${r.on[1]}</b><small>cards that echoed</small></div><div><b class="num">${r.off[0]} of ${r.off[1]}</b><small>cards that stayed silent</small></div></div><p>${r.plays ? 'One night is mostly luck. Keep going and the panel will tell you if it’s real.' : 'No echoes played, so this night isn’t counted.'}</p><a class="btn btn--main" href="/echo/">Done</a>`; }
      catch (e) { showToast(e.why || 'Your results were not saved. Try again.', 'error'); }
    } });
  }
  step();
})();
