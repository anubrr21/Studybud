const LIB = 'https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.5.0', MODEL = 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task';
const { buddy } = JSON.parse($('#mirrorData').textContent), face = $('#twinFace'), stage = $('#looking'), line = $('#lookLine'), cam = $('#cam'), button = $('#look');
let finder, stream, timer, ac, mood = '', t = null;
const wear = m => { if (m !== mood) { mood = m; Buddy.draw(face, { ...buddy, m, f: ['shades', 'patch', 'bandit'].includes(buddy.f) ? '' : buddy.f }); } };
wear('calm');
const fresh = () => ({ began: Date.now(), last: Date.now(), here: 0, total: 0, drift: 0, sleep: 0, awaySince: 0, shutSince: 0, shut: [], yawns: [], yawning: false, quiet: 0, yaw: 0, tilt: 0, zero: null });
function nudge(kind) {
  const now = Date.now(); if (now < t.quiet) return; t.quiet = now + 45000; t[kind === 'drift' ? 'drift' : 'sleep']++;
  line.textContent = kind === 'drift' ? 'Hey, come back to me.' : 'You look sleepy. Stand up, drink some water, stretch.'; stage.dataset.state = kind; Buddy.act(face, kind === 'drift' ? 'wiggle' : 'spin'); navigator.vibrate?.(120);
  if ($('#chirp').checked) { const o = ac.createOscillator(), g = ac.createGain(), at = ac.currentTime; o.frequency.setValueAtTime(520, at); o.frequency.exponentialRampToValueAtTime(880, at + .16); g.gain.setValueAtTime(.0001, at); g.gain.exponentialRampToValueAtTime(.12, at + .03); g.gain.exponentialRampToValueAtTime(.0001, at + .5); o.connect(g).connect(ac.destination); o.start(at); o.stop(at + .55); }
}
function read() {
  if (!finder || cam.readyState < 2) return; const now = Date.now(), span = Math.min(2000, now - t.last); t.last = now; let r; try { r = finder.detectForVideo(cam, performance.now()); } catch { return; }
  const shape = Object.fromEntries((r.faceBlendshapes?.[0]?.categories || []).map(c => [c.categoryName, c.score])), m = r.facialTransformationMatrixes?.[0]?.data, seen = !!m;
  let yaw = 0, tilt = 0; if (seen) { yaw = Math.atan2(m[8], m[10]) * 57.3; tilt = Math.asin(Math.max(-1, Math.min(1, -m[9]))) * 57.3; if (!t.zero) t.zero = { yaw, tilt, n: 1 }; else if (t.zero.n < 20) { const n = ++t.zero.n; t.zero.yaw += (yaw - t.zero.yaw) / n; t.zero.tilt += (tilt - t.zero.tilt) / n; } yaw -= t.zero.yaw; tilt -= t.zero.tilt; }
  const down = Math.abs(tilt) > 14 || (shape.eyeLookDownLeft || 0) > .55, shut = seen && !down && Math.min(shape.eyeBlinkLeft || 0, shape.eyeBlinkRight || 0) > .55, away = !seen || Math.abs(yaw) > 38;
  t.total += span; if (!away) t.here += span; t.awaySince = away ? t.awaySince || now : 0; t.shutSince = shut ? t.shutSince || now : 0;
  t.shut.push([now, shut]); while (t.shut[0][0] < now - 60000) t.shut.shift(); const yawn = (shape.jawOpen || 0) > .6; if (yawn && !t.yawning) t.yawns.push(now); t.yawning = yawn; t.yawns = t.yawns.filter(v => v > now - 300000);
  if (t.awaySince && now - t.awaySince > 14000) { nudge('drift'); t.awaySince = now; }
  else if ((t.shutSince && now - t.shutSince > 2600) || (now - t.began > 60000 && t.shut.filter(v => v[1]).length / t.shut.length > .35) || t.yawns.length >= 3) { nudge('sleep'); t.shutSince = 0; t.yawns = []; t.shut = [[now, false]]; }
  if (now > t.quiet - 39000 || !t.quiet) { stage.dataset.state = away ? 'away' : 'on'; line.textContent = !seen ? 'Where did you go?' : away ? 'What’s over there?' : down ? 'Reading. Good.' : 'I’m right here with you.'; }
  wear(!seen ? 'sleepy' : shut ? 'asleep' : (shape.mouthSmileLeft || 0) > .45 ? 'happy' : 'calm');
  const eyes = $$('.bd-pupil', face), all = $('.bd-all', face); eyes.forEach(e => { e.style.transform = `translate(${Math.max(-4, Math.min(4, yaw / 9))}px, ${down ? 3 : 0}px)`; }); if (all && !isStill()) { all.style.transformOrigin = '60px 128px'; all.style.transform = `skewX(${Math.max(-9, Math.min(9, -yaw / 4))}deg) scaleY(${down ? .95 : 1})`; }
  $('#tHere').textContent = `${Math.round(t.here / Math.max(1, t.total) * 100)}%`; $('#tDrift').textContent = t.drift; $('#tSleep').textContent = t.sleep;
}
function stop(say) { clearInterval(timer); timer = 0; stream?.getTracks().forEach(v => v.stop()); stream = null; cam.srcObject = null; Lab.awake(false); stage.dataset.state = 'off'; $('span', button).textContent = 'Start the mirror'; line.textContent = say || 'Camera off.'; wear('happy'); }
button.onclick = async () => {
  if (timer) return stop(`Camera off. You were with me ${$('#tHere').textContent} of the time.`); button.disabled = true;
  try {
    if (!navigator.mediaDevices?.getUserMedia) throw { why: 'This browser can’t use the camera.' }; ac ||= new AudioContext(); ac.resume();
    try { stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user', width: { ideal: 480 }, height: { ideal: 360 }, frameRate: { ideal: 12 } } }); } catch { throw { why: 'Allow the camera for StudyBuddy, then try again.' }; }
    cam.srcObject = stream; await cam.play(); if (!finder) { line.textContent = 'Getting your mirror ready. The first time takes a moment.'; const v = await import(`${LIB}/vision_bundle.mjs`), files = await v.FilesetResolver.forVisionTasks(`${LIB}/wasm`); finder = await v.FaceLandmarker.createFromOptions(files, { baseOptions: { modelAssetPath: MODEL }, runningMode: 'VIDEO', numFaces: 1, outputFaceBlendshapes: true, outputFacialTransformationMatrixes: true }); }
    t = fresh(); timer = setInterval(read, 250); Lab.awake(true); $('#tally').hidden = false; $('span', button).textContent = 'Stop the mirror'; stage.dataset.state = 'on'; line.textContent = 'I’m right here with you.'; const f = Focus.get(); if (f && !f.ends && f.phase === 'work') Focus.set({ ...f, ends: Date.now() + f.left * 1000 }); stream.getVideoTracks()[0].onended = () => stop('The camera was turned off.');
  } catch (e) { stop(e.why || 'The mirror could not load. Check your connection and try again.'); } button.disabled = false;
};
document.addEventListener('focus-tick', e => { const f = e.detail; $('#lookClock').textContent = f?.ends ? Focus.clock(Focus.left(f)) : ''; });
addEventListener('pagehide', () => { if (timer) stop(); });
