(() => {
  const day = $('#startDate'), from = $('#startTime'), to = $('#endTime'), asked = new URLSearchParams(location.search);
  const two = n => String(n).padStart(2, '0');
  const iso = d => `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`;
  const mins = t => +t.slice(0, 2) * 60 + +t.slice(3), time = m => `${two(Math.floor(m / 60) % 24)}:${two(m % 60)}`;
  const later = n => { const d = new Date(); d.setDate(d.getDate() + n); return d; };
  const HINTS = {
    '': '', pomodoro: '25 minutes on, 5 off. Good when starting is the hard part.',
    active_recall: 'Close the book and test yourself. The flashcards page is made for this.',
    spaced_repetition: 'Short reviews over several days. Set this plan to repeat.',
    feynman: 'Explain it in plain words. A study room is a good audience.',
  };
  if (!day.value) {
    const next = new Date(Date.now() + 3600e3); next.setMinutes(0);
    day.value = asked.get('date') || iso(next);
    from.value = asked.get('hour') ? time(asked.get('hour') * 60) : time(next.getHours() * 60);
    to.value = time(mins(from.value) + 50);
  }
  let length = 50;
  function show() {
    if (!from.value || !to.value || !day.value) return;
    length = (mins(to.value) - mins(from.value) + 1440) % 1440;
    const end = new Date(day.value + 'T00:00'); if (mins(to.value) <= mins(from.value)) end.setDate(end.getDate() + 1);
    $('#endDate').value = iso(end);
    $('#spanSays').textContent = length ? hm(length) + (iso(end) !== day.value ? ', ends the next day' : '') : 'The end must be after the start.';
    $$('#spans .chip').forEach(c => c.classList.toggle('active', +c.dataset.m === length));
  }
  const tech = () => { $('#techSays').textContent = HINTS[$('#technique').value] || ''; };
  from.oninput = () => { if (from.value) to.value = time(mins(from.value) + (length || 50)); show(); };
  to.oninput = day.oninput = show; $('#technique').onchange = tech; show(); tech();
  $('#spans').onclick = e => { const c = e.target.closest('.chip'); if (c && from.value) { to.value = time(mins(from.value) + +c.dataset.m); show(); } };
  $('#planForm').onsubmit = e => { show(); if (!length) { e.preventDefault(); to.focus(); } };

  const DAYS = ['sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday'];
  function read(text) {
    const out = {}; let s = ` ${text} `;
    const take = (re, fn) => { const m = s.match(re); if (m && fn(m) !== false) s = s.replace(m[0], ' '); };
    take(/\s(?:for\s+)?(\d+(?:\.\d+)?)\s*(hours?|hrs?|h|minutes?|mins?|m)(?:\s*(\d{1,2})\s*(?:minutes?|mins?|m))?(?=\s)/i, m => { out.length = Math.round(m[1] * (/^h/i.test(m[2]) ? 60 : 1)) + +(m[3] || 0); if (out.length < 5 || out.length > 720) { delete out.length; return false; } });
    take(/\s(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)(?=\s)/i, m => { if (m[1] < 1 || m[1] > 12 || m[2] > 59) return false; out.from = (m[1] % 12 + (/pm/i.test(m[3]) ? 12 : 0)) * 60 + +(m[2] || 0); });
    if (out.from === undefined) take(/\s(?:at\s+)?([01]?\d|2[0-3]):([0-5]\d)(?=\s)/, m => { out.from = m[1] * 60 + +m[2]; });
    if (out.from === undefined) take(/\sat\s+(\d{1,2})(?=\s)/i, m => { if (m[1] > 23 || !+m[1]) return false; out.from = (m[1] < 8 ? +m[1] + 12 : +m[1]) * 60; });
    take(/\s(?:on\s+)?(today|tonight|tomorrow|tmrw)(?=\s)/i, m => { const w = m[1].toLowerCase(); out.day = iso(later(w[2] === 'm' || w === 'tmrw' ? 1 : 0)); if (w === 'tonight' && out.from === undefined) out.from = 1200; });
    if (!out.day) take(/\s(?:on\s+|next\s+)?(sunday|monday|tuesday|wednesday|thursday|friday|saturday|sun|mon|tue|wed|thu|fri|sat)(?=\s)/i, m => { const n = DAYS.findIndex(d => d.startsWith(m[1].toLowerCase())); out.day = iso(later((n - new Date().getDay() + 7) % 7 || 7)); });
    out.title = s.replace(/\s+/g, ' ').trim();
    return out;
  }
  const quick = $('#quick');
  if (quick) {
    quick.oninput = () => {
      const p = read(quick.value); if (!quick.value.trim()) { $('#quickSays').textContent = 'The form below fills in as you type.'; return; }
      if (p.title) { $('#title').value = p.title[0].toUpperCase() + p.title.slice(1); const known = $$('#subjectList option').map(o => o.value).find(v => p.title.toLowerCase().includes(v.toLowerCase())); $('#subject').value = known || $('#title').value.split(' ')[0]; }
      if (p.day) day.value = p.day;
      if (p.from !== undefined) from.value = time(p.from);
      to.value = time(mins(from.value) + (p.length || length || 50)); show();
      $('#quickSays').textContent = `${new Date(day.value + 'T00:00').toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' })}, ${from.value} to ${to.value}`;
    };
    quick.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); $('#planForm').requestSubmit(); } };
    quick.focus();
  }
})();
