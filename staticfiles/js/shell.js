(() => {
  const agent = navigator.userAgent;
  const device = /android/i.test(agent) ? 'android' : /iphone|ipad|ipod/i.test(agent) || (/mac/i.test(agent) && navigator.maxTouchPoints > 1) ? 'ios' : 'desktop';
  const inApp = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
  root.dataset.device = device;
  root.classList.toggle('in-app', inApp);

  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js', { scope: '/' }).catch(() => {});

  const LATER = 'sb-install-later';
  let offer = null, sheet = null, asked = false;
  const shut = later => {
    if (later) store.set(LATER, Date.now() + 86400000);
    root.classList.remove('asking-install'); sheet?.remove(); sheet = null;
  };
  const install = async () => {
    if (!offer) return;
    const now = offer; offer = null; shut(); show();
    try { await now.prompt(); if ((await now.userChoice).outcome !== 'accepted') shut(true); }
    catch { location.href = '/app/'; }
  };
  const invite = async () => {
    if (asked || sheet || inApp || store.get(LATER) > Date.now() || /^\/(app|chat|focus|login|register|verify-email|password-reset[a-z-]*|reset)\//.test(location.pathname) || (!offer && device === 'desktop')) return;
    if (!offer && (await navigator.getInstalledRelatedApps?.().catch(() => []))?.length) return;
    asked = true;
    const steps = device === 'ios'
      ? `<ol><li>Tap the <b>Share</b> button in your browser.</li><li>Choose <b>Add to Home Screen</b>.</li><li>Tap <b>Add</b>.</li></ol>`
      : `<ol><li>Open the <b>⋮</b> menu in your browser.</li><li>Choose <b>Add to Home screen</b> or <b>Install app</b>.</li></ol>`;
    sheet = document.createElement('section');
    sheet.className = 'install-sheet'; sheet.setAttribute('role', 'dialog'); sheet.setAttribute('aria-labelledby', 'installTitle');
    sheet.innerHTML = `<img src="/static/images/app/icon-192.png" width="76" height="76" alt=""><div><h2 id="installTitle">Get the StudyBuddy app</h2><p>Full screen, one tap away, with a nudge when a friend messages you.</p></div>${offer ? '' : steps}<div class="install-row"><button class="btn btn--quiet" data-later>${offer ? 'Not now' : 'Got it'}</button>${offer ? '<button class="btn btn--main" data-install-now>Install</button>' : ''}</div>`;
    root.classList.add('asking-install'); document.body.append(sheet);
    $('[data-later]', sheet).onclick = () => shut(true);
    const go = $('[data-install-now]', sheet); if (go) go.onclick = install;
  };
  addEventListener('keydown', e => { if (e.key === 'Escape' && sheet) shut(true); });
  const settle = $('#arrival') ? 4200 : 1500;
  if (device !== 'desktop') setTimeout(invite, settle + (device === 'ios' ? 0 : 4000));
  const buttons = $$('[data-install]'), show = () => buttons.forEach(b => { b.hidden = !offer; });
  addEventListener('beforeinstallprompt', e => { e.preventDefault(); offer = e; show(); if (sheet) { shut(); asked = false; } setTimeout(invite, Math.max(0, settle - performance.now())); });
  addEventListener('appinstalled', () => { offer = null; shut(); show(); showToast('StudyBuddy is installed. Look for it with your other apps.', 'success'); });
  buttons.forEach(b => { b.onclick = install; });
  $$('[data-installed]').forEach(el => { el.hidden = !inApp; });
  const mine = $(`.get-steps[data-device="${device}"]`); if (mine) { mine.classList.add('mine'); $('.get-app').after(mine); }

  const tint = $('meta[name=theme-color]'), paint = () => { tint.content = getComputedStyle(root).getPropertyValue('--bg').trim(); };
  paint(); new MutationObserver(paint).observe(root, { attributeFilter: ['data-place'] });

  addEventListener('offline', () => showToast("You're offline. New messages and changes need the internet.", 'warning'));
  if (!$('#inbox')) addEventListener('online', () => showToast('Back online', 'success'));

  const back = $('[data-back]');
  if (back && !$('#inbox') && inApp && device !== 'android' && history.length > 1 && !$('.rail a[aria-current]')?.matches(`[href="${location.pathname}"]`) && location.pathname !== '/') {
    back.hidden = false; back.onclick = () => history.back();
  }

  const unread = $('#navUnread');
  if (unread && navigator.setAppBadge) {
    const badge = () => { const n = parseInt(unread.textContent) || 0; (n && !unread.hidden ? navigator.setAppBadge(n) : navigator.clearAppBadge()).catch(() => {}); };
    new MutationObserver(badge).observe(unread, { attributes: true, childList: true });
  } else if (!signedIn) navigator.clearAppBadge?.().catch(() => {});

  if (window.CloseWatcher && matchMedia('(pointer: coarse)').matches) {
    const backCloses = (el, isOpen, close) => {
      let watcher = null;
      new MutationObserver(() => {
        if (isOpen() && !watcher) { watcher = new CloseWatcher(); watcher.onclose = () => { watcher = null; if (isOpen()) close(); }; }
        else if (!isOpen() && watcher) { const old = watcher; watcher = null; old.destroy(); }
      }).observe(el, { attributeFilter: ['class', 'hidden'] });
    };
    $$('.pop').forEach(p => backCloses(p, () => p.classList.contains('open'), () => { p.classList.remove('open'); $('[data-pop]', p).setAttribute('aria-expanded', 'false'); }));
    const info = $('#info'); if (info) backCloses(info, () => !info.hidden, () => $('[data-shut]', info)?.click());
  }
})();
