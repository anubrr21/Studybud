const KEEP = 'studybuddy-files-1', SHARED = 'studybuddy-shared', OFFLINE = '/offline/';

self.addEventListener('install', e => {
  e.waitUntil(caches.open(KEEP).then(c => c.addAll([OFFLINE])).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    for (const name of await caches.keys()) if (name.startsWith('studybuddy-') && name !== KEEP && name !== SHARED) await caches.delete(name);
    await self.registration.navigationPreload?.enable();
    await self.clients.claim();
  })());
});

async function page(e) {
  try { return (await e.preloadResponse) || await fetch(e.request); }
  catch { return (await caches.match(OFFLINE)) || Response.error(); }
}

async function file(request) {
  try {
    const fresh = await fetch(request);
    if (fresh.status === 200) { const copy = fresh.clone(); caches.open(KEEP).then(c => c.put(request, copy)).catch(() => {}); }
    return fresh;
  } catch { return (await caches.match(request)) || Response.error(); }
}

async function receive(request) {
  const form = await request.formData(), files = form.getAll('files').filter(f => f.size);
  await caches.delete(SHARED);
  const box = await caches.open(SHARED);
  await Promise.all(files.map((f, i) => box.put(`/shared/${i}`, new Response(f, { headers: { 'content-type': f.type || 'application/octet-stream', 'x-name': encodeURIComponent(f.name) } }))));
  const text = [form.get('title'), form.get('text'), form.get('url')].filter((t, i, all) => t && all.indexOf(t) === i).join('\n');
  if (text) await box.put('/shared/text', new Response(text));
  return Response.redirect('/chats/?shared=1', 303);
}

self.addEventListener('fetch', e => {
  const { request } = e, url = new URL(request.url);
  if (url.origin !== location.origin) return;
  if (request.method === 'POST' && url.pathname === '/share/') return e.respondWith(receive(request));
  if (request.method !== 'GET') return;
  if (request.mode === 'navigate') { if (!url.pathname.startsWith('/chat-file/')) e.respondWith(page(e)); return; }
  if (url.pathname.startsWith('/static/') && !request.headers.has('range')) e.respondWith(file(request));
});
