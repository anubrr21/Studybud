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
  const touring = () => document.body.dataset.tour === 'new' || !!store.get('sb-tour')?.on || root.classList.contains('helping');
  const invite = async () => {
    if (touring() || asked || sheet || inApp || store.get(LATER) > Date.now() || /^\/(app|chat|focus|login|register|verify-email|password-reset[a-z-]*|reset)\//.test(location.pathname) || (!offer && device === 'desktop')) return;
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
  const PUSH_LATER = 'sb-push-later';
  const card = (title, text, extra, no, yes, act) => {
    shut(); sheet = document.createElement('section');
    sheet.className = 'install-sheet'; sheet.setAttribute('role', 'dialog'); sheet.setAttribute('aria-labelledby', 'pushTitle');
    sheet.innerHTML = `<img src="/static/images/app/icon-192.png" width="76" height="76" alt=""><div><h2 id="pushTitle">${title}</h2><p>${text}</p></div>${extra}<div class="install-row"><button class="btn btn--quiet" data-later>${no}</button>${yes ? `<button class="btn btn--main" data-yes>${yes}</button>` : ''}</div>`;
    root.classList.add('asking-install'); document.body.append(sheet);
    $('[data-later]', sheet).onclick = () => { store.set(PUSH_LATER, Date.now() + 86400000); shut(); };
    const go = $('[data-yes]', sheet); if (go) go.onclick = () => { shut(); act(); };
  };
  window.linkDevice = OneSignal => {
    const sub = OneSignal.User.PushSubscription, tag = () => `${document.body.dataset.user}:${sub.id}`;
    let busy = false;
    const renew = async () => {
      const worker = await navigator.serviceWorker.getRegistration('/push/');
      await (await worker?.pushManager.getSubscription())?.unsubscribe();
      await sub.optOut(); await sub.optIn();
    };
    const tell = async () => {
      if (busy || !sub.optedIn || !sub.id || !sub.token) return;
      const last = store.get('sb-device'); if (last?.tag === tag() && Date.now() - last.at < 600000) return;
      busy = true;
      try {
        const d = await post('/api/push/on/', { device: sub.id });
        if (d.renew) await renew(); else store.set('sb-device', { tag: tag(), at: Date.now() });
      } catch { } finally { busy = false; }
    };
    window.repairDevice = async () => {
      store.set('sb-device', null); await renew(); await new Promise(r => setTimeout(r, 2500)); await tell();
    };
    sub.addEventListener('change', () => setTimeout(tell, 300)); tell();
    setTimeout(async () => {
      if (sub.optedIn) { if (!sub.id || !sub.token) await sub.optIn().catch(() => {}); return tell(); }
      if (touring() || !inApp || sheet || store.get('sb-push-off') || store.get(PUSH_LATER) > Date.now() || !('Notification' in window) || /^\/(chat|notifications\/settings)\//.test(location.pathname)) return;
      if (Notification.permission === 'denied') card('Your notifications are blocked', 'You are missing messages from friends.', `<ol>${device === 'ios' ? '<li>Open <b>Settings</b>, then <b>Notifications</b>.</li><li>Choose <b>StudyBuddy</b>.</li>' : '<li>Hold the StudyBuddy icon and tap <b>App info</b>.</li><li>Tap <b>Notifications</b>.</li>'}<li>Turn them on, then open the app again.</li></ol>`, 'Got it');
      else card('Don’t miss a message', 'Hear from friends, rooms and your study plan, even when the app is closed.', '', 'Not now', 'Turn on', () => sub.optIn().catch(() => {}));
    }, 5000);
  };
  if (!signedIn) store.set('sb-device', null);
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
