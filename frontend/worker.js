/**
 * Admin app Worker (millx.in).
 *
 * Serves the static admin build, and forwards `/api/*` to the backend at
 * api.millx.in. Existing static files never reach this code — Cloudflare serves
 * them straight from the asset store. Only `/api/*`, `/health` and requests
 * that match no file arrive here.
 *
 * Why forward rather than have the app call api.millx.in directly:
 *
 * - External services already use millx.in/api/... The WhatsApp setup page
 *   tells the shop to register `https://millx.in/api/v1/whatsapp/webhook` with
 *   Meta, and Meta posts there. A purely static site at millx.in would answer
 *   those webhooks with index.html and incoming messages would stop, silently.
 * - The app keeps calling a relative `/api/v1`, same-origin, exactly as it did
 *   behind nginx on the VM. No CORS changes, and no absolute URL to lose at
 *   build time — the mistake that blanked the customer shop.
 */

const API_ORIGIN = "https://api.millx.in";

/** Request headers that describe the hop into Cloudflare, not the client. */
function forwardHeaders(request) {
  const headers = new Headers();
  for (const [name, value] of request.headers) {
    const key = name.toLowerCase();
    if (key === "host" || key.startsWith("cf-") || key.startsWith("x-forwarded-") || key === "x-real-ip") {
      continue;
    }
    headers.set(name, value);
  }
  const clientIp = request.headers.get("cf-connecting-ip");
  if (clientIp) headers.set("X-Forwarded-For", clientIp);
  headers.set("X-Forwarded-Proto", "https");
  headers.set("X-Forwarded-Host", new URL(request.url).host);
  return headers;
}

async function proxyToApi(request) {
  const url = new URL(request.url);
  const target = new URL(url.pathname + url.search, API_ORIGIN);

  const upstream = await fetch(target, {
    method: request.method,
    headers: forwardHeaders(request),
    // Streamed through untouched: Meta signs webhook bodies, so the bytes the
    // backend verifies must be exactly the bytes Meta sent.
    body: request.method === "GET" || request.method === "HEAD" ? undefined : request.body,
    redirect: "manual",
  });

  const response = new Response(upstream.body, upstream);
  // A redirect from the backend names api.millx.in. Point it back at this
  // origin, so the browser stays same-origin and keeps its Authorization
  // header (browsers drop it when a redirect crosses origins).
  const location = response.headers.get("Location");
  if (location && location.startsWith(API_ORIGIN)) {
    response.headers.set("Location", url.origin + location.slice(API_ORIGIN.length));
  }
  return response;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (url.pathname.startsWith("/api/")) {
      return proxyToApi(request);
    }

    // What the VM's nginx used to answer, kept for anything that checks it.
    if (url.pathname === "/health") {
      return Response.json({ status: "ok" });
    }

    // No file matched. A page route (/products, /sales/12) is the app's own
    // routing, so hand back the app. A missing file (/assets/old-chunk.js)
    // must be a real 404: answering it with index.html makes the browser run
    // HTML as JavaScript, which is how an open tab breaks after a deploy.
    if (isPageRoute(request, url)) {
      // "/" rather than "/index.html": the asset store redirects the latter
      // to "/", which would bounce /products to the home page.
      return env.ASSETS.fetch(new Request(new URL("/", url), request));
    }
    return new Response("Not found", { status: 404 });
  },
};

function isPageRoute(request, url) {
  if (request.headers.get("Sec-Fetch-Mode") === "navigate") return true;
  // No file extension on the last segment: a route, not a file.
  return !/\.[a-z0-9]+$/i.test(url.pathname);
}
