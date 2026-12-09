const cachePrefix = 'little-learning-club-playroom-';
const cacheName = cachePrefix + '__CLUB_REVISION__';
const scope = self.registration.scope;
const offlineUrl = new URL('api/offline', scope).href;
const viewPrefix = new URL('api/view/', scope).href;
const shellFiles = [
  './',
  'browser.js',
  'trace.js',
  'music.js',
  'style.css',
  'manifest.webmanifest',
  'icon.png'
];

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    // Python supplies the same rendered views online and offline.
    const snapshot = await fetch(offlineUrl, {cache: 'reload'});
    if (!snapshot.ok) throw new Error(`Offline snapshot failed (${snapshot.status})`);
    const {audio} = await snapshot.clone().json();
    const cache = await caches.open(cacheName);
    const resources = [...shellFiles, ...audio].map(file => (
      new Request(new URL(file, scope), {cache: 'reload'})
    ));
    await cache.addAll(resources);
    await cache.put(offlineUrl, snapshot);
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys
      .filter(key => key.startsWith(cachePrefix) && key !== cacheName)
      .map(key => caches.delete(key)));
    await self.clients.claim();
  })());
});

let snapshotViews;

async function loadView(request, path) {
  // Keep menus, answers, and audio from the same release while a tab is open.
  snapshotViews ??= caches.match(offlineUrl, {cacheName}).then(async snapshot => (
    snapshot ? (await snapshot.json()).views : null
  ));
  const views = await snapshotViews;
  if (!views) return fetch(request);
  const exists = Object.hasOwn(views, path);
  const view = exists ? views[path] : {error: 'Unknown view'};
  return new Response(JSON.stringify(view), {
    status: exists ? 200 : 404,
    headers: {'Content-Type': 'application/json; charset=utf-8'}
  });
}

self.addEventListener('fetch', event => {
  const {request} = event;
  if (request.method !== 'GET' || !request.url.startsWith(scope)) return;

  if (request.url.startsWith(viewPrefix)) {
    event.respondWith(loadView(request, request.url.slice(viewPrefix.length)));
    return;
  }

  const url = new URL(request.url);
  if (request.mode === 'navigate') {
    url.search = '';
    if (url.href === new URL('index.html', scope).href) url.href = scope;
  }
  event.respondWith((async () => {
    const cache = await caches.open(cacheName);
    return (await cache.match(url.href)) ?? fetch(request);
  })());
});
