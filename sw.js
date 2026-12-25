/* Service worker de Carnet : met en cache la seule coquille de l'application
 * (HTML, sql.js, CSS, polices, icônes) pour un démarrage hors ligne.
 * Les requêtes WebDAV et toute autre ressource ne sont jamais interceptées. */
const CACHE = 'carnet-shell-v2';
const SHELL = [
  './',
  './index.html',
  './manifest.webmanifest',
  './vendor/sql.js/sql-wasm.js',
  './vendor/sql.js/sql-wasm-binary.js',
  './vendor/tailwind/tailwind.css',
  './vendor/fonts/fonts.css',
  './vendor/fonts/files/inter-latin-400-normal.woff2',
  './vendor/fonts/files/inter-latin-500-normal.woff2',
  './vendor/fonts/files/inter-latin-600-normal.woff2',
  './vendor/fonts/files/inter-latin-700-normal.woff2',
  './vendor/fonts/files/inter-latin-ext-400-normal.woff2',
  './vendor/fonts/files/inter-latin-ext-500-normal.woff2',
  './vendor/fonts/files/inter-latin-ext-600-normal.woff2',
  './vendor/fonts/files/inter-latin-ext-700-normal.woff2',
  './vendor/fonts/files/jetbrains-mono-latin-400-normal.woff2',
  './vendor/fonts/files/jetbrains-mono-latin-500-normal.woff2',
  './vendor/fonts/files/jetbrains-mono-latin-ext-400-normal.woff2',
  './vendor/fonts/files/jetbrains-mono-latin-ext-500-normal.woff2',
  './icons/icon.svg',
  './icons/icon-192.png',
  './icons/icon-512.png',
  './icons/icon-maskable-512.png',
];

const SHELL_URLS = new Set(SHELL.map(p => new URL(p, self.registration.scope).href));

// La copie doit être faite tout de suite : une fois la réponse rendue à la page,
// son corps peut déjà être lu et clone() lèverait « body already used ».
function cacheCopy(key, res) {
  if (!res.ok) return;
  const copy = res.clone();
  caches.open(CACHE).then(c => c.put(key, copy)).catch(() => {});
}

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k.startsWith('carnet-shell-') && k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

// Rappel affiché par le service worker (Reminders.notify, sur Android) : un clic revient à Carnet.
self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  event.waitUntil(self.clients.matchAll({ type: 'window' }).then(([page]) => {
    if (!page) return self.clients.openWindow('./#view=schedule');
    page.postMessage({ type: 'rappel', taskId: event.notification.data?.taskId || null });
    return page.focus();
  }));
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  url.hash = '';
  url.search = '';
  if (!SHELL_URLS.has(url.href)) return; // WebDAV, fichiers .sqlite… : réseau direct
  const isPage = req.mode === 'navigate' || url.pathname.endsWith('/') || url.pathname.endsWith('/index.html');
  if (isPage) {
    // Page : réseau d'abord (mises à jour immédiates), cache hors ligne.
    event.respondWith(
      fetch(req).then(res => {
        cacheCopy(url.href, res);
        return res;
      }).catch(() => caches.match(url.href).then(r => r || caches.match(new URL('./index.html', self.registration.scope).href)))
    );
  } else {
    // Ressources : cache d'abord, rafraîchies en arrière-plan.
    event.respondWith(caches.match(url.href).then(cached => {
      const network = fetch(req).then(res => {
        cacheCopy(url.href, res);
        return res;
      });
      if (cached) {
        event.waitUntil(network.catch(() => {}));
        return cached;
      }
      return network;
    }));
  }
});
