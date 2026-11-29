import api, { getApiError } from "./api";

export interface Store {
  id: number;
  name: string;
  phone: string | null;
  address: string | null;
  latitude: number | null;
  longitude: number | null;
  open_hour: number;
  close_hour: number;
  notification_phone: string | null;
  notification_phone_2: string | null;
  storefront_url: string | null;
  upi_id: string | null;
  upi_name: string | null;
  logo_url: string | null;
  tagline: string | null;
  is_active: boolean;
}

export interface StoreUpdate {
  name?: string;
  phone?: string | null;
  address?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  open_hour?: number;
  close_hour?: number;
  notification_phone?: string | null;
  notification_phone_2?: string | null;
  storefront_url?: string | null;
  upi_id?: string | null;
  upi_name?: string | null;
  logo_url?: string | null;
  tagline?: string | null;
}

export const storeService = {
  getStore: async (): Promise<Store> => {
    const response = await api.get("/store");
    return response.data;
  },

  updateStore: async (data: StoreUpdate): Promise<Store> => {
    const response = await api.patch("/store", data);
    return response.data;
  },
};
