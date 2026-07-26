const cacheName = "groceros-pwa-v1";
const apiCacheName = "groceros-api-v1";
const appShell = [
  "/",
  "/index.html",
  "/manifest.webmanifest",
  "/icons/icon.svg",
  "/icons/icon-192.png",
  "/icons/icon-512.png",
];

// ─── Install ─────────────────────────────────────────────────────────────────
self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(cacheName).then((cache) => cache.addAll(appShell)),
  );
  self.skipWaiting();
});

// ─── Activate ─────────────────────────────────────────────────────────────────
self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((key) => key !== cacheName && key !== apiCacheName)
          .map((key) => caches.delete(key)),
      ),
    ),
  );
  self.clients.claim();
});

// ─── Fetch ────────────────────────────────────────────────────────────────────
self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);

  // Cache-first for app shell (static assets)
  if (isAppShell(url)) {
    event.respondWith(cacheFirst(request));
    return;
  }

  // Network-first for API calls (try server, fallback to cache if offline)
  if (url.pathname.startsWith("/api/")) {
    event.respondWith(networkFirst(request, apiCacheName));
    return;
  }

  // For all other requests (fonts, images, etc.), try cache first
  event.respondWith(networkFirst(request, cacheName));
});

// ─── Strategies ──────────────────────────────────────────────────────────────

async function cacheFirst(request) {
  const cached = await caches.match(request);
  if (cached) return cached;
  try {
    const response = await fetch(request);
    if (response.ok) {
      const cache = await caches.open(cacheName);
      cache.put(request, response.clone());
    }
    return response;
  } catch {
    return caches.match("/index.html");
  }
}

async function networkFirst(request, cacheName) {
  try {
    const response = await fetch(request);
    if (response.ok) {
      const cache = await caches.open(cacheName);
      cache.put(request, response.clone());
    }
    return response;
  } catch {
    const cached = await caches.match(request);
    if (cached) return cached;
    return new Response(
      JSON.stringify({ detail: "You are offline. Please check your connection." }),
      { status: 503, headers: { "Content-Type": "application/json" } },
    );
  }
}

function isAppShell(url) {
  const paths = ["/", "/index.html", "/manifest.webmanifest", "/assets/"];
  return paths.some((p) => url.pathname === p || url.pathname.startsWith(p));
}
