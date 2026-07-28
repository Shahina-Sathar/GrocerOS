import { useState, useEffect, FormEvent } from "react";
import { supplierService, Supplier, SupplierUpdate } from "../services/supplierService";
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
  const [editingId, setEditingId] = useState<number | null>(null);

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

  const resetForm = () => {
    setName("");
    setPhone("");
    setEmail("");
    setAddress("");
    setShowForm(false);
    setEditingId(null);
  };

  const startEdit = (supplier: Supplier) => {
    setName(supplier.name);
    setPhone(supplier.phone || "");
    setEmail(supplier.email || "");
    setAddress(supplier.address || "");
    setEditingId(supplier.id);
    setShowForm(true);
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setIsSubmitting(true);
    setError("");
    try {
      if (editingId) {
        const update: SupplierUpdate = {
          name: name.trim(),
          phone: phone.trim() || null,
          email: email.trim() || null,
          address: address.trim() || null,
        };
        await supplierService.update(editingId, update);
      } else {
        await supplierService.create({
          name: name.trim(),
          phone: phone.trim() || null,
          email: email.trim() || null,
          address: address.trim() || null,
        });
      }
      resetForm();
      await loadSuppliers();
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDelete = async (supplier: Supplier) => {
    if (!confirm(`Deactivate supplier "${supplier.name}"?`)) return;
    try {
      await supplierService.delete(supplier.id);
      await loadSuppliers();
    } catch (err) {
      setError(getApiError(err));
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
                <h2 className="text-base font-semibold">{editingId ? "Edit Supplier" : "New Supplier"}</h2>
                <Button variant="ghost" size="sm" onClick={resetForm} type="button">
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
                  {editingId ? "Update Supplier" : "Add Supplier"}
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
        <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
          <h2 className="text-base font-semibold">Suppliers</h2>
          {canManage && (
            <Button size="sm" onClick={() => setShowForm(true)} type="button" className="hidden xl:inline-flex">
              Add Supplier
            </Button>
          )}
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
                <div className="flex items-center gap-2">
                  {!supplier.is_active && (
                    <span className="shrink-0 rounded-md bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
                      Inactive
                    </span>
                  )}
                  {canManage && (
                    <>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => startEdit(supplier)}
                        type="button"
                      >
                        <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                          <path strokeLinecap="round" strokeLinejoin="round" d="M16.862 4.487l1.687-1.688a1.875 1.875 0 112.652 2.652L10.582 16.07a4.5 4.5 0 01-1.897 1.13L6 18l.8-2.685a4.5 4.5 0 011.13-1.897l8.932-8.931zm0 0L19.5 7.125M18 14v4.75A2.25 2.25 0 0115.75 21H5.25A2.25 2.25 0 013 18.75V8.25A2.25 2.25 0 015.25 6H10" />
                        </svg>
                        <span className="sr-only">Edit</span>
                      </Button>
                      {supplier.is_active && (
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => handleDelete(supplier)}
                          type="button"
                          className="text-red-600 hover:text-red-700"
                        >
                          <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                            <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
                          </svg>
                          <span className="sr-only">Deactivate</span>
                        </Button>
                      )}
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </section>
  );
}
