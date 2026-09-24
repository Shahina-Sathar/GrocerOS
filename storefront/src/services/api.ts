import axios from "axios";
import { API_BASE_URL } from "../config";

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: { "Content-Type": "application/json" },
});

let cartToken: string | null = null;

export function setCartToken(token: string | null): void {
  cartToken = token;
}

api.interceptors.request.use((config) => {
  if (cartToken) {
    config.headers["X-Cart-Token"] = cartToken;
  }
  return config;
});

/**
 * Refuse a 200 that isn't JSON.
 *
 * If the API base URL is ever wrong, requests can land on something that
 * answers 200 with HTML rather than failing outright — a static host's
 * single-page-app fallback does exactly that, returning index.html for any
 * unknown path. Axios then resolves happily and hands an HTML *string* to code
 * expecting an array, and the first `.find()` on it throws mid-render and blanks
 * the whole shop. That is not hypothetical: it is what took the storefront down.
 *
 * Turning it into a rejection here means the same mistake surfaces as an
 * ordinary "can't reach the store" message, through `getApiError`, with the
 * offending URL named in the console.
 */
api.interceptors.response.use((response) => {
  const contentType = String(response.headers?.["content-type"] ?? "");
  if (response.status !== 204 && !contentType.includes("json")) {
    const url = `${response.config.baseURL ?? ""}${response.config.url ?? ""}`;
    throw new axios.AxiosError(
      `Expected JSON from ${url} but got "${contentType || "no content-type"}". ` +
        `The API base URL is probably wrong.`,
      "ERR_BAD_RESPONSE",
      response.config,
      response.request,
      response
    );
  }
  return response;
});

export function getApiError(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as { detail?: string | Array<{ msg: string }> } | undefined;
    if (data?.detail) {
      if (Array.isArray(data.detail)) return data.detail.map((d) => d.msg).join(", ");
      return data.detail;
    }
    if (error.response?.status === 404) return "Not found.";
    if (error.response?.status === 400) return "Something is not right. Please check and try again.";
    if (error.code === "ERR_NETWORK") return "Network error. Check your connection.";
    return "Something went wrong. Please try again.";
  }
  return "Something went wrong. Please try again.";
}

export default api;