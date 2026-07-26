import { useState, useEffect, FormEvent } from "react";
import { supplierService, Supplier } from "../services/supplierService";
import { getApiError } from "../services/api";
import { Card, Button, Input } from "../components/ui";
import { useAuth } from "../contexts/AuthContext";

export function SuppliersPage() {
  const { user } = useAuth();
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [address, setAddress] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [showForm, setShowForm] = useState(false);

  const loadSuppliers = async () => {
    setIsLoading(true);
    setError("");
    try {
      const list = await supplierService.getAll();
      setSuppliers(list);
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadSuppliers();
  }, []);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setIsSubmitting(true);
    setError("");
    try {
      await supplierService.create({
        name: name.trim(),
        phone: phone.trim() || null,
        email: email.trim() || null,
        address: address.trim() || null,
      });
      setName("");
      setPhone("");
      setEmail("");
      setAddress("");
      setShowForm(false);
      await loadSuppliers();
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setIsSubmitting(false);
    }
  };

  const canManage = user?.role && user.role !== "cashier";

  return (
    <section className="grid gap-6 xl:grid-cols-[340px_1fr]">
      {canManage && (
        <Card className={showForm ? "" : "xl:block"}>
          {showForm ? (
            <>
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold">New Supplier</h2>
                <Button variant="ghost" size="sm" onClick={() => setShowForm(false)} type="button">
                  Cancel
                </Button>
              </div>
              {error && (
                <div className="mt-3 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">
                  {error}
                </div>
              )}
              <form className="mt-4 grid gap-3" onSubmit={handleSubmit}>
                <Input
                  label="Name"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  required
                  placeholder="Supplier name"
                />
                <Input label="Phone" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="Phone number" />
                <Input label="Email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="supplier@example.com" />
                <Input label="Address" value={address} onChange={(e) => setAddress(e.target.value)} placeholder="Address" />
                <Button type="submit" loading={isSubmitting} disabled={!name.trim()}>
                  Add Supplier
                </Button>
              </form>
            </>
          ) : (
            <button
              className="flex w-full items-center justify-center gap-2 py-2 text-sm font-medium text-teal-700 hover:text-teal-800 xl:hidden"
              onClick={() => setShowForm(true)}
              type="button"
            >
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M12 4v16m8-8H4" />
              </svg>
              Add Supplier
            </button>
          )}
        </Card>
      )}

      <Card padding="none">
        <div className="border-b border-slate-200 px-4 py-3">
          <h2 className="text-base font-semibold">Suppliers</h2>
        </div>

        {isLoading ? (
          <div className="px-4 py-8 text-center text-sm text-slate-600">Loading...</div>
        ) : suppliers.length === 0 ? (
          <div className="px-4 py-8 text-center text-sm text-slate-600">
            No suppliers yet. {canManage ? "Add one to get started." : ""}
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {suppliers.map((supplier) => (
              <div key={supplier.id} className="flex flex-col gap-1 px-4 py-4 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <p className="font-medium">{supplier.name}</p>
                  <p className="text-sm text-slate-600">
                    {[supplier.phone, supplier.email, supplier.address].filter(Boolean).join(" · ") || "—"}
                  </p>
                </div>
                {!supplier.is_active && (
                  <span className="mt-1 shrink-0 self-start rounded-md bg-slate-100 px-2 py-0.5 text-xs text-slate-600 sm:mt-0">
                    Inactive
                  </span>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>
    </section>
  );
}
