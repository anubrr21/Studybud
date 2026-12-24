(() => {
  const R = Math.random, TAU = Math.PI * 2;
  const many = (n, f) => Array.from({ length: Math.round(n) }, f);

  const painters = {
    observatory(w, h) {
      const stars = many(w * h / 6500, () => ({ x: R() * w, y: R() * h, r: .4 + R() * 1.3, p: R() * TAU, s: .4 + R() * 1.4 }));
      const bright = many(Math.max(5, w / 130), () => ({ x: 0, y: h * (.06 + R() * .36) }));
      bright.forEach((b, i) => { b.x = w * (i + .15 + R() * .7) / bright.length; });
      let shoot = null, next = 3;
      const phase = ((Date.now() - 947182440000) / 864e5 / 29.530588853) % 1;
      const mr = Math.max(9, Math.min(w, h) * .055), moon = (c, x, y) => {
        c.globalAlpha = .1; c.fillStyle = '#ffe9cf'; c.beginPath(); c.arc(x, y, mr * 1.7, 0, TAU); c.fill();
        c.globalAlpha = 1; c.fillStyle = '#1b2350'; c.beginPath(); c.arc(x, y, mr, 0, TAU); c.fill();
        const k = Math.cos(phase * TAU), waxing = phase < .5;
        c.fillStyle = '#ffeeda'; c.beginPath();
        c.arc(x, y, mr, -Math.PI / 2, Math.PI / 2, !waxing);
        c.ellipse(x, y, mr * Math.abs(k), mr, 0, Math.PI / 2, -Math.PI / 2, waxing ? k > 0 : k < 0); c.fill();
      };
      const draw = (c, t, dt, mx, p) => {
        const drift = mx * 12;
        moon(c, w * .9 + drift * 1.6, h * .3 + p.my * 8);
        for (const s of stars) {
          c.globalAlpha = .35 + .5 * Math.abs(Math.sin(t * s.s + s.p));
          c.fillStyle = '#dfe4ff';
          c.beginPath(); c.arc(s.x + drift * s.r, s.y, s.r, 0, TAU); c.fill();
        }
        const cycle = t % 26, shown = Math.min(1, cycle / 14), fade = cycle > 21 ? 1 - (cycle - 21) / 5 : 1;
        c.strokeStyle = '#8fb8ff'; c.lineWidth = 1; c.globalAlpha = .2 * fade;
        c.beginPath();
        const reach = shown * (bright.length - 1);
        bright.forEach((b, i) => {
          if (i > reach + 1) return;
          if (!i) return c.moveTo(b.x + drift, b.y);
          const a = bright[i - 1], k = Math.min(1, reach - i + 1);
          if (k > 0) c.lineTo(a.x + (b.x - a.x) * k + drift, a.y + (b.y - a.y) * k);
        });
        c.stroke();
        c.fillStyle = '#fff'; c.globalAlpha = .9;
        for (const b of bright) { c.beginPath(); c.arc(b.x + drift, b.y, 1.8, 0, TAU); c.fill(); }
        if ((next -= dt) < 0) { shoot = { x: w * (.2 + R() * .7), y: h * R() * .3, l: 1 }; next = 7 + R() * 9; }
        if (shoot) {
          shoot.x -= 620 * dt; shoot.y += 260 * dt; shoot.l -= dt * 1.1;
          const g = c.createLinearGradient(shoot.x, shoot.y, shoot.x + 120, shoot.y - 50);
          g.addColorStop(0, '#ffd9c8'); g.addColorStop(1, 'transparent');
          c.strokeStyle = g; c.lineWidth = 2; c.globalAlpha = Math.max(0, shoot.l);
          c.beginPath(); c.moveTo(shoot.x, shoot.y); c.lineTo(shoot.x + 120, shoot.y - 50); c.stroke();
          if (shoot.l <= 0) shoot = null;
        }
      };
      draw.pulse = (x, y) => { shoot = { x, y, l: 1 }; };
      return draw;
    },

    monsoon(w, h) {
      const rain = many(w / 9, () => ({ x: R() * w * 1.2, y: R() * h, v: 520 + R() * 480, l: 12 + R() * 20 }));
      const beads = many(w / 42, () => ({ x: R() * w, y: R() * h, r: 1.6 + R() * 3.4, v: 0, wait: R() * 14 }));
      const rings = [];
      let bolt = null, storm = 9 + R() * 14;
      const strike = x => { const pts = [[x, 0]]; let y = 0; while (y < h * .5) { y += h * (.03 + R() * .05); x += (R() - .5) * w * .05; pts.push([x, y]); } bolt = { pts, l: 1 }; };
      const draw = (c, t, dt, mx) => {
        if ((storm -= dt) < 0) { strike(w * (.1 + R() * .8)); storm = 18 + R() * 26; }
        if (bolt) {
          bolt.l -= dt * 1.7;
          c.globalAlpha = Math.max(0, bolt.l) * .13; c.fillStyle = '#cfefff'; c.fillRect(0, 0, w, h);
          c.globalAlpha = Math.max(0, bolt.l) * .8; c.strokeStyle = '#eafaff'; c.lineWidth = 2; c.beginPath();
          bolt.pts.forEach(([x, y], i) => i ? c.lineTo(x, y) : c.moveTo(x, y)); c.stroke();
          if (bolt.l <= 0) bolt = null;
        }
        c.strokeStyle = '#a9dbe6'; c.lineWidth = 1; c.globalAlpha = .26;
        c.beginPath();
        for (const d of rain) {
          d.y += d.v * dt; d.x -= d.v * (.12 + mx * .08) * dt;
          if (d.y > h) {
            if (rings.length < 26) rings.push({ x: d.x, y: h - R() * h * .07, r: 0 });
            d.y = -30; d.x = R() * w * 1.2;
          }
          c.moveTo(d.x, d.y); c.lineTo(d.x + d.l * .12, d.y - d.l);
        }
        c.stroke();
        for (let i = rings.length; i--;) {
          const r = rings[i]; r.r += 26 * dt;
          if (r.r > 15) { rings.splice(i, 1); continue; }
          c.globalAlpha = .34 * (1 - r.r / 15);
          c.beginPath(); c.ellipse(r.x, r.y, r.r, r.r * .3, 0, 0, TAU); c.stroke();
        }
        for (const b of beads) {
          if ((b.wait -= dt) < 0) b.v = Math.min(150, b.v + 90 * dt);
          b.y += b.v * dt;
          if (b.v > 4) { c.globalAlpha = .1; c.fillStyle = '#d7f3f6'; c.fillRect(b.x - b.r * .3, b.y - b.v * .35, b.r * .6, b.v * .35); }
          if (b.y > h + 10) Object.assign(b, { y: -5, x: R() * w, v: 0, wait: R() * 12 });
          c.globalAlpha = .34; c.fillStyle = '#d7f3f6';
          c.beginPath(); c.ellipse(b.x, b.y, b.r * .85, b.r, 0, 0, TAU); c.fill();
        }
      };
      draw.pulse = (x, y) => { for (let i = 0; i < 4; i++) rings.push({ x, y, r: -i * 4 + .1 > 0 ? 0 : 0.1 + i * 2 }); if (y < h * .3) strike(x); };
      return draw;
    },

    chalkboard(w, h) {
      const lines = ['E = mc²', '∫ eˣ dx = eˣ + C', 'a² + b² = c²', 'F = ma', 'sin²θ + cos²θ = 1', 'PV = nRT', 'O(n log n)', 'eⁱᵖ + 1 = 0', 'λ = h / p', 'ΔG = ΔH − TΔS', 'd/dx xⁿ = nxⁿ⁻¹'];
      lines[7] = 'e^(iπ) + 1 = 0';
      const dust = many(w / 26, () => ({ x: R() * w, y: R() * h, r: .5 + R() * 1.4, v: 6 + R() * 12, p: R() * TAU }));
      const slot = i => ({ text: lines[Math.floor(R() * lines.length)], x: w * (.04 + R() * .7), y: h * (.1 + R() * .85), s: Math.max(9, Math.min(34, w / 34)) * (.8 + R() * .6), a: (R() - .5) * .16, t: -i * 3.2, life: 15 + R() * 6 });
      const notes = many(Math.min(6, 1 + w / 260), (_, i) => slot(i));
      const trail = [], marks = [];
      const draw = (c, t, dt, mx, p) => {
        if (p.moved) trail.push({ x: p.x, y: p.y, l: 1 });
        c.strokeStyle = '#ffd3df'; c.lineWidth = 3; c.lineCap = 'round';
        trail.forEach((q, i) => { q.l -= dt * 1.1; const a = trail[i - 1]; if (!a || q.l <= 0) return; c.globalAlpha = q.l * .3; c.beginPath(); c.moveTo(a.x, a.y); c.lineTo(q.x, q.y); c.stroke(); });
        while (trail.length && trail[0].l <= 0) trail.shift();
        for (let i = marks.length; i--;) {
          const m = marks[i]; m.t += dt; if (m.t > 3) { marks.splice(i, 1); continue; }
          c.globalAlpha = .5 * Math.min(1, 3 - m.t); c.lineWidth = 2.4; c.beginPath();
          const n = Math.min(5, m.t * 9);
          for (let k = 0; k <= n; k++) { const a = -Math.PI / 2 + k * TAU * 2 / 5; c[k ? 'lineTo' : 'moveTo'](m.x + Math.cos(a) * 26, m.y + Math.sin(a) * 26); }
          c.stroke();
        }
        c.fillStyle = '#f5f7ee';
        notes.forEach((n, i) => {
          n.t += dt;
          if (n.t > n.life) notes[i] = slot(0);
          if (n.t < 0) return;
          const chars = Math.floor(n.t * 6), out = Math.max(0, n.t - n.life + 4) / 4;
          c.save(); c.translate(n.x, n.y); c.rotate(n.a);
          c.font = `400 ${n.s}px Kalam, cursive`; c.globalAlpha = .17 * (1 - out);
          c.fillText(n.text.slice(0, chars), 0, 0); c.restore();
        });
        for (const d of dust) {
          d.y += d.v * dt; if (d.y > h) { d.y = 0; d.x = R() * w; }
          c.globalAlpha = .26;
          c.beginPath(); c.arc(d.x + Math.sin(t * .6 + d.p) * 10, d.y, d.r, 0, TAU); c.fill();
        }
      };
      draw.pulse = (x, y) => marks.push({ x, y, t: 0 });
      return draw;
    },

    gulmohar(w, h) {
      const shades = ['#e2432a', '#f0653a', '#d42f1c', '#f58a3c'];
      const petals = many(Math.max(9, w / 42), () => ({ x: R() * w * 1.1, y: R() * h, s: 5 + R() * 8, v: 22 + R() * 34, p: R() * TAU, spin: .6 + R() * 1.6, c: shades[Math.floor(R() * 4)] }));
      const clouds = many(3, (_, i) => ({ x: R() * w, y: h * (.07 + i * .13), s: Math.min(1, w / 700) * (.7 + R() * .6), v: 4 + R() * 5 }));
      const push = (x, y, reach, force) => petals.forEach(q => { const dx = q.x - x, dy = q.y - y, d = Math.hypot(dx, dy) || 1; if (d < reach) { const f = (1 - d / reach) * force; q.vx += dx / d * f; q.vy += dy / d * f; } });
      petals.forEach(q => { q.vx = q.vy = 0; });
      let birds = null, flock = 5;
      const draw = (c, t, dt, mx, p) => {
        if (p.moved) push(p.x, p.y, 130, 46);
        if ((flock -= dt) < 0) { birds = { x: -90, y: h * (.12 + R() * .2) }; flock = 26 + R() * 20; }
        if (birds) {
          birds.x += w * .05 * dt + 34 * dt; c.strokeStyle = '#3c5560'; c.lineWidth = 1.5; c.globalAlpha = .5; c.beginPath();
          for (let i = 0; i < 7; i++) { const x = birds.x - Math.abs(i - 3) * 17, y = birds.y + (i - 3) * 9 + Math.sin(t + i) * 3, f = Math.sin(t * 7 + i) * 4; c.moveTo(x - 7, y - f); c.quadraticCurveTo(x - 2, y - 2, x, y); c.quadraticCurveTo(x + 2, y - 2, x + 7, y - f); }
          c.stroke(); if (birds.x > w + 120) birds = null;
        }
        c.fillStyle = '#fff';
        for (const k of clouds) {
          k.x += k.v * dt; if (k.x > w + 160) k.x = -170;
          c.globalAlpha = .55; c.beginPath();
          for (const [x, y, r] of [[0, 0, 30], [34, -14, 38], [76, -4, 32], [106, 4, 22]]) { c.moveTo(k.x + x * k.s + r * k.s, k.y + y * k.s); c.arc(k.x + x * k.s, k.y + y * k.s, r * k.s, 0, TAU); }
          c.fill();
        }
        for (const q of petals) {
          q.y += (q.v + q.vy) * dt; q.x += (Math.sin(t * .8 + q.p) * 26 - 9 + mx * 26 + q.vx) * dt;
          q.vx *= .95; q.vy *= .95;
          if (q.y > h + 16) { q.y = -16; q.x = R() * w * 1.1; }
          c.save(); c.translate(q.x, q.y); c.rotate(q.p + t * q.spin * .5);
          c.scale(1, .35 + .65 * Math.abs(Math.cos(t * q.spin + q.p)));
          c.globalAlpha = .8; c.fillStyle = q.c;
          c.beginPath(); c.moveTo(0, q.s);
          c.bezierCurveTo(-q.s * .3, q.s * .2, -q.s, 0, -q.s * .8, -q.s * .7);
          c.quadraticCurveTo(-q.s * .4, -q.s * 1.15, 0, -q.s * .8);
          c.quadraticCurveTo(q.s * .4, -q.s * 1.15, q.s * .8, -q.s * .7);
          c.bezierCurveTo(q.s, 0, q.s * .3, q.s * .2, 0, q.s); c.fill(); c.restore();
        }
      };
      draw.pulse = (x, y) => push(x, y, 340, 420);
      return draw;
    },

    notebook(w, h) {
      const k = Math.min(1, w / 500);
      const fly = i => ({ x: -60 - i * w * .5, y: h * (.2 + R() * .65), v: (46 + R() * 34) * Math.max(.5, k), p: R() * TAU, s: (15 + R() * 9) * Math.max(.55, k), trail: [] });
      const planes = many(Math.min(3, 1 + w / 500), (_, i) => fly(i));
      if (w < 300) planes[0].x = w * .1;
      const ink = [];
      const draw = (c, t, dt, mx, p) => {
        c.lineJoin = c.lineCap = 'round';
        if (p.moved) ink.push({ x: p.x, y: p.y, l: 1 });
        c.strokeStyle = '#2148d8';
        ink.forEach((q, i) => { q.l -= dt * 1.4; const a = ink[i - 1]; if (!a || q.l <= 0) return; c.globalAlpha = q.l * .28; c.lineWidth = 1 + q.l * 2; c.beginPath(); c.moveTo(a.x, a.y); c.lineTo(q.x, q.y); c.stroke(); });
        while (ink.length && ink[0].l <= 0) ink.shift();
        planes.forEach((p, i) => {
          p.x += p.v * dt;
          const y = p.y + Math.sin(t * .7 + p.p) * h * .06, a = Math.cos(t * .7 + p.p) * .2 - .06;
          if (!p.trail.length || p.x - p.trail[p.trail.length - 1][0] > 9) p.trail.push([p.x, y]);
          if (p.trail.length > 46) p.trail.shift();
          c.strokeStyle = '#d8354a'; c.lineWidth = 1.6; c.setLineDash([5, 7]);
          c.globalAlpha = .38; c.beginPath();
          p.trail.forEach(([x, ty], n) => n ? c.lineTo(x, ty) : c.moveTo(x, ty)); c.stroke(); c.setLineDash([]);
          c.save(); c.translate(p.x, y); c.rotate(a); c.globalAlpha = .95;
          c.strokeStyle = '#2148d8'; c.fillStyle = '#fff'; c.lineWidth = 1.5;
          const s = p.s;
          c.beginPath(); c.moveTo(s * 1.3, 0); c.lineTo(-s, -s * .75); c.lineTo(-s * .55, 0); c.closePath(); c.fill(); c.stroke();
          c.fillStyle = '#d3def5';
          c.beginPath(); c.moveTo(s * 1.3, 0); c.lineTo(-s * .55, 0); c.lineTo(-s * .8, s * .6); c.closePath(); c.fill(); c.stroke();
          c.restore();
          if (p.x > w + 480) planes[i] = p.once ? null : fly(0);
        });
        for (let i = planes.length; i--;) if (!planes[i]) planes.splice(i, 1);
      };
      draw.pulse = (x, y) => { if (planes.length < 9) planes.push({ ...fly(0), x, y, p: 0, v: 190, once: true }); };
      return draw;
    },

    library(w, h) {
      const motes = many(Math.max(14, w * h / 17000), () => ({ x: R() * w, y: R() * h, r: .6 + R() * 1.9, v: 4 + R() * 9, p: R() * TAU }));
      const sparks = [], moth = { a: 0, r: 60 };
      const draw = (c, t, dt, mx, p) => {
        if (p.in) {
          const r = 150 + Math.sin(t * 9) * 5 + Math.sin(t * 3.7) * 7, g = c.createRadialGradient(p.x, p.y, 0, p.x, p.y, r);
          g.addColorStop(0, '#ffb95a'); g.addColorStop(1, 'transparent'); c.globalAlpha = .13; c.fillStyle = g; c.fillRect(p.x - r, p.y - r, r * 2, r * 2);
        }
        for (let i = sparks.length; i--;) { const s = sparks[i]; s.l -= dt * .7; s.x += s.vx * dt; s.y += s.vy * dt; s.vy -= 26 * dt; if (s.l <= 0) { sparks.splice(i, 1); continue; } c.globalAlpha = s.l; c.fillStyle = '#ffcf7d'; c.beginPath(); c.arc(s.x, s.y, 1.8, 0, TAU); c.fill(); }
        const lx = w * .72, f = .13 + .018 * Math.sin(t * 2.3) + .012 * Math.sin(t * 5.1);
        const g = c.createRadialGradient(lx, -h * .05, 0, lx, 0, h * 1.05);
        g.addColorStop(0, '#ffc777'); g.addColorStop(1, 'transparent');
        c.globalAlpha = f; c.fillStyle = g;
        c.beginPath(); c.moveTo(lx - w * .03, 0); c.lineTo(lx + w * .03, 0); c.lineTo(lx + w * .36, h); c.lineTo(lx - w * .42, h); c.fill();
        c.fillStyle = '#ffd89a';
        for (const m of motes) {
          m.y -= m.v * dt; if (m.y < -5) { m.y = h + 5; m.x = R() * w; }
          const x = m.x + Math.sin(t * .3 + m.p) * 22 + mx * 14 * m.r;
          const lit = Math.max(.1, 1 - Math.abs(x - lx) / (w * .5));
          c.globalAlpha = lit * (.3 + .3 * Math.sin(t * .9 + m.p));
          if (c.globalAlpha > 0) { c.beginPath(); c.arc(x, m.y, m.r, 0, TAU); c.fill(); }
        }
        moth.a += dt * (1.1 + Math.sin(t * .7) * .7); moth.r = Math.min(w, h) * (.13 + .06 * Math.sin(t * .43));
        const bx = lx + Math.cos(moth.a) * moth.r * 1.5, by = h * .2 + Math.sin(moth.a * 1.3) * moth.r * .7, f2 = Math.abs(Math.sin(t * 17)) * 5 + 1;
        c.globalAlpha = .7; c.fillStyle = '#f4d9b0'; c.beginPath(); c.ellipse(bx - f2 / 2, by, f2 / 2 + .6, 3.4, .5, 0, TAU); c.ellipse(bx + f2 / 2, by, f2 / 2 + .6, 3.4, -.5, 0, TAU); c.fill();
      };
      draw.pulse = (x, y) => { for (let i = 0; i < 16; i++) sparks.push({ x, y, vx: (R() - .5) * 120, vy: -R() * 90, l: .6 + R() * .5 }); };
      return draw;
    },

    train(w, h) {
      const ridge = (base, rough, step) => { const n = Math.ceil(w / step) + 3; return { pts: many(n, (_, i) => base + Math.sin(i * 1.7) * rough * .5 + R() * rough), step, x: 0 }; };
      const far = ridge(h * .6, h * .1, w / 5), mid = ridge(h * .74, h * .08, w / 7), near = ridge(h * .88, h * .05, w / 6);
      const stars = many(w * h / 13000, () => ({ x: R() * w, y: R() * h * .55, r: .4 + R(), p: R() * TAU }));
      const homes = many(Math.max(5, w / 90), () => ({ x: R() * w * 1.2, y: h * (.79 + R() * .08), r: 1.3 + R() * 1.7, n: 1 + Math.floor(R() * 3) }));
      let pole = w * .7, other = null, wait = 7, sway = 0;
      const land = (c, l, v, dt, fill) => {
        l.x -= v * dt; if (l.x < -l.step) { l.x += l.step; l.pts.push(l.pts.shift()); }
        c.fillStyle = fill; c.beginPath(); c.moveTo(-5, h + 5); c.lineTo(l.x, l.pts[0]);
        for (let i = 1; i < l.pts.length; i++) { const x = l.x + i * l.step, px = x - l.step / 2; c.quadraticCurveTo(x - l.step, l.pts[i - 1], px, (l.pts[i - 1] + l.pts[i]) / 2); }
        c.lineTo(w + l.step, h + 5); c.fill();
      };
      const draw = (c, t, dt, mx) => {
        const k = Math.max(.35, Math.min(1, w / 1100)); sway = Math.sin(t * 2.1) * 1.5 * k;
        c.save(); c.translate(0, sway); c.fillStyle = '#e4d8ff';
        for (const s of stars) { c.globalAlpha = .3 + .35 * Math.abs(Math.sin(t * .7 + s.p)); c.beginPath(); c.arc(s.x + mx * 4, s.y, s.r, 0, TAU); c.fill(); }
        c.globalAlpha = 1; land(c, far, 9 * k, dt, '#291c52'); land(c, mid, 34 * k, dt, '#201543');
        c.fillStyle = '#ffd07a';
        for (const q of homes) { q.x -= 62 * k * dt; if (q.x < -30) { q.x = w + R() * w * .25; } for (let i = 0; i < q.n; i++) { c.globalAlpha = .16; c.beginPath(); c.arc(q.x + i * 9, q.y, q.r * 4, 0, TAU); c.fill(); c.globalAlpha = .9; c.fillRect(q.x + i * 9 - q.r, q.y - q.r, q.r * 2, q.r * 2); } }
        c.globalAlpha = 1; land(c, near, 160 * k, dt, '#150d30');
        const gap = w * .55; pole -= 520 * k * dt; if (pole < -gap) pole += gap;
        c.strokeStyle = '#0f0926'; c.globalAlpha = .75; c.lineWidth = Math.max(1, 2 * k);
        for (const y of [.2, .24]) { c.beginPath(); for (let x = pole - gap; x < w + gap; x += gap) { c.moveTo(x, h * y); c.quadraticCurveTo(x + gap / 2, h * (y + .1), x + gap, h * y); } c.stroke(); }
        c.lineWidth = Math.max(2, 9 * k); c.beginPath(); for (let x = pole; x < w + gap; x += gap) { c.moveTo(x, h * .14); c.lineTo(x, h); } c.stroke();
        c.lineWidth = Math.max(1, 4 * k); c.beginPath(); for (let x = pole; x < w + gap; x += gap) { c.moveTo(x - 34 * k, h * .2); c.lineTo(x + 34 * k, h * .2); } c.stroke();
        if ((wait -= dt) < 0 && !other) { other = { x: -w * 1.6 }; wait = 34 + R() * 26; }
        if (other) {
          other.x += w * 2.1 * dt; const cw = 74 * k;
          for (let i = 0; i < Math.ceil(w * 1.5 / cw); i++) { const x = other.x + i * cw; if (x < -cw || x > w) continue; c.globalAlpha = .4; c.fillStyle = '#0f0926'; c.fillRect(x, h * .8, cw, h * .16); c.globalAlpha = .36; c.fillStyle = '#ffdb94'; c.fillRect(x + cw * .16, h * .83, cw * .66, h * .055); }
          if (other.x > w) other = null;
        }
        c.restore();
      };
      draw.pulse = () => { if (!other) other = { x: -w * 1.6 }; };
      return draw;
    },

    kites(w, h) {
      const shades = [['#e0218a', '#ffc531'], ['#0b8f6a', '#fff2c9'], ['#f0521f', '#2a2f7f'], ['#2a2f7f', '#ff8fc4'], ['#ffc531', '#e0218a'], ['#0b8f6a', '#ffc531']];
      const k = Math.max(.42, Math.min(1, w / 1000));
      const kites = many(Math.max(3, Math.min(7, w / 170)), (_, i, n = Math.max(3, Math.min(7, w / 170))) => { const x = w * (.1 + i / n * .92), y = h * (.12 + R() * .42); return { hx: x, hy: y, x, y, vx: 0, vy: 0, a: 0, s: (17 + R() * 15) * k, p: R() * TAU, c: shades[i % shades.length], from: x + (R() - .5) * w * .3 }; });
      const roofs = []; for (let x = 0; x < w;) { const b = w * (.05 + R() * .08); roofs.push([x, b, h * (.05 + R() * .08), R()]); x += b; }
      const clouds = many(3, (_, i) => ({ x: R() * w, y: h * (.1 + i * .14), s: k * (.8 + R() * .8), v: 3 + R() * 4 }));
      const draw = (c, t, dt, mx, p) => {
        c.fillStyle = '#fff';
        for (const q of clouds) { q.x += q.v * dt; if (q.x > w + 200) q.x = -220; c.globalAlpha = .6; for (const [x, y, rx] of [[0, 0, 70], [50, -12, 52], [98, 3, 60]]) { c.beginPath(); c.ellipse(q.x + x * q.s, q.y + y * q.s, rx * q.s, 13 * q.s, 0, 0, TAU); c.fill(); } }
        const gust = Math.sin(t * .37) * 18 + mx * 60;
        for (const q of kites) {
          const tx = q.hx + gust + Math.sin(t * .6 + q.p) * 34 * k, ty = q.hy + Math.sin(t * .9 + q.p * 2) * 20 * k;
          let ax = (tx - q.x) * 2.2, ay = (ty - q.y) * 2.2;
          if (p.moved) { const dx = q.x - p.x, dy = q.y - p.y, d = Math.hypot(dx, dy) || 1; if (d < 170) { ax += dx / d * 900; ay += dy / d * 900; } }
          q.vx = (q.vx + ax * dt) * .975; q.vy = (q.vy + ay * dt) * .975; q.x += q.vx * dt; q.y += q.vy * dt; q.a += ((q.vx * .012 + Math.sin(t * 1.3 + q.p) * .16) - q.a) * .1;
          c.strokeStyle = '#4b3a5a'; c.globalAlpha = .32; c.lineWidth = 1; c.beginPath(); c.moveTo(q.x, q.y); c.quadraticCurveTo((q.x + q.from) / 2 - 20, (q.y + h) / 2 + h * .12, q.from, h * .94); c.stroke();
          c.save(); c.translate(q.x, q.y); c.rotate(q.a); const s = q.s; c.globalAlpha = .95;
          c.fillStyle = q.c[0]; c.beginPath(); c.moveTo(0, -s); c.lineTo(s * .92, 0); c.lineTo(0, s); c.lineTo(-s * .92, 0); c.fill();
          c.fillStyle = q.c[1]; c.beginPath(); c.moveTo(0, -s); c.lineTo(s * .92, 0); c.lineTo(0, 0); c.lineTo(-s * .92, 0); c.fill();
          c.beginPath(); c.moveTo(0, s * .9); c.lineTo(s * .3, s * 1.32); c.lineTo(-s * .3, s * 1.32); c.fill();
          c.strokeStyle = '#33223f'; c.lineWidth = 1; c.beginPath(); c.moveTo(0, -s); c.lineTo(0, s); c.moveTo(-s * .92, 0); c.quadraticCurveTo(0, -s * .8, s * .92, 0); c.stroke();
          c.strokeStyle = q.c[0]; c.lineWidth = 2; c.beginPath(); c.moveTo(0, s * 1.3); for (let i = 1; i < 9; i++) c.lineTo(Math.sin(t * 5 - i * .8 + q.p) * i * .9 * k, s * 1.3 + i * 6 * k); c.stroke(); c.restore();
        }
        c.globalAlpha = .5;
        for (const [x, b, y, z] of roofs) { c.fillStyle = z > .5 ? '#f0b48f' : '#e9a0a8'; c.fillRect(x, h - y, b + 1, y); if (z > .7) c.fillRect(x + b * .3, h - y - 13 * k, b * .22, 14 * k); if (z < .25) { c.fillRect(x + b * .6, h - y - 24 * k, 2, 24 * k); c.fillRect(x + b * .6 - 7 * k, h - y - 21 * k, 14 * k, 2); } }
      };
      draw.pulse = (x, y) => kites.forEach(q => { const dx = q.x - x, dy = q.y - y, d = Math.hypot(dx, dy) || 1, f = 330 * Math.max(0, 1 - d / 700); q.vx += dx / d * f; q.vy += dy / d * f; });
      return draw;
    },
  };

  function start(canvas, place, { still = () => false, active = () => true } = {}) {
    const c = canvas.getContext('2d');
    let sharp = 1.5, slow = 0, paint, w, h, last = 0, t = 8, mx = 0, tx = 0, raf = 0, dead = false;
    const p = { x: -999, y: -999, my: 0, moved: false, in: false };
    function size() {
      const box = canvas.getBoundingClientRect(), d = Math.min(sharp, devicePixelRatio || 1);
      w = box.width; h = box.height;
      canvas.width = w * d; canvas.height = h * d;
      c.setTransform(d, 0, 0, d, 0, 0);
      paint = painters[place](w, h);
    }
    function draw(dt) {
      mx += (tx - mx) * .04;
      c.clearRect(0, 0, w, h);
      paint(c, t, dt, mx, p); p.moved = false;
      c.globalAlpha = 1;
    }
    function frame(now) {
      if (dead) return;
      raf = requestAnimationFrame(frame);
      if (document.hidden || still() || !active() || now - last < 30) return;
      const gap = now - last, dt = Math.min(.05, gap / 1000); last = now; t += dt;
      if (gap < 1000) slow = Math.max(0, slow + (gap > 60 ? 1 : -1));
      if (slow > 25 && sharp > .7) { sharp = sharp > 1 ? 1 : .7; slow = 0; size(); }
      draw(dt);
    }
    size(); draw(.016); raf = requestAnimationFrame(frame);
    const onSize = () => { if (!dead && canvas.getBoundingClientRect().width) { size(); draw(.016); } };
    const main = canvas.id === 'scene';
    const onMove = e => { tx = e.clientX / innerWidth * 2 - 1; if (main) { p.x = e.clientX; p.y = e.clientY; p.my = e.clientY / innerHeight * 2 - 1; p.moved = p.in = true; } };
    const onDown = e => { if (main && !still() && !e.target.closest('a, button, input, textarea, select, label, dialog, .panel, .talk, .bub, .chat-info')) paint.pulse?.(e.clientX, e.clientY); };
    const onOut = () => { p.in = false; };
    addEventListener('pointerdown', onDown, { passive: true }); document.addEventListener('pointerleave', onOut);
    addEventListener('resize', onSize);
    addEventListener('pointermove', onMove, { passive: true });
    return { pulse() { if (!still() && !document.hidden) paint.pulse?.(w * (.2 + Math.random() * .6), h * (.12 + Math.random() * .25)); }, stop() { dead = true; removeEventListener('pointerdown', onDown); document.removeEventListener('pointerleave', onOut); cancelAnimationFrame(raf); removeEventListener('resize', onSize); removeEventListener('pointermove', onMove); } };
  }
  window.StudyScene = { start };
})();
