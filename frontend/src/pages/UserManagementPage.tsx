import { useState, useEffect } from "react";
import { useAuth } from "../contexts/AuthContext";
import { Card, Button, Input, Select, Badge } from "../components/ui";
import { getApiError } from "../services/api";
import api from "../services/api";

interface StaffUser {
  id: number;
  store_id: number;
  email: string;
  full_name: string;
  role: "owner" | "manager" | "cashier";
  is_active: boolean;
}

interface CreateUserPayload {
  email: string;
  full_name: string;
  password: string;
  role: "manager" | "cashier";
}

export function UserManagementPage() {
  const { user } = useAuth();
  const [staff, setStaff] = useState<StaffUser[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // Create user form
  const [showForm, setShowForm] = useState(false);
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<"manager" | "cashier">("cashier");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const roleStyles: Record<string, "default" | "success" | "warn" | "danger"> = {
    owner: "danger",
    manager: "warn",
    cashier: "default",
  };

  const loadStaff = async () => {
    setIsLoading(true);
    setError("");
    try {
      const { data } = await api.get<StaffUser[]>("/users");
      setStaff(data);
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadStaff();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email.trim() || !fullName.trim() || !password.trim()) return;

    setIsSubmitting(true);
    setError("");
    setSuccess("");

    try {
      const payload: CreateUserPayload = {
        email: email.trim(),
        full_name: fullName.trim(),
        password,
        role,
      };
      await api.post("/users", payload);
      setSuccess(`Staff member "${fullName}" created successfully`);
      setEmail("");
      setFullName("");
      setPassword("");
      setRole("cashier");
      setShowForm(false);
      await loadStaff();
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleToggleActive = async (staffUser: StaffUser) => {
    if (!confirm(`${staffUser.is_active ? "Deactivate" : "Activate"} "${staffUser.full_name}"?`)) return;

    setError("");
    setSuccess("");

    try {
      await api.patch(`/users/${staffUser.id}`, { is_active: !staffUser.is_active });
      setSuccess(`"${staffUser.full_name}" ${staffUser.is_active ? "deactivated" : "activated"}`);
      await loadStaff();
    } catch (err) {
      setError(getApiError(err));
    }
  };

  const handleRoleChange = async (staffUser: StaffUser, newRole: "manager" | "cashier") => {
    setError("");
    setSuccess("");

    try {
      await api.patch(`/users/${staffUser.id}`, { role: newRole });
      setSuccess(`"${staffUser.full_name}" role changed to ${newRole}`);
      await loadStaff();
    } catch (err) {
      setError(getApiError(err));
    }
  };

  if (user?.role !== "owner") {
    return (
      <Card>
        <p className="py-12 text-center text-sm text-slate-500">
          Only store owners can manage staff accounts.
        </p>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-lg font-semibold">Staff Management</h1>
        <Button onClick={() => setShowForm(!showForm)} size="sm">
          {showForm ? "Cancel" : "Add Staff"}
        </Button>
      </div>

      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </div>
      )}
      {success && (
        <div className="rounded-md border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-800">
          {success}
        </div>
      )}

      {/* Create user form */}
      {showForm && (
        <Card>
          <form className="grid gap-4 sm:grid-cols-2" onSubmit={handleCreate}>
            <Input label="Full name" value={fullName} onChange={(e) => setFullName(e.target.value)} required />
            <Input label="Email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
            <Input label="Password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={6} />
            <Select label="Role" value={role} onChange={(v) => setRole(v as "manager" | "cashier")}>
              <option value="cashier">Cashier</option>
              <option value="manager">Manager</option>
            </Select>
            <div className="sm:col-span-2">
              <Button type="submit" loading={isSubmitting}>
                Create Staff Member
              </Button>
            </div>
          </form>
        </Card>
      )}

      {/* Staff list */}
      <Card padding="none">
        <div className="border-b border-slate-200 px-4 py-3">
          <h2 className="text-base font-semibold">
            Staff ({staff.length})
          </h2>
        </div>
        {isLoading ? (
          <div className="px-4 py-8 text-center text-sm text-slate-600">Loading...</div>
        ) : staff.length === 0 ? (
          <div className="px-4 py-8 text-center text-sm text-slate-600">No staff members found.</div>
        ) : (
          <div className="divide-y divide-slate-100">
            {staff.map((s) => (
              <div key={s.id} className="flex items-center justify-between px-4 py-3">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <p className="font-medium">
                      {s.full_name}
                      {s.id === user?.id && " (You)"}
                    </p>
                    <Badge variant={roleStyles[s.role] ?? "default"}>{s.role}</Badge>
                    {!s.is_active && (
                      <span className="text-xs text-red-600 font-medium">Inactive</span>
                    )}
                  </div>
                  <p className="text-sm text-slate-500">{s.email}</p>
                </div>

                {/* Actions - cannot modify self */}
                {s.id !== user?.id && (
                  <div className="flex items-center gap-2">
                    {s.role !== "owner" && (
                      <select
                        className="rounded-md border border-slate-300 px-2 py-1 text-xs"
                        value={s.role}
                        onChange={(e) => handleRoleChange(s, e.target.value as "manager" | "cashier")}
                      >
                        <option value="manager">Manager</option>
                        <option value="cashier">Cashier</option>
                      </select>
                    )}
                    <button
                      type="button"
                      className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                        s.is_active
                          ? "bg-red-50 text-red-700 hover:bg-red-100"
                          : "bg-green-50 text-green-700 hover:bg-green-100"
                      }`}
                      onClick={() => handleToggleActive(s)}
                    >
                      {s.is_active ? "Deactivate" : "Activate"}
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
