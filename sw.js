// Japan '26 offline support.
// Pages: try the network first (so the newest push shows), fall back to the saved copy
// after 4 seconds or when offline. Fonts: saved copy first.
const CACHE = 'jp26-v1';
const CORE = ['./', './index.html', './k-eta.html', './manifest.webmanifest',
  './icons/apple-touch-icon.png', './icons/icon-192.png', './icons/icon-512.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => Promise.all(CORE.map(u => c.add(u).catch(() => {})))));
  self.skipWaiting();
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

const FONT_HOSTS = ['fonts.googleapis.com', 'fonts.gstatic.com'];

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  if (FONT_HOSTS.includes(url.hostname)) {
    e.respondWith(caches.open(CACHE).then(c => c.match(req).then(hit => hit ||
      fetch(req).then(res => { c.put(req, res.clone()); return res; }))));
    return;
  }
  if (url.origin !== location.origin) return;

  e.respondWith((async () => {
    const c = await caches.open(CACHE);
    const net = fetch(req).then(res => {
      if (res && res.ok) c.put(req, res.clone());
      return res;
    });
    // Only the main app falls back to the main app's saved copy; any other page (like /test/) uses its own copy or waits.
    const isRoot = url.pathname.replace(/index\.html$/, '') === new URL('./', self.registration.scope).pathname;
    const saved = () => c.match(req, {ignoreSearch: true})
      .then(hit => hit || (req.mode === 'navigate' && isRoot ? c.match('./index.html') : undefined));
    const timer = new Promise(r => setTimeout(r, 4000, 'slow'));
    try {
      const first = await Promise.race([net, timer]);
      if (first !== 'slow') return first;
      const hit = await saved();
      return hit || await net;
    } catch (err) {
      const hit = await saved();
      if (hit) return hit;
      throw err;
    }
  })());
});
