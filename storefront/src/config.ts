export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) || "/api/v1";

export const STORE_SLUG: string =
  (import.meta.env.VITE_STORE_SLUG as string | undefined) || "greenland";

export const CART_STORAGE_KEY = "groceros.storefront.cart";