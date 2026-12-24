(() => {
  const COLOURS = ['#7566ee', '#d6427a', '#0e8a80', '#2f6fe0', '#a63fc0', '#cf4a34', '#2b8a4b'];
  const store = (box, key, value) => {
    try { return value === undefined ? box.getItem(key) : box.setItem(key, value); } catch { return null; }
  };
  const spring = 'cubic-bezier(.3, 1.5, .5, 1)', soft = 'cubic-bezier(.4, 0, .2, 1)';
  const wait = ms => new Promise(r => setTimeout(r, ms));

  const run = (el, frames, duration, more = {}) => el.animate(frames, { duration, easing: soft, ...more });
  const body = (m, frames, ms, more) => run(m, frames.map(f => typeof f === 'string' ? { transform: f } : f), ms, more);
  const wink = (m, side = 1, delay = 0) => {
    run($$('.mark-eye', m)[side], [{ transform: 'none' }, { transform: 'scaleY(.09)', offset: .25 }, { transform: 'scaleY(.09)', offset: .7 }, { transform: 'none' }], 520, { delay });
    run($('.mark-mouth', m), [{ transform: 'none' }, { transform: 'scale(1.3, 1.9)', offset: .3 }, { transform: 'scale(1.3, 1.9)', offset: .75 }, { transform: 'none' }], 640, { delay });
  };
  const look = (m, path, ms, delay = 0) => $$('.mark-pupils', m).forEach(p =>
    run(p, path.map(([x, y]) => ({ transform: `translate(${x}px, ${y}px)` })), ms, { delay }));
  const sparks = m => {
    const b = m.getBoundingClientRect(), size = b.width / 8;
    for (let i = 0; i < 9; i++) {
      const s = document.createElement('i'), a = Math.PI * (1.08 + i / 9.6), far = b.width * (.8 + Math.random() * .5);
      s.className = 'mark-spark';
      s.style.cssText = `left:${b.left + b.width / 2}px;top:${b.top + b.height * .4}px;width:${size}px;height:${size * 1.25}px;background:${i % 2 ? '#ffd257' : COLOURS[i % COLOURS.length]}`;
      document.body.append(s);
      run(s, [{ transform: 'translate(-50%, -50%) scale(.3)', opacity: 1 }, { opacity: 1, offset: .6 },
        { transform: `translate(${Math.cos(a) * far}px, ${Math.sin(a) * far + b.width * .35}px) rotate(${i * 50}deg)`, opacity: 0 }], 850, { easing: 'cubic-bezier(.1, .7, .4, 1)' })
        .finished.catch(() => {}).then(() => s.remove());
    }
  };

  const ACTS = {
    hop(m) {
      body(m, ['none', 'scale(1.14, .8)', 'translateY(-26%) scale(.92, 1.1) rotate(-7deg)', 'scale(1.12, .86)', 'translateY(-8%)', 'none'], 900);
      wink(m, 1, 230);
    },
    flip(m) {
      body(m, ['none', 'scale(1.12, .8)', 'translateY(-24%) rotate(180deg)', 'translateY(-10%) rotate(360deg)', 'rotate(360deg) scale(1.14, .84)', 'rotate(360deg)'], 1000);
      wink(m, 0, 820);
    },
    duck(m) {
      body(m, ['none', { transform: 'scale(1.12, .16)', offset: .25 }, { transform: 'scale(1.12, .16)', offset: .5 }, { transform: 'scale(.86, 1.28)', offset: .7 }, 'none'], 1150);
      look(m, [[0, 0], [-2, 0], [2, 0], [0, 0]], 700, 780); wink(m, 1, 1400);
    },
    dance(m) {
      body(m, ['none', 'rotate(-13deg) translateY(-6%)', 'rotate(13deg)', 'rotate(-13deg) translateY(-6%)', 'rotate(13deg)', 'none'], 1100);
      wink(m, 0, 120); wink(m, 1, 640);
    },
    peek(m) {
      body(m, ['none', { transform: 'translateX(12%) rotate(12deg)', offset: .3 }, { transform: 'translateX(12%) rotate(12deg)', offset: .65 }, 'none'], 1300);
      look(m, [[0, 0], [2, 1], [2, 1], [0, 0]], 1300); wink(m, 1, 480);
    },
    cheer(m) {
      body(m, ['none', 'scale(1.16, .76)', 'translateY(-28%) scale(.9, 1.14)', 'scale(1.12, .86)', 'translateY(-16%) rotate(8deg)', 'none'], 1100);
      setTimeout(() => sparks(m), 300); wink(m, 1, 420);
    },
  };

  const marks = () => $$('.mark').filter(m => m.getClientRects().length);
  function play(name) {
    if (isStill() || document.hidden) return;
    marks().forEach(m => { m.getAnimations().forEach(a => a instanceof CSSAnimation || a.cancel()); ACTS[name](m); });
  }
  function nextColour() {
    const at = (COLOURS.indexOf(store(sessionStorage, 'sb-mark')) + 1) % COLOURS.length;
    root.style.setProperty('--mark', COLOURS[at]);
    store(sessionStorage, 'sb-mark', COLOURS[at]);
  }
  function nextAct() {
    const names = Object.keys(ACTS), at = (+store(sessionStorage, 'sb-act') || 0) % names.length;
    store(sessionStorage, 'sb-act', at + 1);
    return names[at];
  }
  const perform = name => { nextColour(); play(name || nextAct()); };

  async function hello() {
    const home = $('.brand .mark');
    if (!home) return root.classList.remove('hello');
    const stage = document.createElement('div');
    stage.className = 'hello-stage'; stage.setAttribute('aria-hidden', 'true');
    stage.innerHTML = `<div class="hello-buddy"></div><p>${[...'StudyBuddy'].map((l, i) => `<span style="--i:${i}">${l}</span>`).join('')}</p>`;
    const m = home.cloneNode(true), buddy = stage.firstChild;
    buddy.append(m); document.body.append(stage); home.style.visibility = 'hidden';
    let over = false;
    const end = () => {
      if (over) return; over = true;
      removeEventListener('keydown', end); home.style.visibility = ''; stage.remove(); root.classList.remove('hello');
    };
    stage.onclick = end; addEventListener('keydown', end);
    const beat = async (ms, step) => { if (!over) { step(); await wait(ms); } };
    await beat(950, () => body(m, [{ transform: 'translateY(-75vh) scale(.9, 1.15)', easing: 'cubic-bezier(.5, 0, .9, .6)' }, { transform: 'scale(1.25, .68)', offset: .5 }, { transform: 'translateY(-22%) scale(.95, 1.07)', offset: .72 }, { transform: 'scale(1.07, .92)', offset: .88 }, 'none'], 950));
    await beat(750, () => look(m, [[0, 0], [-2.2, 0], [-2.2, 0], [2.2, 0], [2.2, 0], [0, 0]], 750));
    for (let i = 0; i < 3; i++) await beat(190, () => { nextColour(); body(m, ['none', `rotate(${i % 2 ? 10 : -10}deg) scale(1.06)`, 'none'], 190); });
    await beat(1100, () => { stage.classList.add('named'); ACTS.cheer(m); });
    await beat(700, () => {
      const a = m.getBoundingClientRect(), b = home.getBoundingClientRect();
      stage.classList.add('leaving'); root.classList.remove('hello');
      const dx = b.left + b.width / 2 - a.left - a.width / 2, dy = b.bottom - a.bottom, k = b.width / a.width;
      body(m, ['none', { transform: 'scale(1.15, .8)', offset: .18 }, `translate(${dx}px, ${dy}px) rotate(360deg) scale(${k})`], 700, { easing: 'cubic-bezier(.6, 0, .3, 1)', fill: 'forwards' });
    });
    if (!over) { end(); play('hop'); }
  }

  if (root.classList.contains('hello')) hello();
  else {
    const opening = !store(sessionStorage, 'sb-act');
    setTimeout(() => perform(opening ? 'cheer' : ''), $('#arrival') && !isStill() ? 3100 : 380);
  }
  addEventListener('pageshow', e => { if (e.persisted) perform(); });
  $('.brand')?.addEventListener('pointerenter', () => perform());
  setInterval(() => play(['hop', 'peek', 'dance'][Math.floor(Math.random() * 3)]), 28000);
  window.Mark = { play, perform };
})();
