import { useState, useEffect, FormEvent } from "react";
import { Card, Button, Input, Select } from "../components/ui";
import { getApiError } from "../services/api";
import { purchaseService, Purchase, PurchaseCreate } from "../services/purchaseService";
import { supplierService, Supplier } from "../services/supplierService";
import { productService } from "../services/productService";
import { useAuth } from "../contexts/AuthContext";
import { formatMoney, formatStock } from "../utils/formatters";
import { Product } from "../types/product";
import { Category } from "../types/category";
import { Unit } from "../types/unit";
import { categoryService } from "../services/categoryService";
import { unitService } from "../services/unitService";

interface PurchaseItemEntry {
  product: Product;
  quantity: string;
  unitCost: string;
  expiryDate: string;
  batchNumber: string;
}

export function PurchasesPage() {
  const { user } = useAuth();
  const [purchases, setPurchases] = useState<Purchase[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // Form state
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [units, setUnits] = useState<Unit[]>([]);
  const [supplierId, setSupplierId] = useState("");
  const [purchaseDate, setPurchaseDate] = useState(new Date().toISOString().slice(0, 10));
  const [invoiceNumber, setInvoiceNumber] = useState("");
  const [notes, setNotes] = useState("");
  const [items, setItems] = useState<PurchaseItemEntry[]>([]);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [showForm, setShowForm] = useState(false);

  const mapApiProducts = (
    apiProducts: import("../types/product").ApiProduct[],
    cats: Category[],
    us: Unit[]
  ): Product[] => {
    const catsById = new Map(cats.map((c) => [c.id, c]));
    const usById = new Map(us.map((u) => [u.id, u]));
    return apiProducts.map((p) => ({
      id: p.id,
      name: p.name,
      sku: p.sku,
      barcode: p.barcode,
      category: catsById.get(p.category_id)?.name ?? "Uncategorized",
      categoryId: p.category_id,
      unit: usById.get(p.unit_id)?.symbol ?? "",
      unitId: p.unit_id,
      productType: p.product_type,
      stock: Number(p.inventory?.current_stock ?? 0),
      lowStockThreshold: Number(p.low_stock_threshold),
      purchasePrice: Number(p.purchase_price),
      sellingPrice: Number(p.selling_price),
    }));
  };

  const loadData = async () => {
    setIsLoading(true);
    setError("");
    try {
      const [purchaseList, supplierList, apiProductList, categoryList, unitList] = await Promise.all([
        purchaseService.getAll(),
        supplierService.getAll(),
        productService.getAll(),
        categoryService.getAll(),
        unitService.getAll(),
      ]);
      setPurchases(purchaseList);
      setSuppliers(supplierList);
      setCategories(categoryList);
      setUnits(unitList);
      setProducts(mapApiProducts(apiProductList, categoryList, unitList));
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const addItem = () => {
    if (products.length === 0) return;
    setItems((prev) => [
      ...prev,
      {
        product: products[0],
        quantity: "1",
        unitCost: String(products[0].purchasePrice),
        expiryDate: "",
        batchNumber: "",
      },
    ]);
  };

  const removeItem = (index: number) => {
    setItems((prev) => prev.filter((_, i) => i !== index));
  };

  const updateItem = (index: number, patch: Partial<PurchaseItemEntry>) => {
    setItems((prev) => prev.map((item, i) => (i === index ? { ...item, ...patch } : item)));
  };

  const selectProduct = (index: number, productId: string) => {
    const product = products.find((p) => p.id === Number(productId));
    if (!product) return;
    setItems((prev) =>
      prev.map((item, i) =>
        i === index
          ? {
              ...item,
              product,
              unitCost: String(product.purchasePrice),
            }
          : item
      )
    );
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!supplierId || items.length === 0) return;

    setIsSubmitting(true);
    setError("");
    setSuccess("");

    try {
      const payload: PurchaseCreate = {
        supplier_id: Number(supplierId),
        purchase_date: purchaseDate,
        invoice_number: invoiceNumber.trim() || null,
        notes: notes.trim() || null,
        items: items.map((item) => ({
          product_id: item.product.id,
          quantity: Number(item.quantity),
          unit_cost: Number(item.unitCost),
          expiry_date: item.expiryDate || null,
          batch_number: item.batchNumber || null,
        })),
      };

      await purchaseService.create(payload);
      setSuccess("Purchase recorded successfully!");
      setSupplierId("");
      setInvoiceNumber("");
      setNotes("");
      setItems([]);
      setShowForm(false);
      await loadData();
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setIsSubmitting(false);
    }
  };

  const totalCost = items.reduce((sum, item) => sum + Number(item.quantity) * Number(item.unitCost), 0);
  const canManage = user?.role && user.role !== "cashier";

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>
      )}
      {success && (
        <div className="rounded-md border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-800">{success}</div>
      )}

      {canManage && !showForm && (
        <div className="flex justify-end">
          <Button onClick={() => setShowForm(true)}>New Purchase</Button>
        </div>
      )}

      {canManage && showForm && (
        <Card>
          <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
            <h2 className="text-base font-semibold">Record Purchase</h2>
            <Button variant="ghost" size="sm" onClick={() => setShowForm(false)}>
              Cancel
            </Button>
          </div>
          <form className="grid gap-4 p-4" onSubmit={handleSubmit}>
            <div className="grid gap-3 sm:grid-cols-2">
              <Select
                label="Supplier"
                value={supplierId}
                onChange={setSupplierId}
              >
                <option value="">Select supplier</option>
                {suppliers.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </Select>
              <Input
                label="Purchase date"
                type="date"
                value={purchaseDate}
                onChange={(e) => setPurchaseDate(e.target.value)}
                required
              />
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <Input
                label="Invoice number (optional)"
                value={invoiceNumber}
                onChange={(e) => setInvoiceNumber(e.target.value)}
              />
              <Input
                label="Notes (optional)"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
            </div>

            <div className="rounded-md border border-slate-200">
              <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
                <h3 className="text-sm font-semibold">Items</h3>
                <Button type="button" size="sm" variant="secondary" onClick={addItem} disabled={products.length === 0}>
                  + Add Item
                </Button>
              </div>

              {items.length === 0 && (
                <div className="px-4 py-6 text-center text-sm text-slate-600">
                  {products.length === 0 ? (
                    <>
                      No products available.{" "}
                      <a href="/products" className="text-teal-700 underline">
                        Add products first
                      </a>
                      {" "}before recording a purchase.
                    </>
                  ) : (
                    'Click "Add Item" to start.'
                  )}
                </div>
              )}

              {items.map((item, index) => (
                <div key={index} className="flex flex-wrap items-end gap-3 border-b border-slate-100 px-4 py-3">
                  <div className="min-w-[160px] flex-1">
                    <label className="text-xs text-slate-600">Product</label>
                    <select
                      className="mt-1 h-10 w-full rounded-md border border-slate-300 bg-white px-3 text-sm"
                      value={item.product.id}
                      onChange={(e) => selectProduct(index, e.target.value)}
                    >
                      {products.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <Input
                    label="Qty"
                    type="number"
                    min="0.001"
                    step="0.001"
                    value={item.quantity}
                    onChange={(e) => updateItem(index, { quantity: e.target.value })}
                    className="w-24"
                  />
                  <Input
                    label="Unit cost"
                    type="number"
                    min="0"
                    step="0.01"
                    value={item.unitCost}
                    onChange={(e) => updateItem(index, { unitCost: e.target.value })}
                    className="w-28"
                  />
                  <Input
                    label="Expiry date"
                    type="date"
                    value={item.expiryDate}
                    onChange={(e) => updateItem(index, { expiryDate: e.target.value })}
                    className="w-36"
                  />
                  <Input
                    label="Batch #"
                    value={item.batchNumber}
                    onChange={(e) => updateItem(index, { batchNumber: e.target.value })}
                    placeholder="Optional"
                    className="w-28"
                  />
                  <div className="pb-2 text-sm text-slate-600">
                    = Rs {formatMoney(Number(item.quantity) * Number(item.unitCost))}
                  </div>
                  <button
                    type="button"
                    className="mb-1 rounded-md p-2 text-red-500 hover:bg-red-50"
                    onClick={() => removeItem(index)}
                    aria-label="Remove item"
                  >
                    <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                      <path strokeLinecap="round" strokeLinejoin="round" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                    </svg>
                  </button>
                </div>
              ))}

              {items.length > 0 && (
                <div className="flex justify-between px-4 py-3 text-sm font-semibold">
                  <span>Total</span>
                  <span>Rs {formatMoney(totalCost)}</span>
                </div>
              )}
            </div>

            <Button type="submit" loading={isSubmitting} disabled={!supplierId || items.length === 0}>
              Record Purchase
            </Button>
          </form>
        </Card>
      )}

      <Card padding="none">
        <div className="border-b border-slate-200 px-4 py-3">
          <h2 className="text-base font-semibold">Purchase History</h2>
        </div>

        {isLoading ? (
          <div className="px-4 py-8 text-center text-sm text-slate-600">Loading...</div>
        ) : purchases.length === 0 ? (
          <div className="px-4 py-8 text-center text-sm text-slate-600">
            No purchases yet.
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {purchases.map((purchase) => {
              const supplier = suppliers.find((s) => s.id === purchase.supplier_id);
              return (
                <div key={purchase.id} className="px-4 py-3">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="font-medium">{supplier?.name ?? `Supplier #${purchase.supplier_id}`}</p>
                      <p className="text-sm text-slate-600">
                        {purchase.purchase_date}
                        {purchase.invoice_number && ` · Invoice: ${purchase.invoice_number}`}
                      </p>
                    </div>
                    <span className="shrink-0 font-medium">Rs {formatMoney(Number(purchase.total_amount))}</span>
                  </div>
                  <div className="mt-2 text-sm text-slate-500">
                    {purchase.items.length} item{purchase.items.length !== 1 ? "s" : ""}
                    {purchase.notes && ` · ${purchase.notes}`}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </Card>
    </div>
  );
}
