import api from "./api";
import { Category, CategoryCreate } from "../types/category";

export const categoryService = {
  getAll: async (): Promise<Category[]> => {
    const { data } = await api.get<Category[]>("/categories");
    return data;
  },

  create: async (category: CategoryCreate): Promise<Category> => {
    const { data } = await api.post<Category>("/categories", category);
    return data;
  },
};
