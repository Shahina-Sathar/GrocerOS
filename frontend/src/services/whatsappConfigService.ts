import api, { getApiError } from "./api";

export interface WhatsAppConfig {
  id: number;
  store_id: number;
  phone_number_id: string;
  business_account_id: string;
  verify_token: string;
  catalog_id: string | null;
  delivery_radius_km: number;
  is_whatsapp_enabled: boolean;
  is_mock_mode: boolean;
}

export interface WhatsAppConfigCreate {
  phone_number_id: string;
  access_token: string;
  business_account_id: string;
  verify_token: string;
  catalog_id?: string | null;
  delivery_radius_km: number;
  is_mock_mode: boolean;
}

export const whatsappConfigService = {
  getConfig: async (): Promise<WhatsAppConfig | null> => {
    try {
      const response = await api.get("/whatsapp-config");
      return response.data;
    } catch (error: any) {
      if (error.response?.status === 404) return null;
      throw error;
    }
  },

  createConfig: async (data: WhatsAppConfigCreate): Promise<WhatsAppConfig> => {
    const response = await api.post("/whatsapp-config", data);
    return response.data;
  },

  updateConfig: async (data: Partial<WhatsAppConfigCreate>): Promise<WhatsAppConfig> => {
    const response = await api.patch("/whatsapp-config", data);
    return response.data;
  },

  deleteConfig: async (): Promise<void> => {
    await api.delete("/whatsapp-config");
  },

  testConnection: async (): Promise<{ success: boolean; message: string }> => {
    const response = await api.post("/whatsapp-config/test");
    return response.data;
  },
};
