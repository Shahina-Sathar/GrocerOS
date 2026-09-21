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