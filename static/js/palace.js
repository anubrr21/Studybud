(() => {
  const d = JSON.parse($('#palaceData').textContent), esc = escapeHtml, L = '#ffd257', N = '#1b1445';
  const THINGS = [
    `<path d="M40 92V48" stroke="#8a5a25" stroke-width="6"/><path d="M24 96h32" stroke="#8a5a25" stroke-width="8" stroke-linecap="round"/><path d="M26 14h28l12 36H14z" fill="${L}"/>`,
    '<path d="M28 20h24l-4 14q20 14 16 38-4 24-24 24T16 72q-4-24 16-38z" fill="#2f7be0"/><path d="M17 62q23 12 46 0" stroke="#fff" stroke-width="5" fill="none"/>',
    '<circle cx="40" cy="42" r="28" fill="#4a9bd6"/><path d="M22 32q12-14 22-2t16 6q-4 16-18 12T22 32zM34 58q10-4 14 6-8 8-14-6z" fill="#6fcf7f"/><path d="M40 70v16M22 94h36" stroke="#8a5a25" stroke-width="7" stroke-linecap="round"/>',
    `<path d="M10 94V44a30 30 0 0 1 60 0v50z" fill="#a3623a"/><circle cx="40" cy="46" r="20" fill="#fff"/><path d="M40 46V33M40 46l9 5" stroke="${N}" stroke-width="4" stroke-linecap="round"/>`,
    '<path d="M22 66h36l-5 30H27z" fill="#cf6a3a"/><path d="M40 66V30M40 52q-24 0-24-22 22 0 24 22zM40 44q22-2 24-26-22 2-24 26zM40 32q-12-8-4-26 12 10 4 26z" fill="#4cb870" stroke="#3a9a5a" stroke-width="2"/>',
    '<rect x="6" y="20" width="68" height="60" rx="3" fill="#d99a16"/><rect x="13" y="27" width="54" height="46" fill="#9ed8f0"/><path d="M13 73l18-26 14 16 8-8 14 18z" fill="#5fb35c"/><circle cx="54" cy="38" r="6" fill="#fff6d0"/>',
    '<path d="M18 52h42v20q0 22-21 22T18 72z" fill="#d6427a"/><path d="M60 58q16-2 14 12t-16 10M18 64Q4 62 4 46" stroke="#d6427a" stroke-width="7" fill="none" stroke-linecap="round"/><path d="M20 50q20-18 38 0z" fill="#a82d5b"/><circle cx="39" cy="38" r="5" fill="#d6427a"/>',
    `<path d="M20 16h40v22q0 22-20 22T20 38z" fill="${L}"/><path d="M20 22H8q0 20 16 22M60 22h12q0 20-16 22" stroke="${L}" stroke-width="6" fill="none"/><path d="M36 58h8v18h-8z" fill="#d99a16"/><path d="M22 76h36v20H22z" fill="#5a3b2a"/>`,
    '<rect x="8" y="78" width="62" height="17" rx="3" fill="#0e8a80"/><rect x="14" y="60" width="56" height="17" rx="3" fill="#cf4a34"/><rect x="10" y="42" width="54" height="17" rx="3" fill="#7566ee"/><path d="M18 78v17M24 60v17M20 42v17" stroke="#fff" stroke-width="3"/>',
    `<path d="M12 46l46-24 8 14-46 24z" fill="#5a4ccc"/><path d="M58 18l8-4 12 22-8 4z" fill="${L}"/><path d="M38 48L22 96M40 48v48M42 46l18 50" stroke="#8a5a25" stroke-width="5" stroke-linecap="round"/>`,
    `<path d="M20 36L58 10" stroke="#8a8aa8" stroke-width="4"/><rect x="4" y="36" width="72" height="58" rx="10" fill="#cf4a34"/><circle cx="26" cy="65" r="15" fill="#5a1a1a"/><circle cx="26" cy="65" r="6" fill="${L}"/><path d="M50 52h18M50 62h18" stroke="#fff" stroke-width="4"/><circle cx="54" cy="78" r="5" fill="#fff"/><circle cx="67" cy="78" r="5" fill="#fff"/>`,
    `<path d="M32 38h16v52H32z" fill="#fff4dc"/><path d="M40 34q-12-10 0-28 12 18 0 28z" fill="#ff9d3b"/><path d="M40 32q-5-5 0-13 5 8 0 13z" fill="${L}"/><path d="M16 90h48v6H16z" fill="#d99a16"/>`,
  ];
  const DUST = '<g class="dust" fill="#b9b3c9"><ellipse cx="18" cy="92" rx="17" ry="8"/><ellipse cx="44" cy="95" rx="20" ry="7"/><ellipse cx="66" cy="92" rx="13" ry="7"/><circle cx="26" cy="38" r="7" opacity=".8"/><circle cx="52" cy="28" r="9" opacity=".8"/><circle cx="40" cy="60" r="10" opacity=".65"/></g>';
  const WEB = '<g class="web" fill="none" stroke="#f1eefc" stroke-width="1.600"><path d="M2 4l74 70M2 4l40 84M2 4l78 34M2 4v78M2 4h76"/><path d="M2 26q14-2 22-22M2 48q30-6 44-44M2 70q46-10 66-66"/></g>';
  const thing = (look, state) => `<svg viewBox="0 0 80 100" preserveAspectRatio="xMidYMax meet" aria-hidden="true"><g class="thing">${state === 'new' ? `<path d="M6 44h68v52H6z" fill="#c08a4f"/><path d="M6 44h68v13H6z" fill="#a8743c"/><path d="M33 44h14v52H33z" fill="#e6c48f"/><path d="M40 78v-3q9-4 9-11 0-7-9-7-8 0-9 7" stroke="${N}" stroke-width="4" fill="none" transform="translate(0 -1) scale(1)"/><circle cx="40" cy="86" r="2.600" fill="${N}"/>` : THINGS[look]}</g>${state === 'dusty' || state === 'cobweb' ? DUST : ''}${state === 'cobweb' ? WEB : ''}</svg>`;

  if ($('#rooms')) {
    $('#rooms').innerHTML = d.rooms.map((r, i) => {
      const old = r.cobweb + r.dusty, lit = (r.glow + r.clean) / r.count, items = [...Array(Math.min(2, r.cobweb)).fill('cobweb'), ...Array(Math.min(2, r.dusty)).fill('dusty'), ...Array(Math.min(3, r.glow)).fill('glow'), ...Array(Math.min(2, r.clean)).fill('clean'), ...Array(Math.min(2, r.new)).fill('new')].slice(0, 4);
      return `<a class="chamber" href="/palace/${r.id}/" style="--lit:${lit}"><span class="chamber-things">${items.map((s, n) => `<span class="${s}">${thing((r.id * 5 + n * 3 + i) % 12, s)}</span>`).join('')}</span><b>${esc(r.title)}</b><small>${old ? `${old} gathering dust` : r.new === r.count ? `${r.new} still in boxes` : 'Spotless'}</small></a>`;
    }).join('');
    return;
  }
  if (!d.cards) return;
  const wall = $('#wall'), sheet = $('#cardSheet'), box = $('#relic'), scroll = $('#hallScroll');
  const cols = Math.ceil(d.cards.length / 2);
  wall.style.setProperty('--cols', cols);
  wall.innerHTML = `${d.cards.map((c, i) => `<button type="button" class="relic-btn ${c.state}" data-i="${i}" aria-label="${esc(c.q.slice(0, 90))}">${thing(c.look, c.state)}</button>`).join('')}<span class="hall-buddy" id="guide">${Buddy.html(d.buddy)}</span>`;
  const guide = $('#guide');
  const line = () => { const n = s => d.cards.filter(c => c.state === s).length, old = n('dusty') + n('cobweb'), box_ = n('new'); $('#hallLine').textContent = old ? `${old} thing${old > 1 ? 's are' : ' is'} gathering dust. Tap one to remember it.` : box_ ? `${box_} thing${box_ > 1 ? 's' : ''} still in boxes. Unpack one.` : 'Spotless. Everything here is fresh in your mind.'; };
  const place = (el, st) => { el.className = `relic-btn ${st}`; };
  wall.onclick = e => {
    const b = e.target.closest('[data-i]'); if (!b) return; const i = +b.dataset.i, c = d.cards[i];
    guide.style.left = `${b.offsetLeft + b.offsetWidth / 2 - 34}px`; guide.classList.add('walking'); setTimeout(() => guide.classList.remove('walking'), 700);
    setTimeout(() => {
      box.innerHTML = `<span class="relic-big ${c.state}">${thing(c.look, c.state)}</span><h2 id="askText">${esc(c.q)}</h2><div id="answer" hidden><p class="relic-a">${esc(c.a)}</p><div class="row wrap" style="justify-content:center">${['Forgot', 'Hard', 'Good', 'Easy'].map((t, g) => `<button class="btn ${g === 2 ? 'btn--main' : ''}" data-grade="${g}">${t}</button>`).join('')}</div></div><button class="btn btn--main" id="show">Show the answer</button>`;
      sheet.showModal(); $('#show').onclick = () => { $('#answer').hidden = false; $('#show').hidden = true; $('[data-grade="2"]', box).focus(); };
      $$('[data-grade]', box).forEach(g => { g.onclick = async () => {
        const v = +g.dataset.grade; $$('[data-grade]', box).forEach(x => { x.disabled = true; });
        try {
          const r = await post(`/flashcard/${c.id}/grade/`, { grade: v }); document.dispatchEvent(new CustomEvent('card-hit', { detail: r.hits || [] }));
          const was = c.state; c.state = v === 0 ? 'dusty' : r.interval >= 7 ? 'glow' : 'clean'; const big = $('.relic-big', box);
          if (v) { big.innerHTML = thing(c.look, was === 'new' ? c.state : was); big.classList.add('sweep'); }
          setTimeout(() => { sheet.close(); b.innerHTML = thing(c.look, c.state); place(b, c.state); if (v) { b.classList.add('fresh'); Buddy.act(guide, 'hop'); } line(); if (d.cards.every(x => x.state === 'clean' || x.state === 'glow')) celebrate(); }, isStill() ? 0 : v ? 800 : 200);
        } catch { $$('[data-grade]', box).forEach(x => { x.disabled = false; }); showToast('That answer was not saved. Try again.', 'error'); }
      }; });
    }, isStill() ? 0 : 420);
  };
  sheet.onclick = e => { if (e.target === sheet) sheet.close(); };
  let from = null; scroll.onpointerdown = e => { if (e.pointerType === 'mouse' && !e.target.closest('button')) from = [e.clientX, scroll.scrollLeft]; }; addEventListener('pointermove', e => { if (from) scroll.scrollLeft = from[1] - e.clientX + from[0]; }); addEventListener('pointerup', () => { from = null; });
  line();
})();
