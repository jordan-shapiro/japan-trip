// Offline helper for the classic copy only. It never serves the main app's page.
const CACHE = 'jp26-classic-v1';
const SCOPE = new URL(self.registration.scope).pathname;
self.addEventListener('install', e => {
  // keep a copy of the page from the first visit, so airplane mode works before a second load
  e.waitUntil(caches.open(CACHE).then(c => fetch(SCOPE, {cache: 'no-cache', credentials: 'same-origin'}).then(r => r.ok ? c.put(SCOPE, r) : null)).catch(() => {}));
  self.skipWaiting();
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k.startsWith('jp26-classic') && k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
async function netFirst(req, page) {
  const c = await caches.open(CACHE);
  try {
    const res = await fetch(req.url, {cache: 'no-cache', credentials: 'same-origin'});
    if (res && res.ok) c.put(page ? new URL(req.url).pathname : req, res.clone());
    return res;
  } catch (err) {
    const hit = await c.match(req, {ignoreSearch: true}) || (page && (await c.match(new URL(req.url).pathname) || await c.match(SCOPE) || await c.match(SCOPE + 'index.html')));
    if (hit) return hit;
    throw err;
  }
}
async function cacheFirst(req) {
  const c = await caches.open(CACHE), hit = await c.match(req);
  if (hit) return hit;
  const res = await fetch(req);
  if (res && (res.ok || res.type === 'opaque')) c.put(req, res.clone());
  return res;
}
self.addEventListener('fetch', e => {
  const req = e.request; if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin === location.origin) {
    if (req.mode === 'navigate') { if (url.pathname.startsWith(SCOPE)) e.respondWith(netFirst(req, true)); return; }
    if (/\/hungry\/data\.json$/.test(url.pathname)) e.respondWith(netFirst(req, false));
    return;
  }
  if (/(^|\.)fonts\.googleapis\.com$|(^|\.)fonts\.gstatic\.com$|(^|\.)cdnjs\.cloudflare\.com$/.test(url.hostname)) e.respondWith(cacheFirst(req));
});
