export const TOKEN_STORAGE_KEY = "groceros.authToken";
export const API_BASE_URL = "/api/v1";

export const MODULE_IDS = {
  DASHBOARD: "dashboard",
  PRODUCTS: "products",
  PURCHASES: "purchases",
  BILLING: "billing",
} as const;

export type ModuleId = "dashboard" | "products" | "purchases" | "billing";
