/**
 * Storefront Worker: serves the static SPA with client-side routing.
 *
 * The SPA talks to the GrocerOS backend directly at https://api.millx.in
 * (cross-origin, allowed via CORS), so this Worker only serves static
 * assets and falls back to index.html for client-side routes.
 */
export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    // Try to serve a real static asset first.
    const asset = await env.ASSETS.fetch(request);
    if (asset.status !== 404) {
      return asset;
    }

    // SPA fallback for client-side routes.
    return env.ASSETS.fetch(new Request(url.origin + "/index.html", request));
  },
};