(() => {
  const g = JSON.parse($('#ghostData').textContent), WEEK = 10080, page = $('#race'), strip = $('#ghostStrip'), DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  let who = 'last';
  const minute = () => (Date.now() - g.start) / 60000, upto = (list, at) => list.reduce((n, s) => n + Math.max(0, Math.min(s.min, at - s.at)), 0);
  const running = () => { const f = Focus.get(); return f?.ends && f.phase === 'work' && f.ends > Date.now() ? (f.total - Focus.left(f)) / 60 : 0; };
  const spell = m => m >= 60 ? hm(m) : `${Math.round(m)} min`;
  const clock = at => `${DAYS[Math.min(6, Math.floor(at / 1440))]} ${new Date(g.start + at * 60000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}`;
  document.addEventListener('focus-logged', e => { const m = e.detail.minutes; g.me.push({ at: minute() - m, min: m, subject: e.detail.subject }); });

  function numbers() { const at = minute(), list = g[who], me = upto(g.me, WEEK) + running(), it = upto(list, at); return { at, me, it, gap: me - it, list, now: list.find(s => s.at <= at && at < s.at + s.min), next: list.find(s => s.at > at) }; }
  const verdict = n => !n.list.length ? 'No ghost yet. This week is the one you’ll race next Monday.' : Math.abs(n.gap) < 1 ? 'Neck and neck' : n.gap > 0 ? `${spell(n.gap)} ahead of your ghost` : `${spell(-n.gap)} behind your ghost`;

  if (strip) {
    strip.innerHTML = '<div class="strip-track"><span class="r-ghost"></span><span class="r-me"></span></div><p><b></b><small></small></p>';
    Buddy.draw($('.r-ghost', strip), { ...g.buddy, m: 'calm' }); Buddy.draw($('.r-me', strip), { ...g.buddy, m: 'happy' });
  }
  if (page) { Buddy.draw($('#ghostRunner'), { ...g.buddy, m: 'calm' }); Buddy.draw($('#meRunner'), { ...g.buddy, m: 'happy' }); if (g.best.length) $('[data-race=best]').hidden = false; }

  function chart() {
    const at = minute(), all = Math.max(60, upto(g[who], WEEK), upto(g.me, WEEK) + running()) * 1.08, X = m => 34 + m / WEEK * 656, Y = v => 226 - v / all * 204;
    const line = (list, end, extra = 0) => { const pts = [[0, 0]]; let sum = 0; for (const s of list) { if (s.at > end) break; pts.push([s.at, sum]); const part = Math.min(s.min, end - s.at); sum += part; pts.push([s.at + part, sum]); } pts.push([end, sum + extra]); return pts.map(([m, v], i) => `${i ? 'L' : 'M'}${X(m).toFixed(1)} ${Y(v).toFixed(1)}`).join(''); };
    $('#chart').setAttribute('aria-label', `You have ${spell(upto(g.me, WEEK) + running())} this week. Your ghost had ${spell(upto(g[who], at))} by now.`);
    $('#chart').innerHTML = `${DAYS.map((d, i) => `<path class="grid" d="M${X(i * 1440)} 18V226"/><text x="${X(i * 1440 + 720)}" y="248">${d}</text>`).join('')}<path class="ghost-all" d="${line(g[who], WEEK)}"/><path class="ghost-line" d="${line(g[who], at)}"/><path class="me-line" d="${line(g.me, at, running())}"/><path class="now-line" d="M${X(at)} 14V226"/>`;
  }
  function draw() {
    const n = numbers(), line = verdict(n), goal = Math.max(60, upto(n.list, WEEK), n.me);
    if (strip) {
      $('b', strip).textContent = line; $('small', strip).textContent = n.now ? `It was studying ${n.now.subject} at this moment.` : n.next ? `It sits down again ${clock(n.next.at)}.` : '';
      strip.style.setProperty('--me', n.me / goal); strip.style.setProperty('--it', n.it / goal); strip.classList.toggle('no-ghost', !n.list.length);
    }
    if (!page) return;
    page.style.setProperty('--me', n.me / goal); page.style.setProperty('--it', n.it / goal); page.classList.toggle('no-ghost', !n.list.length); page.classList.toggle('ghost-on', !!n.now); page.classList.toggle('me-on', running() > 0);
    $('#ghostHead').textContent = n.list.length ? line : 'Race your ghost';
    $('#ghostSub').textContent = !n.list.length ? line : who === 'best' ? `Racing your best week, from ${g.best_on}.` : 'Racing last week’s you, replayed minute by minute.';
    $('#ghostMin').textContent = spell(n.it); $('#meMin').textContent = spell(n.me);
    $('#ghostNext').textContent = n.now ? `Right now your ghost is studying ${n.now.subject}. It stops ${clock(n.now.at + n.now.min)}.` : n.next ? `Your ghost is resting. It starts ${n.next.subject} ${clock(n.next.at)}.` : n.list.length ? 'Your ghost is done for the week. Every minute now is clear gain.' : '';
    chart();
  }
  $$('[data-race]').forEach(b => { b.onclick = () => { who = b.dataset.race; $$('[data-race]').forEach(x => x.classList.toggle('active', x === b)); draw(); }; });
  draw(); setInterval(draw, 5000);
})();
