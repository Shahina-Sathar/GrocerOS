import api from "./api";

export interface SaleItem {
  id: number;
  store_id: number;
  sale_id: number;
  product_id: number;
  quantity: number;
  unit_price: number;
  line_total: number;
}

export interface Sale {
  id: number;
  store_id: number;
  customer_name: string | null;
  customer_phone: string | null;
  sale_date: string;
  subtotal: number;
  discount: number;
  total_amount: number;
  payment_method: string | null;
  notes: string | null;
  created_by_id: number | null;
  delivery_status: string;
  delivery_fee: number;
  expected_delivery_minutes: number;
  order_source: string;
  delivery_address: string | null;
  delivery_distance_km: number | null;
  payment_status: string;
  payment_reference: string | null;
  items: SaleItem[];
}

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
