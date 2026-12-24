(() => {
  const esc = escapeHtml;
  function figure(s) {
    const n = Math.max(1, s.stars.length); let seed = s.seed * 7919 + 13; const r = () => { seed = (seed * 48271) % 2147483647; return seed / 2147483647; }; r();
    const at = Array.from({ length: n }, (_, i) => n === 1 ? [200, 120] : [44 + i * (312 / (n - 1)), 56 + r() * 128]), show = v => s.state === 'done' ? v.part >= .5 : v.down;
    return `<svg class="figure" viewBox="0 0 400 250" role="img" aria-label="${esc(s.name)}: ${s.stars.filter(show).length} of ${s.stars.length} stars lit">${Array.from({ length: 46 }, () => `<circle cx="${(r() * 400).toFixed(1)}" cy="${(r() * 250).toFixed(1)}" r="${(.4 + r()).toFixed(1)}" fill="#fff" opacity="${(.15 + r() * .4).toFixed(2)}"/>`).join('')}
      ${at.slice(1).map((p, i) => `<path class="tie ${show(s.stars[i]) && show(s.stars[i + 1]) ? 'on' : ''}" d="M${at[i]}L${p}"/>`).join('')}${n > 4 ? `<path class="tie ${show(s.stars[1]) && show(s.stars[n - 2]) ? 'on' : ''}" d="M${at[1]}L${at[n - 2]}"/>` : ''}
      ${s.stars.map((v, i) => `<g class="pt ${show(v) ? 'on' : ''}" transform="translate(${at[i]})"><circle class="halo" r="20"/><path d="M0-15l3.800 11.200L15 0 3.800 3.800 0 15-3.800 3.800-15 0-3.800-3.800z"/><text y="33">${esc(v.me ? 'You' : v.name).slice(0, 14)}</text>${s.state === 'done' ? `<text y="47" class="pc">${Math.round(v.part * 100)}%</text>` : ''}</g>`).join('')}</svg>`;
  }
  if ($('#wall')) { const all = JSON.parse($('#skiesData').textContent); if (all.length) $('#wall').innerHTML = all.map(s => `<a href="/constellation/${s.code}/">${figure(s)}<b>${esc(s.name)}</b><small>${s.minutes} minutes</small></a>`).join(''); return; }
  let s = JSON.parse($('#skyState').textContent), skew = s.now - Date.now(), watching = false, down = false, since = 0, facing = null, seen = false, drawn = '', told = false, beatAt = 0;
  const me = () => s.stars.find(v => v.me), host = s.host === +document.body.dataset.user, now = () => Date.now() + skew, base = `/constellation/${s.code}/`, page = $('#tableSky');
  const take = d => { const was = s.state; s = d; skew = d.now - Date.now(); draw(); if (was !== 'done' && s.state === 'done') { celebrate(); navigator.vibrate?.([200, 100, 200]); Focus.chime(); Lab.awake(false); watching = false; } };
  const act = async (a, tries = 3) => { try { take(await post(`${base}${a}/`)); return true; } catch { if (tries > 1) { await new Promise(r => setTimeout(r, 500 + Math.random() * 900)); return act(a, tries - 1); } showToast('No connection right now. Check your internet.', 'warning'); return false; } }, refresh = async () => { try { take(await (await fetch(`${base}state/`)).json()); } catch { } };
  function turn(e) { if (e.beta === null) return; seen = true; const flat = Math.abs(e.beta) > 150 && Math.abs(e.gamma) < 35; if (flat !== facing) { facing = flat; since = Date.now(); } }
  async function watch() {
    const D = window.DeviceOrientationEvent; if (D?.requestPermission) { try { if (await D.requestPermission() !== 'granted') throw 0; } catch { return showToast('Allow motion, so StudyBuddy can tell when your phone is face down.', 'warning'); } }
    if (!me() && !await act('join')) return; addEventListener('deviceorientation', turn); watching = true; Lab.awake(true); draw(true); setTimeout(() => { if (!seen) { watching = false; removeEventListener('deviceorientation', turn); Lab.awake(false); draw(true); showToast('This device can’t tell which way it’s facing. Open this page on your phone.', 'warning', '', 8000); } }, 2500);
  }
  function draw(force) {
    const key = JSON.stringify([s.state, s.stars, watching]); if (key === drawn && !force) return; drawn = key; page.dataset.state = s.state; $('#figure').innerHTML = figure(s);
    const m = me(), go = $('#skyGo'), lit = s.stars.filter(v => v.down).length;
    if (s.state === 'done') go.innerHTML = `<p>${s.stars.every(v => v.part > .97) ? 'Every star stayed lit.' : s.stars.map(v => `${esc(v.me ? 'You' : v.name)}: ${v.lifts ? `picked up ${v.lifts} time${v.lifts > 1 ? 's' : ''}` : 'never picked up'}`).join('. ') + '.'}</p><a class="btn btn--main" href="/constellation/">Your night sky</a>`;
    else go.innerHTML = `${s.state === 'waiting' ? `<p>Code <b class="sky-code">${s.code}</b></p>` : ''}${m && watching ? `<p><b>${m.down ? 'Your star is lit.' : 'Now put your phone face down.'}</b></p>` : `<button class="btn btn--main" id="join">${m ? 'Light my star' : 'Join with this phone'}</button>`}<div class="row wrap">${s.state === 'waiting' ? `<button class="btn" id="share">${icon('share')}Invite</button>${host ? `<button class="btn" id="start" ${m ? '' : 'disabled'}>Start ${s.minutes} minutes</button>` : ''}` : ''}</div>${s.state === 'waiting' ? `<p class="soft">${host ? 'Press start, then you have 10 seconds to put your phone down.' : 'Your friend starts it when everyone has joined.'}</p>` : ''}`;
    $('#join')?.addEventListener('click', watch); $('#start')?.addEventListener('click', async () => { if (await act('start') && !watching) watch(); });
    $('#share')?.addEventListener('click', async () => { const data = { title: s.name, text: `Put your phone down with me. Code ${s.code}`, url: location.href }; try { if (navigator.share) await navigator.share(data); else { await navigator.clipboard.writeText(location.href); showToast('Link copied', 'success'); } } catch { } });
    $('#skyLine').textContent = s.state === 'done' ? 'Finished' : s.state === 'running' ? `${lit} of ${s.stars.length} stars lit` : `${s.stars.length} at the table`;
    if (s.state === 'running' && m && !told) { told = true; const f = Focus.get(), ends = s.ends - skew, left = Math.round((ends - Date.now()) / 1000); if (left > 5 && !(f?.ends && f.phase === 'work' && Math.abs(f.ends - ends) < 4000)) Focus.set({ work: 25, rest: 5, subject: '', plan: '', round: 1, ...f, phase: 'work', total: s.minutes * 60, left, ends }); }
  }
  setInterval(() => {
    const left = s.state === 'running' ? now() < s.starts ? Math.ceil((s.starts - now()) / 1000) : Math.max(0, Math.ceil((s.ends - now()) / 1000)) : 0; $('#skyClock').textContent = s.state === 'running' ? now() < s.starts ? left : Focus.clock(left) : s.state === 'waiting' ? `${s.minutes}:00` : '';
    if (s.state === 'running' && now() > s.ends + 500 && Date.now() - beatAt > 2500) { beatAt = Date.now(); refresh(); return; }
    if (!watching || s.state === 'done' || facing === null) return; const held = Date.now() - since;
    if (facing && !down && held > 1100) { down = true; beatAt = Date.now(); navigator.vibrate?.(40); act('down').then(ok => { if (!ok) { down = false; since = Date.now() + 5000; } }); }
    else if (!facing && down && held > 500) { down = false; act('up').then(ok => { if (!ok) { down = true; since = Date.now() + 5000; } }); }
    else if (down && Date.now() - beatAt > 20000) { beatAt = Date.now(); act('beat'); }
  }, 300);
  const leave = () => { if (!down) return; down = false; const f = new FormData(); f.append('csrfmiddlewaretoken', csrf()); navigator.sendBeacon(`${base}up/`, f); }; addEventListener('pagehide', leave); document.addEventListener('visibilitychange', () => { if (document.hidden) leave(); });
  Live.on('sky', d => { if (d.code === s.code) refresh(); }); Live.on('open', d => { if (d.again) refresh(); }); setInterval(() => { if (!document.hidden && s.state !== 'done') { dispatchEvent(new Event('stay-live')); refresh(); } }, 15000); draw();
})();
