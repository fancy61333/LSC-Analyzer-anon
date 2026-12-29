/* Offline cache for the deployed web build.
 *
 * A single-file copy opened from a phone's storage runs from file:// and has no
 * service worker at all - that is fine, it is already self-contained. This only
 * matters when the build is served over http(s), where it makes the page
 * installable and usable without a connection.
 */
var CACHE = 'lsc-analyzer-v1';

self.addEventListener('install', function (e) {
  self.skipWaiting();
  e.waitUntil(caches.open(CACHE).then(function (c) { return c.add('./'); })
    .catch(function () { /* start_url may not be cacheable; runtime fills it */ }));
});

self.addEventListener('activate', function (e) {
  e.waitUntil(self.clients.claim());
});

self.addEventListener('fetch', function (e) {
  if (e.request.method !== 'GET') return;
  e.respondWith(
    caches.match(e.request).then(function (hit) {
      if (hit) return hit;
      return fetch(e.request).then(function (res) {
        if (res && res.status === 200 && res.type === 'basic') {
          var copy = res.clone();
          caches.open(CACHE).then(function (c) { c.put(e.request, copy); });
        }
        return res;
      }).catch(function () { return caches.match('./'); });
    })
  );
});
