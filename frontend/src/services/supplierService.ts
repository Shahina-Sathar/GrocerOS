import api from "./api";

export interface Supplier {
  id: number;
  store_id: number;
  name: string;
  phone: string | null;
  email: string | null;
  address: string | null;
  notes: string | null;
  is_active: boolean;
}

export interface SupplierCreate {
  name: string;
  phone?: string | null;
  email?: string | null;
  address?: string | null;
  notes?: string | null;
}

export interface SupplierUpdate {
  name?: string;
  phone?: string | null;
  email?: string | null;
  address?: string | null;
  notes?: string | null;
}

export const supplierService = {
  getAll: async (search?: string): Promise<Supplier[]> => {
    const { data } = await api.get<Supplier[]>("/suppliers", {
      params: search ? { search } : undefined,
    });
    return data;
  },

  getById: async (id: number): Promise<Supplier> => {
    const { data } = await api.get<Supplier>(`/suppliers/${id}`);
    return data;
  },

  create: async (supplier: SupplierCreate): Promise<Supplier> => {
    const { data } = await api.post<Supplier>("/suppliers", supplier);
    return data;
  },

  update: async (id: number, supplier: SupplierUpdate): Promise<Supplier> => {
    const { data } = await api.patch<Supplier>(`/suppliers/${id}`, supplier);
    return data;
  },

  delete: async (id: number): Promise<Supplier> => {
    const { data } = await api.delete<Supplier>(`/suppliers/${id}`);
    return data;
  },
};
