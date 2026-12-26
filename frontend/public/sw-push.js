/* Service Worker Web Push handler — carinhos efêmeros (zero banco no Supabase).
 * O último carinho fica salvo apenas localmente em cache próprio (`entre-nos-last-note`),
 * que é automaticamente apagado pelo `sw-purge.js` no logout ou exclusão de conta.
 */
var LAST_NOTE_CACHE_NAME = 'entre-nos-last-note';
var LAST_NOTE_REQUEST_PATH = '/__local/last-note';

function saveLocalAffectionNote(note) {
  if (!note || typeof note.text !== 'string' || typeof note.from !== 'string') {
    return Promise.resolve();
  }
  var safeNote = {
    from: note.from.slice(0, 30),
    text: note.text.slice(0, 140),
    sent_at_utc:
      typeof note.sent_at_utc === 'string'
        ? note.sent_at_utc
        : new Date().toISOString(),
  };

  return caches
    .open(LAST_NOTE_CACHE_NAME)
    .then(function (cache) {
      return cache.put(
        new Request(LAST_NOTE_REQUEST_PATH),
        new Response(JSON.stringify(safeNote), {
          headers: { 'Content-Type': 'application/json; charset=utf-8' },
        }),
      );
    })
    .then(function () {
      return self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    })
    .then(function (windowClients) {
      windowClients.forEach(function (client) {
        client.postMessage({ type: 'LAST_NOTE_UPDATED' });
      });
    })
    .catch(function () {
      // Falha silenciosa em ambientes com storage restrito.
    });
}

self.addEventListener('push', function (event) {
  var payload = {};
  if (event.data) {
    try {
      payload = event.data.json();
    } catch (err) {
      payload = { title: 'Entre Nós', body: String(event.data.text() || '') };
    }
  }

  var title =
    typeof payload.title === 'string' && payload.title.trim()
      ? payload.title.trim().slice(0, 60)
      : 'Entre Nós';
  var body =
    typeof payload.body === 'string' && payload.body.trim()
      ? payload.body.trim().slice(0, 180)
      : 'Você recebeu um carinho no Entre Nós.';
  var targetUrl =
    typeof payload.url === 'string' && payload.url.charAt(0) === '/'
      ? payload.url
      : '/';

  var notifyPromise = saveLocalAffectionNote(payload.note).then(function () {
    return self.registration.showNotification(title, {
      body: body,
      icon: '/icons/icon-192.png',
      badge: '/icons/icon-192.png',
      tag: 'entre-nos-affection',
      renotify: true,
      data: { url: targetUrl },
    });
  });

  if (typeof event.waitUntil === 'function') {
    event.waitUntil(notifyPromise);
  }
});

self.addEventListener('notificationclick', function (event) {
  event.notification.close();
  var targetUrl =
    event.notification.data &&
    typeof event.notification.data.url === 'string' &&
    event.notification.data.url.charAt(0) === '/'
      ? event.notification.data.url
      : '/';

  var openPromise = self.clients
    .matchAll({ type: 'window', includeUncontrolled: true })
    .then(function (windowClients) {
      for (var i = 0; i < windowClients.length; i += 1) {
        var client = windowClients[i];
        if (typeof client.focus === 'function') {
          client.postMessage({ type: 'LAST_NOTE_UPDATED' });
          return client.focus();
        }
      }
      if (self.clients.openWindow) {
        return self.clients.openWindow(targetUrl);
      }
      return undefined;
    });

  if (typeof event.waitUntil === 'function') {
    event.waitUntil(openPromise);
  }
});
