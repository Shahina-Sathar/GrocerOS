export type UserRole = "owner" | "manager" | "cashier";

export type User = {
  id: number;
  store_id: number;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
};

export type AuthForm = {
  email: string;
  password: string;
  ownerName: string;
  storeName: string;
  storePhone: string;
  storeAddress: string;
};

export type AuthMode = "login" | "register";

export type LoginResponse = {
  access_token: string;
  token_type: string;
};

export type RegisterResponse = {
  token: LoginResponse;
};
