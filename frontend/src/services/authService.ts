import api from "./api";
import { User, LoginResponse, RegisterResponse, AuthForm } from "../types/user";

export const authService = {
  me: async (): Promise<User> => {
    const { data } = await api.get<User>("/auth/me");
    return data;
  },

  login: async (email: string, password: string): Promise<LoginResponse> => {
    const formData = new URLSearchParams();
    formData.set("username", email);
    formData.set("password", password);

    const { data } = await api.post<LoginResponse>("/auth/login", formData, {
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
    });
    return data;
  },

  registerStore: async (form: AuthForm): Promise<LoginResponse> => {
    const { data } = await api.post<RegisterResponse>("/auth/register-store", {
      store_name: form.storeName,
      store_phone: form.storePhone || null,
      store_address: form.storeAddress || null,
      owner_name: form.ownerName,
      owner_email: form.email,
      owner_password: form.password,
    });
    return data.token;
  },
};
