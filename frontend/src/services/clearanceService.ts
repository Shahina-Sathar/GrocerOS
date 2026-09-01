import api from "./api";

export interface ClearanceStatus {
  product_id: number;
  is_clearance: boolean;
  clearance_price: number | null;
  clearance_discount_percent: number | null;
  clearance_image_url: string | null;
  clearance_description: string | null;
  synced_to_whatsapp: boolean;
}

export interface ClearanceImageUpload {
  image_url: string;
}

export interface ClearanceMarkPayload {
  clearance_price?: number | null;
  clearance_discount_percent?: number | null;
  clearance_description?: string | null;
}

export const clearanceService = {
  markClearance: async (productId: number, data: ClearanceMarkPayload): Promise<ClearanceStatus> => {
    const { data: res } = await api.post<ClearanceStatus>(
      `/clearance/products/${productId}/mark-clearance`,
      data
    );
    return res;
  },

  removeClearance: async (productId: number) => {
    const { data } = await api.post(`/clearance/products/${productId}/remove-clearance`);
    return data;
  },

  uploadImage: async (productId: number, file: File): Promise<ClearanceImageUpload> => {
    const formData = new FormData();
    formData.append("file", file);
    const { data } = await api.post<ClearanceImageUpload>(
      `/clearance/products/${productId}/upload-clearance-image`,
      formData,
      {
        headers: { "Content-Type": "multipart/form-data" },
      }
    );
    return data;
  },

  listClearanceProducts: async () => {
    const { data } = await api.get("/clearance/clearance/products");
    return data;
  },
};
