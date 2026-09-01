import api from "./api";

export interface PurchaseItem {
  id: number;
  store_id: number;
  purchase_id: number;
  product_id: number;
  quantity: number;
  unit_cost: number;
  line_total: number;
  expiry_date: string | null;
  batch_number: string | null;
}

export interface Purchase {
  id: number;
  store_id: number;
  supplier_id: number;
  invoice_number: string | null;
  purchase_date: string;
  total_amount: number;
  notes: string | null;
  created_by_id: number | null;
  items: PurchaseItem[];
}

export interface PurchaseItemInput {
  product_id: number;
  quantity: number;
  unit_cost: number;
  expiry_date?: string | null;
  batch_number?: string | null;
}

export interface PurchaseCreate {
  supplier_id: number;
  invoice_number?: string | null;
  purchase_date: string;
  notes?: string | null;
  items: PurchaseItemInput[];
}

export const purchaseService = {
  getAll: async (limit?: number): Promise<Purchase[]> => {
    const { data } = await api.get<Purchase[]>("/purchases", {
      params: limit ? { limit } : undefined,
    });
    return data;
  },

  getById: async (id: number): Promise<Purchase> => {
    const { data } = await api.get<Purchase>(`/purchases/${id}`);
    return data;
  },

  create: async (purchase: PurchaseCreate): Promise<Purchase> => {
    const { data } = await api.post<Purchase>("/purchases", purchase);
    return data;
  },
};
