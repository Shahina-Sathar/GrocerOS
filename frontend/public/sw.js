// Bumping these names makes `activate` delete every older cache — including
// v1's, which had stored API responses as if they were static files (see
// isStatic below).
const cacheName = "groceros-pwa-v2";
const apiCacheName = "groceros-api-v2";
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
  // Only GETs can be cached; let everything else go straight to the network.
  if (request.method !== "GET") return;

  const url = new URL(request.url);

  // API first, so no other rule can catch it. Always the live server; the
  // cached copy is only for when the device is offline.
  if (url.pathname.startsWith("/api/")) {
    event.respondWith(networkFirst(request, apiCacheName));
    return;
  }

  // The page itself: network-first, so a new deploy is picked up on the next
  // load instead of the old index.html being served from cache forever.
  if (request.mode === "navigate" || url.pathname === "/" || url.pathname === "/index.html") {
    event.respondWith(networkFirst(request, cacheName, "/index.html"));
    return;
  }

  // Content-hashed build files and icons never change under the same name,
  // so the cache is always right.
  if (isStatic(url)) {
    event.respondWith(cacheFirst(request));
    return;
  }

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

async function networkFirst(request, store, offlineFallback) {
  try {
    const response = await fetch(request);
    if (response.ok) {
      const cache = await caches.open(store);
      cache.put(request, response.clone());
    }
    return response;
  } catch {
    const cached = await caches.match(request);
    if (cached) return cached;
    if (offlineFallback) {
      const shell = await caches.match(offlineFallback);
      if (shell) return shell;
    }
    return new Response(
      JSON.stringify({ detail: "You are offline. Please check your connection." }),
      { status: 503, headers: { "Content-Type": "application/json" } },
    );
  }
}

// v1 listed "/" with startsWith, and every path starts with "/". So every GET —
// /api/v1/products, /api/v1/sales, the dashboard — was treated as a static file
// and served from cache after its first load. Prefixes are for directories only.
function isStatic(url) {
  return (
    url.pathname === "/manifest.webmanifest" ||
    url.pathname.startsWith("/assets/") ||
    url.pathname.startsWith("/icons/")
  );
}
