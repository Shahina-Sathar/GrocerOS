import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { Button } from "../components/ui/Button";
import { Input } from "../components/ui/Input";
import { Card } from "../components/ui/Card";
import { getApiError } from "../services/api";

type PageMode = "login" | "register";

export function LoginPage() {
  const { login, registerStore } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<PageMode>("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [ownerName, setOwnerName] = useState("");
  const [storeName, setStoreName] = useState("");
  const [storePhone, setStorePhone] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState("");

  const isRegister = mode === "register";

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    setError("");

    try {
      if (mode === "login") {
        await login(email, password);
      } else {
        await registerStore(storeName, ownerName, email, password, storePhone);
      }
      navigate("/");
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-8">
      <Card className="mx-auto w-full max-w-md shadow-sm">
        <h1 className="text-xl font-semibold tracking-normal">GrocerOS</h1>
        <p className="mt-1 text-sm text-slate-600">
          {isRegister ? "Register a new store" : "Login to your store"}
        </p>

        <div className="mt-5 grid grid-cols-2 rounded-md border border-slate-300 p-1 text-sm">
          <button
            className={`h-9 rounded-md ${mode === "login" ? "bg-teal-700 text-white" : "hover:bg-slate-100"}`}
            onClick={() => setMode("login")}
            type="button"
          >
            Login
          </button>
          <button
            className={`h-9 rounded-md ${
              mode === "register" ? "bg-teal-700 text-white" : "hover:bg-slate-100"
            }`}
            onClick={() => setMode("register")}
            type="button"
          >
            Register
          </button>
        </div>

        {error && (
          <div className="mt-4 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">
            {error}
          </div>
        )}

        <form className="mt-5 grid gap-3" onSubmit={handleSubmit}>
          {isRegister && (
            <>
              <Input
                label="Store name"
                value={storeName}
                onChange={(e) => setStoreName(e.target.value)}
                required
                placeholder="My Store"
              />
              <Input
                label="Owner name"
                value={ownerName}
                onChange={(e) => setOwnerName(e.target.value)}
                required
                placeholder="Your name"
              />
              <Input
                label="Phone (optional)"
                value={storePhone}
                onChange={(e) => setStorePhone(e.target.value)}
                placeholder="Phone number"
              />
            </>
          )}
          <Input
            label="Email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            placeholder="you@example.com"
          />
          <Input
            label="Password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            placeholder="Min 6 characters"
            minLength={6}
          />
          <Button
            type="submit"
            loading={isSubmitting}
            className="mt-2"
            disabled={isSubmitting || !email || !password}
          >
            {isRegister ? "Create store" : "Login"}
          </Button>
        </form>
      </Card>
    </main>
  );
}
