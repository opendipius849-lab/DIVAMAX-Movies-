// DIVAMAX service worker — adapted from pulkitpareek18/netflix `sw.js`.
// The original cached "/" so the browser could offer a PWA install prompt
// while still working offline.  DIVAMAX extends that with the static shell
// and never caches API or page responses, so movie data stays fresh.
const CACHE_NAME = 'divamax-v1';
const urlsToCache = [
  '/static/style.css',
  '/static/app.js',
  '/static/stream.css',
  '/static/icons/icon-32x32.png'
];

self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then(cache => cache.addAll(urlsToCache))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys().then(keys =>
      Promise.all(keys.filter(key => key !== CACHE_NAME).map(key => caches.delete(key)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  // Only serve same-origin static assets from the cache; everything else
  // (HTML, JSON APIs, third-party embeds) goes straight to the network.
  if (event.request.method !== 'GET' || url.origin !== self.location.origin) {
    return;
  }
  event.respondWith(
    caches.match(event.request).then(cached => cached || fetch(event.request).catch(() => cached))
  );
});
