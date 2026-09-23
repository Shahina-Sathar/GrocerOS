import api from "./api";
import type { Sale } from "./saleService";

// The sale shape is defined once in saleService; re-exported here so the two
// cannot drift apart.
export type { Sale, SaleItemData as SaleItem } from "./saleService";

export const whatsappOrderService = {
  getWhatsAppOrders: async (limit: number = 50): Promise<Sale[]> => {
    const { data } = await api.get<Sale[]>("/sales/whatsapp-orders", {
      params: { limit },
    });
    return data;
  },

  updateDeliveryStatus: async (saleId: number, deliveryStatus: string): Promise<Sale> => {
    const { data } = await api.patch<Sale>(`/sales/${saleId}/delivery-status`, {
      delivery_status: deliveryStatus,
    });
    return data;
  },
};
