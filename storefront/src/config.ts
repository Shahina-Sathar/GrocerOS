/** Where the API lives. The right answer depends on who is serving this app.
 *
 * - **Dev**: relative. `vite.config.ts` proxies `/api` to localhost:8000.
 * - **Cloudflare Worker** (cart.greenland.millx.in, the live shop): the worker
 *   serves static assets only, so it must be the absolute API host. A relative
 *   path there does not 404 — `not_found_handling: "single-page-application"`
 *   returns index.html with HTTP 200, axios hands the HTML string back as data,
 *   and the first `.find()` on it blanks the whole app. That is exactly how this
 *   default came to be hardcoded: it used to live only in a build-time env var
 *   that no machine but one had set, and a rebuild silently dropped it.
 * - **Docker image** (`Dockerfile.prod`): its own nginx proxies `/api/`, so
 *   either value works; it gets the absolute one too.
 *
 * `VITE_API_BASE_URL` still overrides, for anyone self-hosting. The URL is
 * public — it is in every network request the shop makes — so it is not a secret
 * and belongs in the repo rather than in an untracked `.env.production`.
 */
export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ||
  (import.meta.env.PROD ? "https://api.millx.in/api/v1" : "/api/v1");

export const STORE_SLUG: string =
  (import.meta.env.VITE_STORE_SLUG as string | undefined) || "greenland";

export const CART_STORAGE_KEY = "groceros.storefront.cart";