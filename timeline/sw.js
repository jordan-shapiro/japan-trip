// /timeline/ became the main app: clear this copy's cache and step aside
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x.startsWith('jp26-tl')).map(x => caches.delete(x)))).then(() => self.registration.unregister())); });
