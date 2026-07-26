import api from "./api";
import { ApiProduct, ProductCreate, ProductUpdate, ProductFilters } from "../types/product";

export const productService = {
  getAll: async (filters?: ProductFilters): Promise<ApiProduct[]> => {
    const { data } = await api.get<ApiProduct[]>("/products", {
      params: filters,
    });
    return data;
  },

  getById: async (id: number): Promise<ApiProduct> => {
    const { data } = await api.get<ApiProduct>(`/products/${id}`);
    return data;
  },

  create: async (product: ProductCreate): Promise<ApiProduct> => {
    const { data } = await api.post<ApiProduct>("/products", product);
    return data;
  },

  update: async (id: number, product: ProductUpdate): Promise<ApiProduct> => {
    const { data } = await api.patch<ApiProduct>(`/products/${id}`, product);
    return data;
  },

  deactivate: async (id: number): Promise<ApiProduct> => {
    const { data } = await api.delete<ApiProduct>(`/products/${id}`);
    return data;
  },

  adjustStock: async (
    id: number,
    quantityChange: number,
    reason: string
  ): Promise<ApiProduct> => {
    const { data } = await api.post<ApiProduct>(
      `/products/${id}/adjust-stock`,
      null,
      {
        params: { quantity_change: quantityChange, reason },
      }
    );
    return data;
  },
};
