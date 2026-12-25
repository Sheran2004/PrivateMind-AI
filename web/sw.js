const CACHE = 'privatemind-portal-v1';
const SCOPE = new URL(self.registration.scope);
const FILES = ['./', './index.html', './style.css', './app.js', './icon.svg', './manifest.webmanifest'];
const URLS = new Set(FILES.map(file => new URL(file, SCOPE).href));
self.addEventListener('install', event => {
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(FILES)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(key => key.startsWith('privatemind-portal-') && key !== CACHE).map(key => caches.delete(key)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', event => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== SCOPE.origin) return;
  if (request.mode === 'navigate' && (url.pathname === SCOPE.pathname || url.pathname === new URL('index.html', SCOPE).pathname)) {
    event.respondWith(fetch(request).catch(() => caches.open(CACHE).then(cache => cache.match(new URL('index.html', SCOPE).href))));
    return;
  }
  if (!URLS.has(url.href)) return;
  event.respondWith(caches.open(CACHE).then(cache => cache.match(request)).then(response => response || fetch(request)));
});
