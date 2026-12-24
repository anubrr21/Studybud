(() => {
  const NIGHT = '#1b1445', LAMP = '#ffd257', SIZES = [[62, 56], [70, 68], [74, 80], [78, 92], [82, 102]];
  const shade = (hex, k) => '#' + [1, 3, 5].map(i => Math.max(0, Math.min(255, Math.round(parseInt(hex.slice(i, i + 2), 16) * k))).toString(16).padStart(2, '0')).join('');
  const arch = (x, y, w, h) => `M${x} ${y + h}V${y + w / 2}a${w / 2} ${w / 2} 0 0 1 ${w} 0V${y + h}z`;

  const HATS = {
    cap: (x, y, w) => `<path d="M${x - w * .4} ${y + 11}a${w * .4} ${w * .34} 0 0 1 ${w * .8} 0z" fill="#d6427a"/><path d="M${x + w * .34} ${y + 7}q18 0 20 6q-12 1-24-2z" fill="#a82d5b"/><circle cx="${x}" cy="${y - w * .22}" r="3" fill="#a82d5b"/>`,
    headphones: (x, y, w) => `<path d="M${x - w * .5} ${y + w * .5}V${y + w * .4}a${w * .5} ${w * .46} 0 0 1 ${w} 0v${w * .1}" fill="none" stroke="${NIGHT}" stroke-width="5"/><rect x="${x - w * .5 - 7}" y="${y + w * .38}" width="13" height="23" rx="6" fill="#ff7d6b"/><rect x="${x + w * .5 - 6}" y="${y + w * .38}" width="13" height="23" rx="6" fill="#ff7d6b"/>`,
    beanie: (x, y, w) => `<path d="M${x - w * .42} ${y + 13}a${w * .42} ${w * .44} 0 0 1 ${w * .84} 0z" fill="#2f9e8f"/><rect x="${x - w * .46}" y="${y + 7}" width="${w * .92}" height="10" rx="5" fill="#23786d"/><circle cx="${x}" cy="${y - w * .32}" r="6.500" fill="#fff"/>`,
    wizard: (x, y, w) => `<path d="M${x - w * .34} ${y + 9}L${x + 7} ${y - 33}L${x + w * .34} ${y + 9}z" fill="#3d2f9e"/><ellipse cx="${x}" cy="${y + 10}" rx="${w * .56}" ry="6" fill="#2c2266"/><path d="M${x - 5} ${y - 6}l2 4 4 .5-3 3 1 4.500-4-2-4 2 1-4.500-3-3 4-.5z" fill="${LAMP}"/>`,
    flame: (x, y) => `<g class="bd-flame"><path d="M${x} ${y - 31}q15 14 12 26a12 12 0 0 1-24 0q0-8 6-13q1 5 4 6q-2-10 2-19z" fill="#ff7d3b"/><path d="M${x} ${y - 13}q7 7 5 12a5 5 0 0 1-10 0q0-6 5-12z" fill="${LAMP}"/></g>`,
    grad: (x, y, w) => `<path d="M${x - w * .32} ${y + 3}h${w * .64}v9q-${w * .32} 7-${w * .64} 0z" fill="#151035"/><path d="M${x} ${y - 13}L${x + w * .62} ${y + 1}L${x} ${y + 13}L${x - w * .62} ${y + 1}z" fill="${NIGHT}"/><path d="M${x} ${y}l${w * .46} 4v15" fill="none" stroke="${LAMP}" stroke-width="2.200"/><circle cx="${x + w * .46}" cy="${y + 20}" r="3.400" fill="${LAMP}"/>`,
    crown: (x, y) => `<path d="M${x - 21} ${y + 9}l-4-24 13 10 12-16 12 16 13-10-4 24z" fill="${LAMP}" stroke="#d99a16" stroke-width="1.500" stroke-linejoin="round"/><circle cx="${x}" cy="${y + 2}" r="3" fill="#d6427a"/><circle cx="${x - 12}" cy="${y + 3}" r="2.200" fill="#2f6fe0"/><circle cx="${x + 12}" cy="${y + 3}" r="2.200" fill="#2f6fe0"/>`,
    horns: (x, y, w) => `<path d="M${x - w * .38} ${y + 14}q-13-11-7-28q4 13 19 17zM${x + w * .38} ${y + 14}q13-11 7-28q-4 13-19 17z" fill="#fff4dc" stroke="#d9b98a" stroke-width="1.300"/>`,
    fedora: (x, y, w) => `<ellipse cx="${x}" cy="${y + 9}" rx="${w * .62}" ry="6" fill="#2b2340"/><path d="M${x - w * .34} ${y + 8}l3-20q${w * .3 - 3}-9 ${w * .68 - 6} 0l3 20z" fill="#3a3057"/><path d="M${x - w * .34 + 1} ${y + 3}h${w * .68 - 2}l1 5h-${w * .68}z" fill="#d6427a"/>`,
    diamond: (x, y) => `<path d="M${x - 17} ${y - 14}l7-9h20l7 9-17 21z" fill="#8fe6ff"/><path d="M${x - 17} ${y - 14}h34M${x - 7} ${y - 14}l7 21 7-21-7-9z" fill="none" stroke="#fff" stroke-width="1.600" stroke-linejoin="round"/>`,
    explorer: (x, y, w) => `<ellipse cx="${x}" cy="${y + 10}" rx="${w * .6}" ry="6" fill="#b98a4a"/><path d="M${x - w * .36} ${y + 9}a${w * .36} ${w * .36} 0 0 1 ${w * .72} 0z" fill="#d8ab68"/><path d="M${x - w * .36} ${y + 5}h${w * .72}v4h-${w * .72}z" fill="#8a5a25"/>`,
    halo: (x, y) => `<ellipse class="bd-halo" cx="${x}" cy="${y - 13}" rx="22" ry="6.500" fill="none" stroke="${LAMP}" stroke-width="4.500"/>`,
  };
  const FACES = {
    bandit: (l, r, y, e) => `<path d="M${l - e * 1.7} ${y + e * .1}Q${(l + r) / 2} ${y - e * .5} ${r + e * 1.7} ${y + e * .1}l-2 ${e * 1.6}Q${r} ${y + e * 2.3} ${(l + r) / 2} ${y + e * 1.5}Q${l} ${y + e * 2.3} ${l - e * 1.7 + 2} ${y + e * 1.7}z" fill="#120d2e"/>${[l, r].map(x => `<ellipse cx="${x}" cy="${y + e}" rx="${e * .72}" ry="${e * .62}" fill="${LAMP}"/><circle cx="${x}" cy="${y + e}" r="${e * .36}" fill="${NIGHT}"/>`).join('')}`,
    blush: (l, r, y, e) => `<g fill="#ff8fa8" opacity=".75"><ellipse cx="${l - e * .5}" cy="${y + e * 1.95}" rx="5.500" ry="3.200"/><ellipse cx="${r + e * .5}" cy="${y + e * 1.95}" rx="5.500" ry="3.200"/></g>`,
    glasses: (l, r, y, e) => `<g fill="rgb(255 255 255 / .16)" stroke="${NIGHT}" stroke-width="2.600"><circle cx="${l}" cy="${y + e * .85}" r="${e * .92}"/><circle cx="${r}" cy="${y + e * .85}" r="${e * .92}"/><path d="M${l + e * .92} ${y + e * .8}h${r - l - e * 1.84}"/></g>`,
    shades: (l, r, y, e) => `<path d="M${l - e} ${y + e * .15}H${r + e}l-1.500 ${e * .75}a${e * .85} ${e * .85} 0 0 1-${e * 1.7} 0l-1.500-${e * .3}h-${Math.max(1, r - l - e * 1.9)}l-1.500 ${e * .3}a${e * .85} ${e * .85} 0 0 1-${e * 1.7} 0z" fill="#120d2e"/><path d="M${l - e * .4} ${y + e * .5}l${e * .5} ${e * .55}M${r - e * .4} ${y + e * .5}l${e * .5} ${e * .55}" stroke="#fff" stroke-width="1.600" opacity=".55"/>`,
    stars: (l, r, y, e) => [l, r].map(x => `<path transform="translate(${x} ${y + e * .9}) scale(${e / 9})" d="M0-8l2.300 5 5.400.6-4 3.700 1.100 5.400L0 4l-4.800 2.700 1.100-5.400-4-3.700 5.400-.6z" fill="#ff7d3b"/>`).join(''),
    patch: (l, r, y, e) => `<path d="M${l - e * 1.5} ${y - e * .5}L${r + e * 1.5} ${y + e * .5}" stroke="#120d2e" stroke-width="2.400"/><path d="M${r - e * .85} ${y + e * .1}h${e * 1.7}v${e * .8}a${e * .85} ${e * .85} 0 0 1-${e * 1.7} 0z" fill="#120d2e"/>`,
  };

  function svg(b) {
    const s = Math.max(1, Math.min(5, b.s || 1)), [w, h] = SIZES[s - 1], c = /^#[0-9a-f]{6}$/i.test(b.c) ? b.c : '#7566ee', dark = shade(c, .72), x = 60, y = 128 - h, l = x - w * .2, r = x + w * .2, e = w * .145, ey = y + w * .26;
    const asleep = b.m === 'asleep', drowsy = b.m === 'sleepy', eye = at => asleep
      ? `<path d="M${at - e} ${ey + e}q${e} ${e} ${e * 2} 0" fill="none" stroke="${LAMP}" stroke-width="3.200" stroke-linecap="round"/>`
      : `<g class="bd-eye"><path d="${arch(at - e, ey, e * 2, e * 2.1)}" fill="${LAMP}"/><circle class="bd-pupil" cx="${at}" cy="${ey + e * 1.15}" r="${e * .52}" fill="${NIGHT}"/>${drowsy ? `<path d="${arch(at - e - .5, ey - .5, e * 2 + 1, e * 1.15)}" fill="${dark}"/>` : ''}</g>`;
    const my = ey + e * 3.1, mouth = asleep ? `<ellipse cx="${x}" cy="${my + 1}" rx="3" ry="2.400" fill="${NIGHT}"/>` : drowsy ? `<path d="M${x - 6} ${my + 1}h12" stroke="${LAMP}" stroke-width="3" stroke-linecap="round"/>`
      : b.m === 'happy' ? `<path d="M${x - 9} ${my - 2}h18a9 8.500 0 0 1-18 0z" fill="${LAMP}"/>` : `<path d="M${x - 8} ${my - 1}q8 6 16 0" fill="none" stroke="${LAMP}" stroke-width="3" stroke-linecap="round"/>`;
    const windows = s < 3 ? '' : Array.from({ length: s - 2 }, (_, row) => [-1, 0, 1].map(n => { const wy = my + 14 + row * 13; return wy + 9 < 124 ? `<path d="${arch(x + n * 16 - 4, wy, 8, 9)}" fill="${LAMP}" opacity="${(row + n + 3) % 3 ? .9 : .4}"/>` : ''; }).join('')).join('');
    return `<svg viewBox="0 -8 120 148" aria-hidden="true"><ellipse cx="60" cy="133" rx="${w * .66}" ry="5" fill="#000" opacity=".2"/><g class="bd-all">
      ${s > 4 ? `<g class="bd-stars" fill="${LAMP}">${[[8, 40], [112, 32], [14, 84], [107, 78]].map(([a, d], i) => `<path style="--i:${i}" d="M${a} ${d - 6}l1.600 4.400 4.400 1.600-4.400 1.600-1.600 4.400-1.600-4.400-4.400-1.600 4.400-1.600z"/>`).join('')}</g>` : ''}
      ${s > 3 ? `<path d="${arch(x - w * .5 - 9, 128 - h * .52, 18, h * .52)}${arch(x + w * .5 - 9, 128 - h * .52, 18, h * .52)}" fill="${dark}"/>` : ''}
      ${s > 1 ? `<path class="bd-arm l" d="M${x - w * .46} ${my + 5}q-13 3-14 15" fill="none" stroke="${dark}" stroke-width="7" stroke-linecap="round"/><path class="bd-arm r" d="M${x + w * .46} ${my + 5}q13 3 14 15" fill="none" stroke="${dark}" stroke-width="7" stroke-linecap="round"/>` : ''}
      <path d="${arch(x - w / 2, y, w, h)}" fill="${c}"/><path d="M${x - w / 2 - 6} 128h${w + 12}" stroke="${c}" stroke-width="9" stroke-linecap="round"/>
      ${s === 1 && !b.h ? `<path class="bd-leaf" d="M60 ${y + 1}q0-9 0-12q-9 0-10-8q9-1 10 6q2-9 11-8q0 9-10 10" fill="#5fc27e" stroke="#5fc27e" stroke-width="2" stroke-linejoin="round"/>` : ''}
      ${eye(l)}${eye(r)}${asleep && b.f !== 'blush' ? '' : FACES[b.f]?.(l, r, ey, e) || ''}${mouth}${windows}${HATS[b.h]?.(x, y, w) || ''}</g>
      ${asleep ? `<g class="bd-zzz" fill="currentColor" font-family="Bagel Fat One, sans-serif"><text x="88" y="38" font-size="15">z</text><text x="98" y="24" font-size="20">z</text></g>` : ''}</svg>`;
  }

  const LOOKS = [
    ['#4cbf7a', '#2f8f57', '#ecffb8'], ['#9a5be8', '#6d35b5', '#ffd6f6'], ['#d9563b', '#a23621', '#fff0cf'],
    ['#3a8fd6', '#235f98', '#d9f6ff'], ['#e0a21e', '#a87408', '#fff7dc'], ['#c8387e', '#8c1f55', '#ffe0ee'],
  ];
  const teeth = (x, y, w, n, h, up) => Array.from({ length: n }, (_, i) => { const t = w / n; return `M${x + i * t} ${y}l${t / 2} ${up ? -h : h} ${t / 2} ${up ? h : -h}z`; }).join('');
  const meye = (x, y, r, tilt = 0) => `<g class="m-eye" transform="rotate(${tilt} ${x} ${y})"><circle cx="${x}" cy="${y}" r="${r}" fill="#fffdf2"/><circle class="m-pupil" cx="${x}" cy="${y + r * .15}" r="${r * .45}" fill="#160f2e"/><circle cx="${x + r * .2}" cy="${y - r * .15}" r="${r * .13}" fill="#fff"/><path class="m-lid" d="M${x - r * 1.1} ${y - r * .3}a${r * 1.1} ${r * 1.1} 0 0 1 ${r * 2.2} 0z"/></g>`;
  const maw = (x, y, w, h, n) => `<g class="m-maw"><path d="M${x - w / 2} ${y}h${w}q-4 ${h}-${w / 2} ${h}t-${w / 2}-${h}z" fill="#2a0c22"/><path d="${teeth(x - w / 2, y, w, n, h * .42)}" fill="#fff8e6"/><path d="M${x - w * .2} ${y + h * .9}q${w * .2}-${h * .45} ${w * .4} 0z" fill="#ff6b81"/></g>`;
  function monster(look) {
    const k = look % LOOKS.length, [a, d, p] = LOOKS[k], spots = pts => `<g fill="${d}" opacity=".5">${pts.map(([x, y, r]) => `<circle cx="${x}" cy="${y}" r="${r}"/>`).join('')}</g>`;
    const body = [
      () => `<path class="m-back" d="M40 236q-8-92 28-138t82-46 82 46 28 138z" fill="${a}"/><path d="M40 232q14 28 32 6t38 8 40-6 40 6 38-8 32-6v18H40z" fill="${a}"/>${spots([[82, 190, 13], [222, 176, 16], [108, 88, 8], [204, 104, 9]])}${meye(112, 128, 27, -8)}${meye(190, 128, 27, 8)}${maw(150, 170, 104, 46, 7)}`,
      () => `<path class="m-back" d="${Array.from({ length: 32 }, (_, i) => { const t = i / 32 * Math.PI * 2, r = i % 2 ? 84 : 124; return `${i ? 'L' : 'M'}${(150 + Math.cos(t) * r).toFixed(1)} ${(142 + Math.sin(t) * r * .92).toFixed(1)}`; }).join('')}z" fill="${d}"/><circle cx="150" cy="142" r="88" fill="${a}"/>${spots([[92, 176, 9], [212, 172, 11], [150, 72, 8]])}${meye(150, 112, 34)}${meye(92, 124, 15, -14)}${meye(208, 124, 15, 14)}${maw(150, 160, 96, 44, 8)}`,
      () => `<g class="m-arm l"><path d="M52 150q-34 10-34 46" stroke="${d}" stroke-width="16" fill="none" stroke-linecap="round"/></g><g class="m-arm r"><path d="M248 150q34 10 34 46" stroke="${d}" stroke-width="16" fill="none" stroke-linecap="round"/></g><path class="m-back" d="M46 40q54-20 104 6q50-26 104-6v176q-54-18-104 8q-50-26-104-8z" fill="${d}"/><path d="M58 50q46-14 92 10q46-24 92-10v152q-46-14-92 10q-46-24-92-10z" fill="${p}"/><path d="M150 60v44" stroke="${d}" stroke-width="4"/><path d="M76 72h44M76 84h34M180 72h44M190 84h34" stroke="${d}" stroke-width="4" opacity=".35"/>${meye(106, 118, 24, -10)}${meye(194, 118, 24, 10)}${maw(150, 152, 122, 46, 9)}<path d="M100 238l10-22h18l-4 22zM176 238l-4-22h18l10 22z" fill="${d}"/>`,
      () => `<g fill="none" stroke="${d}" stroke-width="19" stroke-linecap="round">${[[78, 186, 34, 236], [112, 200, 92, 250], [188, 200, 208, 250], [222, 186, 266, 236]].map(([x, y, u, v], i) => `<path class="m-leg" style="--i:${i}" d="M${x} ${y}q${i < 2 ? -6 : 6} 44 ${u - x} ${v - y}"/>`).join('')}</g><path class="m-back" d="M64 196q-22-152 86-160q108 8 86 160q-86 34-172 0z" fill="${a}"/>${spots([[96, 82, 11], [206, 92, 13], [150, 58, 8]])}${meye(108, 126, 25, -10)}${meye(192, 126, 25, 10)}${maw(150, 164, 86, 40, 6)}`,
      () => `<path d="M88 62L60 26M212 62L240 26" stroke="${d}" stroke-width="13" stroke-linecap="round"/><circle cx="56" cy="24" r="18" fill="${d}"/><circle cx="244" cy="24" r="18" fill="${d}"/><path d="M96 220l-22 28M204 220l22 28" stroke="${d}" stroke-width="16" stroke-linecap="round"/><circle class="m-back" cx="150" cy="142" r="100" fill="${a}"/><circle cx="150" cy="142" r="82" fill="${p}"/><g stroke="${d}" stroke-width="5" stroke-linecap="round">${Array.from({ length: 12 }, (_, i) => { const t = i / 6 * Math.PI; return `<path d="M${150 + Math.cos(t) * 70} ${142 + Math.sin(t) * 70}L${150 + Math.cos(t) * 77} ${142 + Math.sin(t) * 77}"/>`; }).join('')}</g><g class="m-hand"><path d="M150 142V84" stroke="${d}" stroke-width="7" stroke-linecap="round"/></g>${meye(116, 122, 22, -12)}${meye(184, 122, 22, 12)}${maw(150, 158, 88, 38, 7)}`,
      () => `<g class="m-arm l"><path d="M78 128Q14 60 8 148q22-14 32 4q16-14 38 6z" fill="${d}"/></g><g class="m-arm r"><path d="M222 128q64-68 70 20q-22-14-32 4q-16-14-38 6z" fill="${d}"/></g><path d="M100 72Q74 44 88 10q14 34 40 42zM200 72q26-28 12-62q-14 34-40 42z" fill="${p}"/><path class="m-back" d="M66 238Q50 60 150 52q100 8 84 186z" fill="${a}"/><path d="M104 238q-6-54 46-56q52 2 46 56z" fill="${p}" opacity=".55"/>${meye(150, 116, 40)}${maw(150, 168, 108, 42, 8)}<path d="M74 238h34v12H70zM192 238h34l4 12h-38z" fill="${d}"/>`,
    ][k]();
    return `<svg viewBox="0 0 300 262" aria-hidden="true" style="--lid:${d}"><ellipse cx="150" cy="250" rx="112" ry="10" fill="#000" opacity=".28"/><g class="m-all">${body}</g></svg>`;
  }

  const acts = {
    hop: [['none', 'scale(1.1,.86)', 'translateY(-22%) scale(.94,1.08)', 'scale(1.1,.88)', 'none'], 620],
    spin: [['none', 'translateY(-16%) rotate(180deg)', 'rotate(360deg)'], 720],
    wiggle: [['none', 'rotate(-9deg)', 'rotate(9deg)', 'rotate(-6deg)', 'none'], 560],
    lunge: [['none', 'translateX(-10%) rotate(-8deg)', 'translateX(26%) rotate(12deg)', 'none'], 460],
    cheer: [['none', 'scale(1.14,.8)', 'translateY(-30%) scale(.92,1.12)', 'scale(1.12,.86)', 'translateY(-18%) rotate(8deg)', 'none'], 980],
    sad: [['none', 'scale(1.06,.9) translateY(3%)', 'scale(1.06,.9) translateY(3%)', 'none'], 1300],
  };
  const Buddy = {
    svg, monster,
    html(b, cls = '') { return `<span class="buddy ${cls} mood-${escapeHtml(b.m)}">${svg(b)}</span>`; },
    draw(el, b) { el.classList.add('buddy'); el.className = el.className.replace(/\bmood-\w+/g, '').trim() + ` mood-${b.m}`; el.innerHTML = svg(b); el.look = b; },
    act(el, name) {
      const all = el && $('.bd-all', el); if (!all || isStill()) return Promise.resolve();
      const [frames, duration] = acts[name] || acts.hop;
      return all.animate(frames.map(transform => ({ transform })), { duration, easing: 'cubic-bezier(.4,0,.2,1)' }).finished.catch(() => {});
    },
  };
  const known = {};
  Buddy.looks = async ids => {
    const need = ids.filter(id => !known[id]);
    if (need.length) try { Object.assign(known, (await (await fetch(`/api/buddies/?ids=${need.slice(0, 60).join()}`)).json()).buddies); } catch { }
    return known;
  };
  Buddy.perch = async (el, ids) => {
    ids = ids.slice(0, 3); const key = ids.join(); if (!el || el.dataset.for === key) return; el.dataset.for = key; el.innerHTML = '';
    const looks = await Buddy.looks(ids); if (el.dataset.for !== key) return;
    el.innerHTML = ids.filter(id => looks[id]).map(id => Buddy.html(looks[id]).replace('<span ', `<span data-uid="${id}" title="${escapeHtml(looks[id].n)}" `)).join('');
  };
  window.Buddy = Buddy;
  $$('[data-buddy]').forEach(el => { try { Buddy.draw(el, JSON.parse(el.dataset.buddy)); } catch { } });
  $$('[data-monster]').forEach(el => { el.innerHTML = monster(+el.dataset.monster); });
  document.addEventListener('click', e => { const b = e.target.closest('.buddy[data-play]'); if (b) Buddy.act(b, ['hop', 'spin', 'wiggle', 'cheer'][Math.floor(Math.random() * 4)]); });

  if (signedIn) {
    const room = $('#people');
    if (room && document.body.classList.contains('room-page')) {
      const seat = async () => {
        const rows = $$('[data-uid]', room).filter(r => !r.querySelector('.buddy')).slice(0, 60); if (!rows.length) return;
        const looks = await Buddy.looks(rows.map(r => r.dataset.uid));
        rows.forEach(r => { if (looks[r.dataset.uid] && !r.querySelector('.buddy')) r.insertAdjacentHTML('beforeend', Buddy.html(looks[r.dataset.uid], 'seat')); });
      };
      seat(); new MutationObserver(seat).observe(room, { childList: true });
    }
    document.addEventListener('card-hit', e => {
      e.detail.forEach((h, i) => {
        if (h.state === 'won') { celebrate(); return showToast(`You beat ${h.name}! 🏆`, 'success', '', 7000, `/boss/${h.id}/`); }
        const n = document.createElement('b'); n.className = 'card-hurt'; n.style.setProperty('--i', i); n.textContent = `-${h.hurt} ${h.name}`; document.body.append(n); setTimeout(() => n.remove(), 1500);
      });
    });
    const at = path => location.pathname === path;
    Live.on('wave', d => {
      const el = document.createElement('div'); el.className = 'wave-in'; el.setAttribute('role', 'status');
      el.innerHTML = `${Buddy.html(d.buddy)}<p><b>${escapeHtml(d.who)}</b> waved at you 👋</p>${at('/campus/') ? '' : '<a class="btn btn--small" href="/campus/">Wave back</a>'}`;
      document.body.append(el); setTimeout(() => el.remove(), 6500);
    });
    Live.on('duel', d => { if (d.what === 'invite') showToast(`${d.who} wants a duel: ${d.title}`, 'info', '', 9000, `/duel/${d.id}/`); });
    Live.on('boss', d => {
      if (at(`/boss/${d.id}/`) || d.user === +document.body.dataset.user) return;
      if (d.state === 'won') { celebrate(); showToast(`${d.name} is down! ${d.who} landed the last hit.`, 'success', '', 8000, `/boss/${d.id}/`); }
      else if (d.kind === 'focus') showToast(`${d.who} hit ${d.name} for ${d.hurt}`, 'info', '', 5000, `/boss/${d.id}/`);
    });
    document.addEventListener('focus-logged', e => (e.detail.hits || []).forEach((h, i) => setTimeout(() => {
      if (h.state === 'won') celebrate();
      showToast(h.state === 'won' ? `You beat ${h.name}! 🏆` : `${h.hurt} damage to ${h.name}${h.weak ? ', weak spot' : ''}. ${h.percent}% left.`, 'success', '', 7000, `/boss/${h.id}/`);
    }, 1400 + i * 900)));
  }
})();
