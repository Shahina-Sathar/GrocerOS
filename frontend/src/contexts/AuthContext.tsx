import {
  createContext,
  useContext,
  useState,
  useCallback,
  useEffect,
  ReactNode,
} from "react";
import { User } from "../types/user";
import { authService } from "../services/authService";
import { TOKEN_STORAGE_KEY } from "../config/api";

interface AuthState {
  token: string;
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  registerStore: (
    storeName: string,
    ownerName: string,
    email: string,
    password: string,
    storePhone?: string,
    storeAddress?: string
  ) => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

function getStoredToken(): string {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY) ?? "";
  } catch {
    return "";
  }
}

function persistToken(token: string): void {
  try {
    if (token) {
      localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // localStorage unavailable
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState(getStoredToken);
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(() => !!getStoredToken());

  const fetchUser = useCallback(async () => {
    if (!token) {
      setUser(null);
      setIsLoading(false);
      return;
    }
    try {
      const me = await authService.me();
      setUser(me);
    } catch {
      setToken("");
      setUser(null);
      persistToken("");
    } finally {
      setIsLoading(false);
    }
  }, [token]);

  useEffect(() => {
    fetchUser();
  }, [fetchUser]);

  const login = useCallback(async (email: string, password: string) => {
    const response = await authService.login(email, password);
    persistToken(response.access_token);
    setToken(response.access_token);
  }, []);

  const registerStore = useCallback(
    async (
      storeName: string,
      ownerName: string,
      email: string,
      password: string,
      storePhone?: string,
      storeAddress?: string
    ) => {
      const response = await authService.registerStore({
        email,
        password,
        ownerName,
        storeName,
        storePhone: storePhone ?? "",
        storeAddress: storeAddress ?? "",
      });
      persistToken(response.access_token);
      setToken(response.access_token);
    },
    []
  );

  const logout = useCallback(() => {
    persistToken("");
    setToken("");
    setUser(null);
  }, []);

  const refreshUser = useCallback(async () => {
    await fetchUser();
  }, [fetchUser]);

  return (
    <AuthContext.Provider
      value={{
        token,
        user,
        isAuthenticated: !!token && !!user,
        isLoading,
        login,
        registerStore,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
