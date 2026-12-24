(() => {
  const agent = navigator.userAgent;
  const device = /android/i.test(agent) ? 'android' : /iphone|ipad|ipod/i.test(agent) || (/mac/i.test(agent) && navigator.maxTouchPoints > 1) ? 'ios' : 'desktop';
  const inApp = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
  root.dataset.device = device;
  root.classList.toggle('in-app', inApp);

  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js', { scope: '/' }).catch(() => {});

  let offer = null;
  const buttons = $$('[data-install]'), show = () => buttons.forEach(b => { b.hidden = !offer; });
  addEventListener('beforeinstallprompt', e => { e.preventDefault(); offer = e; show(); });
  addEventListener('appinstalled', () => { offer = null; show(); showToast('StudyBuddy is installed. Look for it with your other apps.', 'success'); });
  buttons.forEach(b => { b.onclick = async () => { if (!offer) return; const now = offer; offer = null; await now.prompt(); await now.userChoice; show(); }; });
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
