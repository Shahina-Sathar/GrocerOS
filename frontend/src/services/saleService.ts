import api from "./api";

export interface SaleItemData {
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
  /** The UPI reference the customer gave when they said they had paid. */
  payment_utr: string | null;
  /**
   * The order code the customer sees, e.g. "4K7M2P".
   *
   * They are never shown `id`, because it counts every sale the shop has made.
   * So this is the only number both sides of a phone call have — show it
   * wherever a customer might quote it.
   */
  public_reference: string | null;
  payment_claimed_at: string | null;
  paid_at: string | null;
  /** When the shopkeeper's WhatsApp alert for this order was attempted. */
  alert_sent_at: string | null;
  /** Why that alert never got out, if it didn't. Null means it was delivered. */
  alert_error: string | null;
  /** Set only when a gateway confirmed the payment, so it needs no checking. */
  gateway_payment_id: string | null;
  items: SaleItemData[];
}

/** What the admin polls for: the web orders plus the numbers it badges on. */
export interface WebOrders {
  orders: Sale[];
  /** Orders someone must act on now. Excludes orders still awaiting payment. */
  needs_attention: number;
  /** Highest order id seen, so the chime fires once per order, not per poll. */
  latest_order_id: number;
  alerts_failed: number;
}

export interface SaleItemInput {
  product_id: number;
  quantity: number;
  unit_price: number;
}

export interface SaleCreate {
  customer_name?: string | null;
  customer_phone?: string | null;
  sale_date: string;
  payment_method?: string | null;
  discount?: number;
  notes?: string | null;
  items: SaleItemInput[];
}

export interface SaleReturnInput {
  product_id: number;
  quantity: number;
}

export interface SaleReturnCreate {
  items: SaleReturnInput[];
  reason: string;
}

export const saleService = {
  getAll: async (limit?: number, offset?: number): Promise<Sale[]> => {
    const { data } = await api.get<Sale[]>("/sales", {
      params: { limit, offset },
    });
    return data;
  },

  getById: async (id: number): Promise<Sale> => {
    const { data } = await api.get<Sale>(`/sales/${id}`);
    return data;
  },

  create: async (sale: SaleCreate): Promise<Sale> => {
    const { data } = await api.post<Sale>("/sales", sale);
    return data;
  },

  returnItems: async (saleId: number, returnData: SaleReturnCreate): Promise<Sale> => {
    const { data } = await api.post<Sale>(`/sales/${saleId}/return`, returnData);
    return data;
  },

  /** Web orders and badge counts. Cheap enough to poll; `getAll` is not. */
  getWebOrders: async (limit = 50): Promise<WebOrders> => {
    const { data } = await api.get<WebOrders>("/sales/web", { params: { limit } });
    return data;
  },

  updatePaymentStatus: async (saleId: number, paymentStatus: string): Promise<Sale> => {
    const { data } = await api.patch<Sale>(`/sales/${saleId}/payment-status`, {
      payment_status: paymentStatus,
    });
    return data;
  },
};
