import axios, { AxiosError } from "axios";
import { API_BASE_URL, TOKEN_STORAGE_KEY } from "../config/api";

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: {
    "Content-Type": "application/json",
  },
});

// Request interceptor: attach auth token
api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_STORAGE_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Response interceptor: refuse a 200 that isn't JSON, and handle 401 globally.
//
// If `/api/*` ever stops reaching the backend, the Cloudflare Worker serving
// this app falls back to index.html with HTTP 200. Axios would hand that HTML
// string to code expecting an array, and the first `.map()` on it would blank
// the page — which is exactly how the customer shop went white. Rejecting it
// here turns the same fault into an ordinary, visible error.
api.interceptors.response.use(
  (response) => {
    const contentType = String(response.headers?.["content-type"] ?? "");
    if (response.status !== 204 && !contentType.includes("json")) {
      throw new AxiosError(
        `Expected JSON from ${response.config.url ?? "the API"} but got "${contentType || "no content-type"}".`,
        "ERR_BAD_RESPONSE",
        response.config,
        response.request,
        response
      );
    }
    return response;
  },
  (error: AxiosError<{ detail?: string | Array<{ msg: string }> }>) => {
    if (error.response?.status === 401) {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
    return Promise.reject(error);
  }
);

export function getApiError(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data;
    if (data?.detail) {
      if (Array.isArray(data.detail)) {
        return data.detail.map((d: { msg: string }) => d.msg).join(", ");
      }
      return data.detail;
    }
    if (error.response?.status === 401) return "Session expired. Please login again.";
    if (error.response?.status === 403) return "You don't have permission for this action.";
    if (error.response?.status === 404) return "Resource not found.";
    if (error.response?.status === 409) return "Resource already exists.";
    if (error.code === "ERR_NETWORK") return "Network error. Check your connection.";
    return `Request failed (${error.response?.status || "unknown"})`;
  }
  if (error instanceof Error) return error.message;
  return "Something went wrong";
}

export default api;
