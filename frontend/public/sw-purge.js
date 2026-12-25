self.addEventListener('message', function (event) {
  if (!event.data || event.data.type !== 'PURGE_USER_CACHE') {
    return;
  }

  var purgePromise = caches
    .keys()
    .then(function (cacheNames) {
      return Promise.all(
        cacheNames
          .filter(function (name) {
            return name.indexOf('workbox-precache') !== 0;
          })
          .map(function (name) {
            return caches.delete(name);
          }),
      );
    })
    .then(function () {
      if (event.ports && event.ports[0]) {
        event.ports[0].postMessage({ ok: true });
      }
    })
    .catch(function () {
      if (event.ports && event.ports[0]) {
        event.ports[0].postMessage({ ok: false });
      }
    });

  if (typeof event.waitUntil === 'function') {
    event.waitUntil(purgePromise);
  }
});
