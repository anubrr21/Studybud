(() => {
  const maker = $('#maker'), boxes = $('#boxes'), img = $('#shot'), line = $('#makerLine'), MAX = 1700; let words = [], canvas, tool = 'tap', editing = null, run = 0, worker;
  const load = src => new Promise((ok, no) => { const s = Object.assign(document.createElement('script'), { src, integrity: 'sha384-2BQ3U3OdKOb0Uczxqr41I9UvZkzr4V9Hv8uSzMMZAlmhsFClvdZX5wi5fDCzG+tM', crossOrigin: 'anonymous', onload: ok, onerror: no }); document.head.append(s); });
  $('#add').onclick = () => $('#photo').click();
  $('#photo').onchange = async e => {
    const file = e.target.files[0]; e.target.value = ''; if (!file) return; const mine = ++run; words = []; paint(); const url = URL.createObjectURL(file);
    try { const pic = new Image(); pic.src = url; await pic.decode(); const k = Math.min(1, MAX / Math.max(pic.naturalWidth, pic.naturalHeight)); canvas = Object.assign(document.createElement('canvas'), { width: Math.round(pic.naturalWidth * k), height: Math.round(pic.naturalHeight * k) }); canvas.getContext('2d', { willReadFrequently: true }).drawImage(pic, 0, 0, canvas.width, canvas.height); }
    catch { return showToast('That photo could not be opened. Try a JPG or PNG.', 'error'); } finally { URL.revokeObjectURL(url); }
    img.src = canvas.toDataURL('image/jpeg', .85); maker.showModal(); line.textContent = 'Getting ready to read your page…';
    try {
      if (!window.Tesseract) await load('https://cdn.jsdelivr.net/npm/tesseract.js@7.0.0/dist/tesseract.min.js');
      worker ||= await Tesseract.createWorker('eng', 1, { workerPath: 'https://cdn.jsdelivr.net/npm/tesseract.js@7.0.0/dist/worker.min.js', logger: m => { if (m.status === 'recognizing text' && run === mine) line.textContent = `Reading your page, ${Math.round(m.progress * 100)}%`; } });
      const { data } = await worker.recognize(canvas, {}, { blocks: true }); if (run !== mine || !maker.open) return;
      const found = (data.blocks || []).flatMap(b => b.paragraphs).flatMap(p => p.lines).flatMap(l => l.words).filter(w => w.confidence > 55 && /[\p{L}\p{N}]/u.test(w.text));
      words = words.concat(found.slice(0, 560).map(w => { const { x0, y0, x1, y1 } = w.bbox, p = Math.max(2, (y1 - y0) * .12); return make(w.text.replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}%)]+$/gu, ''), (x0 - p) / canvas.width, (y0 - p) / canvas.height, (x1 - x0 + 2 * p) / canvas.width, (y1 - y0 + 2 * p) / canvas.height); }));
      line.textContent = found.length > 4 ? `Found ${found.length} words. Tap any that are wrong. Nothing leaves your device until you save.` : 'This looks like handwriting. Choose “Drag to add a word”, then drag over each word you want to hide.'; if (found.length <= 4) pick('draw');
    } catch { if (run === mine) { line.textContent = 'The page reader could not load. You can still drag over the words you want to hide.'; pick('draw'); } }
    paint();
  };
  function make(t, x, y, w, h) {
    x = Math.max(0, x); y = Math.max(0, y); w = Math.min(1 - x, w); h = Math.min(1 - y, h); const W = canvas.width, H = canvas.height, X = Math.round(x * W), Y = Math.round(y * H), BW = Math.max(2, Math.round(w * W)), BH = Math.max(2, Math.round(h * H));
    const px = canvas.getContext('2d').getImageData(Math.min(X, W - 2), Math.min(Y, H - 2), Math.min(BW, W - X || 2), Math.min(BH, H - Y || 2)).data, all = []; for (let i = 0; i < px.length; i += 4 * Math.max(1, Math.floor(px.length / 4000))) all.push([px[i], px[i + 1], px[i + 2]]);
    all.sort((a, b) => a[0] + a[1] + a[2] - b[0] - b[1] - b[2]); const lum = all.map(c => c[0] + c[1] + c[2]), mid = (lum[0] + lum.at(-1)) / 2, light = lum.filter(v => v > mid).length >= lum.length / 2, c = all[Math.floor(all.length * (light ? .7 : .3))];
    return { t, b: [x, y, w, h], c: '#' + c.map(v => v.toString(16).padStart(2, '0')).join('') };
  }
  function paint() { boxes.innerHTML = words.map((w, i) => `<button type="button" data-w="${i}" style="left:${w.b[0] * 100}%;top:${w.b[1] * 100}%;width:${w.b[2] * 100}%;height:${w.b[3] * 100}%" aria-label="${escapeHtml(w.t)}"></button>`).join(''); }
  function pick(t) { tool = t; $('#toolTap').classList.toggle('active', t === 'tap'); $('#toolDraw').classList.toggle('active', t === 'draw'); $('#toolTap').setAttribute('aria-pressed', t === 'tap'); $('#toolDraw').setAttribute('aria-pressed', t === 'draw'); $('#paper').classList.toggle('drawing', t === 'draw'); }
  $('#toolTap').onclick = () => pick('tap'); $('#toolDraw').onclick = () => pick('draw'); $('#wipe').onclick = () => { words = []; paint(); };
  const ask = i => { editing = i; $('#wordText').value = words[i].t; $('#wordEdit').showModal(); $('#wordText').focus(); };
  boxes.onclick = e => { const b = e.target.closest('[data-w]'); if (b && tool === 'tap') ask(+b.dataset.w); };
  $('#wordForm').onsubmit = e => { e.preventDefault(); const v = $('#wordText').value.trim(); if (/[\p{L}\p{N}]/u.test(v)) words[editing].t = v; else words.splice(editing, 1); $('#wordEdit').close(); };
  $('#wordDrop').onclick = () => { words.splice(editing, 1); $('#wordEdit').close(); }; $('#wordEdit').addEventListener('close', () => { words = words.filter(w => w.t); paint(); });
  let from, ghost; const spot = e => { const r = boxes.getBoundingClientRect(); return [Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)), Math.max(0, Math.min(1, (e.clientY - r.top) / r.height))]; };
  boxes.onpointerdown = e => { if (tool !== 'draw') return; e.preventDefault(); boxes.setPointerCapture(e.pointerId); from = spot(e); ghost = Object.assign(document.createElement('i'), { className: 'drag-box' }); boxes.append(ghost); };
  boxes.onpointermove = e => { if (!from) return; const p = spot(e), b = [Math.min(from[0], p[0]), Math.min(from[1], p[1]), Math.abs(p[0] - from[0]), Math.abs(p[1] - from[1])]; ghost.box = b; ghost.style.cssText = `left:${b[0] * 100}%;top:${b[1] * 100}%;width:${b[2] * 100}%;height:${b[3] * 100}%`; };
  boxes.onpointerup = boxes.onpointercancel = e => { if (!from) return; from = null; const b = ghost.box; ghost.remove(); if (e.type === 'pointercancel' || !b || b[2] < .012 || b[3] < .008) return; words.push(make('', ...b)); ask(words.length - 1); };
  $('#makerForm').onsubmit = async e => {
    e.preventDefault(); if (words.length < 3) return showToast('Mark at least three words to hide.', 'warning'); const b = $('#save'); b.disabled = true;
    try { const blob = await new Promise(r => canvas.toBlob(r, 'image/jpeg', .8)), f = new FormData(e.target); f.append('photo', blob, 'page.jpg'); f.append('words', JSON.stringify(words)); const r = await fetch('/vanishing/new/', { method: 'POST', body: f, headers: { 'X-CSRFToken': csrf() } }), d = await r.json().catch(() => ({})); if (!r.ok) throw Object.assign(new Error(), { why: d.error }); location.href = d.url; }
    catch (x) { b.disabled = false; showToast(x.why || 'That page was not saved. Try again.', 'error'); }
  };
  maker.addEventListener('close', () => { run++; });
})();
