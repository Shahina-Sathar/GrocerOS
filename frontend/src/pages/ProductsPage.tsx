import { useCallback, useEffect, useRef, useState } from "react";
import { useAuth } from "../contexts/AuthContext";
import { useWorkspace } from "../hooks/useProducts";
import { useDebounce } from "../hooks/useDebounce";
import { ProductFormData, Product } from "../types/product";
import { ProductForm, ProductCard, ProductTable, StockAdjustmentModal, EditProductModal } from "../components/products";
import { ClearanceModal } from "../components/clearance/ClearanceModal";
import { Card, CardSkeleton, TableSkeleton, Button } from "../components/ui";

const EMPTY_FORM: ProductFormData = {
  name: "",
  categoryId: "",
  unitId: "",
  productType: "packaged",
  sku: "",
  barcode: "",
  stock: "0",
  lowStockThreshold: "5",
  purchasePrice: "0",
  sellingPrice: "0",
  variantGroup: "",
  variantLabel: "",
};

export function ProductsPage() {
  const { user } = useAuth();
  const { products, categories, units, isLoading, loadWorkspace, createProduct, updateProduct, adjustStock } =
    useWorkspace();
  const [query, setQuery] = useState("");
  const debouncedQuery = useDebounce(query, 250);
  const [showLowStockOnly, setShowLowStockOnly] = useState(false);
  const [form, setForm] = useState<ProductFormData>(EMPTY_FORM);
  const existingGroups = [
    ...new Set(products.map((p) => p.variantGroup).filter((g): g is string => !!g)),
  ].sort();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [showForm, setShowForm] = useState(false);
  const searchRef = useRef<HTMLInputElement>(null);

  // Stock adjustment modal
  const [adjustModalOpen, setAdjustModalOpen] = useState(false);
  const [adjustProduct, setAdjustProduct] = useState<Product | null>(null);

  // Edit modal
  const [editModalOpen, setEditModalOpen] = useState(false);
  const [editProduct, setEditProduct] = useState<Product | null>(null);

  // Clearance modal
  const [clearanceModalOpen, setClearanceModalOpen] = useState(false);
  const [clearanceProduct, setClearanceProduct] = useState<Product | null>(null);

  const canManage = user?.role && user.role !== "cashier";

  useEffect(() => {
    loadWorkspace({
      search: debouncedQuery || undefined,
      low_stock_only: showLowStockOnly || undefined,
    });
  }, [loadWorkspace, debouncedQuery, showLowStockOnly]);

  // Set initial category/unit
  useEffect(() => {
    if (categories.length > 0 && !form.categoryId) {
      setForm((f) => ({ ...f, categoryId: categories[0].id.toString() }));
    }
    if (units.length > 0 && !form.unitId) {
      setForm((f) => ({ ...f, unitId: units[0].id.toString() }));
    }
  }, [categories, units, form.categoryId, form.unitId]);

  const handleAddProduct = useCallback(async () => {
    if (!form.name.trim() || !form.categoryId || !form.unitId) return;
    setIsSubmitting(true);
    setError("");
    try {
      await createProduct(form);
      setForm({
        ...EMPTY_FORM,
        categoryId: form.categoryId,
        unitId: form.unitId,
        productType: form.productType,
      });
      setShowForm(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create product");
    } finally {
      setIsSubmitting(false);
    }
  }, [form, createProduct]);

  const handleAdjustClick = (productId: number, presetQuantity: number) => {
    const product = products.find((p) => p.id === productId);
    if (!product) return;
    setAdjustProduct(product);
    setAdjustModalOpen(true);
  };

  const handleAdjustSubmit = async (quantity: number, reason: string) => {
    if (!adjustProduct) return;
    await adjustStock(adjustProduct.id, quantity, reason);
  };

  const handleEditClick = (product: Product) => {
    setEditProduct(product);
    setEditModalOpen(true);
  };

  const handleEditSubmit = async (productId: number, form: ProductFormData, currentStock: number) => {
    await updateProduct(productId, form, currentStock);
  };

  const filteredProducts = showLowStockOnly
    ? products.filter((p) => p.stock <= p.lowStockThreshold)
    : products;

  return (
    <>
      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </div>
      )}

      <section className="grid gap-6 xl:grid-cols-[340px_1fr]">
        {/* Form section - collapsible on mobile */}
        <div>
          {showForm ? (
            <div className="relative">
              <ProductForm
                form={form}
                categories={categories}
                units={units}
                isSubmitting={isSubmitting}
                existingGroups={existingGroups}
                onChange={setForm}
                onSubmit={handleAddProduct}
              />
              <div className="mt-2 text-center xl:hidden">
                <Button variant="ghost" size="sm" onClick={() => setShowForm(false)} type="button">
                  Cancel
                </Button>
              </div>
            </div>
          ) : (
            <button
              className="mb-4 flex w-full items-center justify-center gap-2 rounded-md border border-dashed border-slate-300 py-3 text-sm font-medium text-teal-700 hover:bg-teal-50 xl:hidden"
              onClick={() => setShowForm(true)}
              type="button"
            >
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M12 4v16m8-8H4" />
              </svg>
              Add Product
            </button>
          )}

          {/* Show form always on desktop */}
          <div className="hidden xl:block">
            <ProductForm
              form={form}
              categories={categories}
              units={units}
              isSubmitting={isSubmitting}
              existingGroups={existingGroups}
              onChange={setForm}
              onSubmit={handleAddProduct}
            />
          </div>
        </div>

        <Card padding="none">
          <div className="flex flex-col gap-3 border-b border-slate-200 px-4 py-3 lg:flex-row lg:items-center lg:justify-between">
            <h2 className="text-base font-semibold">Products</h2>
            <div className="flex flex-col gap-2 sm:flex-row">
              <label className="flex h-11 items-center gap-2 rounded-md border border-slate-300 px-3 text-sm sm:h-10">
                <svg className="h-[17px] w-[17px] shrink-0 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                </svg>
                <input
                  ref={searchRef}
                  className="w-full min-w-0 bg-transparent outline-none"
                  placeholder="Search products..."
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
              </label>
              <button
                className={`h-11 rounded-md border px-3 text-sm sm:h-10 ${
                  showLowStockOnly
                    ? "border-amber-300 bg-amber-50 text-amber-900"
                    : "border-slate-300 hover:bg-slate-100"
                }`}
                onClick={() => setShowLowStockOnly(!showLowStockOnly)}
                type="button"
              >
                Low Stock
              </button>
            </div>
          </div>

          {isLoading ? (
            <TableSkeleton rows={5} />
          ) : (
            <>
              <ProductTable
                products={filteredProducts}
                onAdjustStock={handleAdjustClick}
                onEdit={canManage ? handleEditClick : undefined}
                onClearance={canManage ? (product) => {
                  setClearanceProduct(product);
                  setClearanceModalOpen(true);
                } : undefined}
              />
              <div className="divide-y divide-slate-100 md:hidden">
                {filteredProducts.map((product) => (
                  <ProductCard key={product.id} product={product} onAdjustStock={handleAdjustClick} onEdit={canManage ? handleEditClick : undefined} />
                ))}
                {filteredProducts.length === 0 && (
                  <p className="px-4 py-8 text-center text-sm text-slate-600">No products found.</p>
                )}
              </div>
            </>
          )}
        </Card>
      </section>

      {adjustProduct && (
        <StockAdjustmentModal
          isOpen={adjustModalOpen}
          onClose={() => setAdjustModalOpen(false)}
          productName={adjustProduct.name}
          currentStock={adjustProduct.stock}
          onSubmit={handleAdjustSubmit}
        />
      )}

      {editProduct && (
        <EditProductModal
          isOpen={editModalOpen}
          onClose={() => setEditModalOpen(false)}
          product={editProduct}
          categories={categories}
          units={units}
          existingGroups={existingGroups}
          onSubmit={handleEditSubmit}
        />
      )}

      {clearanceProduct && (
        <ClearanceModal
          isOpen={clearanceModalOpen}
          onClose={() => setClearanceModalOpen(false)}
          productId={clearanceProduct.id}
          productName={clearanceProduct.name}
          sellingPrice={clearanceProduct.sellingPrice}
          currentClearance={{
            isClearance: clearanceProduct.isClearance ?? false,
            clearancePrice: clearanceProduct.clearancePrice ?? null,
            clearanceDiscountPercent: clearanceProduct.clearanceDiscountPercent ?? null,
            clearanceImageUrl: clearanceProduct.clearanceImageUrl ?? null,
            clearanceDescription: clearanceProduct.clearanceDescription ?? null,
          }}
          onSaved={() => loadWorkspace()}
        />
      )}
    </>
  );
}
