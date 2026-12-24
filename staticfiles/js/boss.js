(() => {
  let b = JSON.parse($('#bossData').textContent);
  const arena = $('#arena'), beast = $('#beast'), squad = $('#squad'), me = +document.body.dataset.user, esc = escapeHtml, rest = ms => new Promise(r => setTimeout(r, ms));
  const WHAT = { focus: 'focus block', card: 'flashcards', duel: 'duel' };
  beast.innerHTML = Buddy.monster(b.look);

  function health() {
    const v = b.hp / b.max * 100; arena.style.setProperty('--hp', v); arena.dataset.state = b.state;
    arena.classList.toggle('rage', b.state === 'alive' && v <= 30);
    $('#hpText').textContent = b.state === 'won' ? 'Beaten' : `${b.hp.toLocaleString()} / ${b.max.toLocaleString()}`;
    $('.hp.big').setAttribute('aria-valuenow', b.hp);
  }
  function people() {
    const old = Object.fromEntries($$('.fighter', squad).map(el => [el.dataset.id, el]));
    const shown = b.fighters.slice(0, 9);
    squad.replaceChildren(...shown.map(f => {
      const el = old[f.id] || Object.assign(document.createElement('div'), { className: 'fighter' }); el.dataset.id = f.id;
      if (!old[f.id]) { el.innerHTML = `<span class="charge" hidden></span><span class="face-b"></span><b>${esc(f.id === me ? 'You' : f.name)}</b>`; }
      const face = $('.face-b', el); if (JSON.stringify(face.look) !== JSON.stringify(f.buddy)) Buddy.draw(face, f.buddy);
      el.ends = f.ends; return el;
    }));
    const top = Math.max(1, ...b.fighters.map(f => f.damage));
    $('#ranks').innerHTML = b.fighters.map(f => `<div class="rank">${Buddy.html(f.buddy)}<span><b>${esc(f.id === me ? 'You' : f.name)}</b><span class="meter"><i style="--v:${f.damage / top * 100}"></i></span></span><span class="num">${f.damage.toLocaleString()}<small>${f.today ? `+${f.today} today` : 'none today'}</small></span></div>`).join('');
    $('#hits').innerHTML = b.hits.map(h => `<p><b>${esc(h.who)}</b> hit for <b class="num">${h.amount}</b>${h.weak ? ' <em>weak spot</em>' : ''}<small>${WHAT[h.kind]}, ${new Date(h.at).toLocaleString([], { weekday: 'short', hour: 'numeric', minute: '2-digit' })}</small></p>`).join('') || '<p class="muted">Nobody has hit it yet. Be the first.</p>';
    tick();
  }
  function tick() {
    $$('.fighter', squad).forEach(el => {
      const left = el.ends ? Math.round((el.ends - Date.now()) / 1000) : 0, c = $('.charge', el);
      c.hidden = left <= 0 || b.state !== 'alive'; el.classList.toggle('charging', !c.hidden);
      if (left > 0) c.textContent = `hits in ${Focus.clock(left)}`;
    });
  }
  async function hit(uid, hurt, weak, final) {
    const from = $(`.fighter[data-id="${uid}"]`, squad), target = beast.getBoundingClientRect(), x = target.left + target.width / 2, y = target.top + target.height * .5;
    if (from && !isStill()) {
      const face = $('.face-b', from), s = face.getBoundingClientRect(); Buddy.act(face, 'lunge');
      const n = Math.min(7, 2 + Math.floor(hurt / 8));
      await Promise.all(Array.from({ length: n }, async (_, i) => {
        const orb = document.createElement('i'); orb.className = `orb${weak ? ' weak' : ''}`; document.body.append(orb);
        const sx = s.left + s.width / 2, sy = s.top + s.height * .4, mx = (sx + x) / 2 + (Math.random() - .5) * 180, my = Math.min(sy, y) - 60 - Math.random() * 90;
        await orb.animate([{ transform: `translate(${sx}px,${sy}px) scale(.4)` }, { transform: `translate(${mx}px,${my}px) scale(1.2)`, offset: .5 }, { transform: `translate(${x + (Math.random() - .5) * 60}px,${y + (Math.random() - .5) * 60}px) scale(.8)` }], { duration: 620, delay: i * 80, easing: 'cubic-bezier(.4,0,.7,1)', fill: 'both' }).finished.catch(() => {}); orb.remove();
      }));
    }
    const n = document.createElement('b'); n.className = `hurt${weak ? ' weak' : ''}`; n.textContent = `-${hurt}`; $('.arena-floor').append(n); setTimeout(() => n.remove(), 1300);
    if (!isStill()) { $('.m-all', beast).animate([{ transform: 'none', filter: 'none' }, { transform: 'translate(12px,-4px) rotate(4deg) scale(.96)', filter: 'brightness(2.2)' }, { transform: 'translate(-9px,2px) rotate(-3deg)' }, { transform: 'none', filter: 'none' }], { duration: 420 }); if (hurt >= 20) arena.animate([{ transform: 'none' }, { transform: 'translate(7px,-4px)' }, { transform: 'translate(-6px,4px)' }, { transform: 'none' }], { duration: 260 }); }
    health();
    if (final) { await rest(500); arena.classList.add('falling'); celebrate(); setTimeout(celebrate, 700); $$('.face-b', squad).forEach((f, i) => setTimeout(() => Buddy.act(f, 'cheer'), i * 120)); }
  }
  let queue = Promise.resolve();
  const refresh = async () => { try { const d = await (await fetch(`/boss/${b.id}/state/`)).json(); b = d; health(); people(); } catch { } };
  Live.on('boss', d => { if (d.id !== b.id) return; queue = queue.then(async () => { b.hp = d.hp; b.state = d.state; await hit(d.user, d.hurt, d.weak, d.state === 'won'); await refresh(); }); });
  let soon; Live.on('campus', () => { clearTimeout(soon); soon = setTimeout(refresh, 900); });
  Live.on('open', d => { if (d.again) refresh(); });
  health(); people(); setInterval(tick, 1000);
  beast.onclick = () => { if (!isStill()) $('.m-all', beast).animate([{ transform: 'none' }, { transform: 'scale(1.06,1.1) translateY(-4%)' }, { transform: 'none' }], { duration: 500 }); };
})();
