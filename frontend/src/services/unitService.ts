import api from "./api";
import { Unit, UnitCreate } from "../types/unit";

export const unitService = {
  getAll: async (): Promise<Unit[]> => {
    const { data } = await api.get<Unit[]>("/units");
    return data;
  },

  create: async (unit: UnitCreate): Promise<Unit> => {
    const { data } = await api.post<Unit>("/units", unit);
    return data;
  },
};
