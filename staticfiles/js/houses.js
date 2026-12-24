(() => {
  let w = JSON.parse($('#warData').textContent); const esc = escapeHtml;
  const MARK = ['<path d="M34 34h32v32q-16 12-32 0zM40 26h20v8H40zM50 16v10" />', '<circle cx="58" cy="54" r="13"/><path d="M50 44L22 26l22 34z"/>', '<path d="M50 80V24M50 66L30 54M50 66l20-12M50 50L32 38M50 50l18-12M50 36l-12-9M50 36l12-9" fill="none" stroke-width="7"/>', '<circle cx="50" cy="26" r="7" fill="none" stroke-width="6"/><path d="M50 34v42M36 44h28M26 58q4 20 24 20t24-20" fill="none" stroke-width="7"/>'];
  const crest = i => `<svg class="crest" viewBox="0 0 100 110" aria-hidden="true"><path d="M8 104V46a42 42 0 0 1 84 0v58L50 92z" fill="${w.houses[i].colour}"/><g fill="#fff" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" transform="translate(0 2)">${MARK[i]}</g></svg>`;
  window.crest = crest;
  const SIZE = [[4, 3], [3, 4], [2, 5], [5, 3], [4, 3], [3, 5], [5, 2], [4, 2]];
  function draw() {
    const mine = w.house !== null, left = Math.max(0, w.ends - Date.now()), days = Math.floor(left / 864e5), hours = Math.floor(left % 864e5 / 36e5);
    $('#joinBox').hidden = mine; $('#warLine').textContent = `${days ? `${days} day${days > 1 ? 's' : ''} and ` : ''}${hours} hour${hours === 1 ? '' : 's'} until the flag changes hands.${w.flag !== null ? ` House ${w.houses[w.flag].name} won last week.` : ''}`;
    $('#crests').innerHTML = w.houses.map((_, i) => crest(i)).join('');
    $('#map').innerHTML = w.buildings.map((b, i) => {
      const s = w.score[i], owner = w.owners[i], top = Math.max(1, ...s), all = s.reduce((a, c) => a + c, 0), my = mine ? s[w.house] : 0, lead = Math.max(...s.filter((_, h) => h !== w.house)), [c, r] = SIZE[i];
      return `<button type="button" class="hold" data-b="${i}" aria-pressed="${mine && w.target === i}" style="--h:${owner === null ? 'var(--raised-2)' : w.houses[owner].colour}">
        <span class="hold-top">${owner === null ? '' : crest(owner)}</span><span class="hold-body" style="--c:${c}">${Array.from({ length: c * r }, (_, n) => `<i class="${n < Math.ceil(Math.min(1, all / 300) * c * r) ? 'on' : ''}"></i>`).join('')}</span>
        <b>${b}</b><span class="shares">${s.map((v, h) => `<i style="flex:${v / top || .001};background:${w.houses[h].colour}"></i>`).join('')}</span><small>${owner === null ? (all ? 'Tied' : 'Nobody yet') : mine && owner === w.house ? `Yours by ${my - lead} min` : mine ? `${lead - my + 1} min to take it` : `House ${w.houses[owner].name}`}</small></button>`;
    }).join('');
    const rows = w.houses.map((h, i) => ({ ...h, i, held: w.owners.filter(o => o === i).length, min: w.score.reduce((a, s) => a + s[i], 0) })).sort((a, b) => b.held - a.held || b.min - a.min);
    $('#table').innerHTML = rows.map(h => `<div class="rank">${crest(h.i)}<span><b>House ${h.name}${h.i === w.house ? ' (you)' : ''}</b><span class="meter"><i style="--v:${h.held / 8 * 100};background:${h.colour}"></i></span></span><span class="num">${h.held} held<small>${h.min.toLocaleString()} min, ${h.people} ${h.people === 1 ? 'person' : 'people'}</small></span></div>`).join('');
    $('#heroHead').textContent = mine ? `Top of House ${w.houses[w.house].name}` : 'Top of your house';
    $('#heroes').innerHTML = w.heroes.map(([n, m], i) => `<div class="topic-line"><span style="color:inherit">${i + 1}. ${esc(n)}</span><span class="muted num">${m} min</span></div>`).join('') || `<p class="muted">${mine ? 'Nobody has scored this week. Be the first.' : 'Open your envelope to see your house.'}</p>`;
  }
  $('#join').onclick = async e => {
    e.target.disabled = true;
    try { w = await post('/api/houses/join/'); const h = w.houses[w.house]; $('#revealBody').innerHTML = `<div class="crest-flip">${crest(w.house)}</div><h2 id="revealTitle">House ${h.name}</h2><p class="muted">You’re one of ${h.people}. Tap a building to choose where your minutes go.</p><button class="btn btn--main" data-done>For House ${h.name}!</button>`; $('#reveal').showModal(); celebrate(); $('[data-done]').onclick = () => $('#reveal').close(); draw(); }
    catch { e.target.disabled = false; showToast('That did not work. Try again.', 'error'); }
  };
  $('#map').onclick = async e => { const b = e.target.closest('[data-b]'); if (!b) return; if (w.house === null) { $('#joinBox').scrollIntoView({ block: 'center', behavior: isStill() ? 'auto' : 'smooth' }); return showToast('Open your envelope first.'); } try { const n = b.dataset.b; w = await post('/api/houses/target/', { building: n }); draw(); $(`[data-b="${n}"]`).focus(); showToast(`Your minutes now go to the ${w.buildings[n]}.`, 'success'); } catch { showToast('That was not saved. Try again.', 'error'); } };
  let soon; Live.on('war', d => { clearTimeout(soon); soon = setTimeout(async () => { try { w = await (await fetch('/api/houses/')).json(); draw(); const el = $(`[data-b="${d.building}"]`); if (d.taken && el) { el.classList.add('taken'); showToast(`House ${w.houses[d.house].name} took the ${w.buildings[d.building]}`, 'info'); } } catch { } }, 500 + Math.random() * 900); });
  draw(); setInterval(draw, 60000);
})();
