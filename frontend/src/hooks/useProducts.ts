import { useCallback, useState } from "react";
import { useAuth } from "../contexts/AuthContext";
import { productService } from "../services/productService";
import { categoryService } from "../services/categoryService";
import { unitService } from "../services/unitService";
import { ApiProduct, Product, ProductFilters, ProductFormData } from "../types/product";
import { Category } from "../types/category";
import { Unit } from "../types/unit";

interface WorkspaceState {
  products: Product[];
  categories: Category[];
  units: Unit[];
  isLoading: boolean;
  error: string;
}

interface ProductActions {
  loadWorkspace: (filters?: ProductFilters) => Promise<void>;
  createProduct: (form: ProductFormData) => Promise<void>;
  updateProduct: (
    productId: number,
    form: ProductFormData,
    currentStock: number
  ) => Promise<void>;
  adjustStock: (productId: number, quantity: number, reason?: string) => Promise<void>;
}

function mapProducts(
  apiProducts: ApiProduct[],
  categories: Category[],
  units: Unit[]
): Product[] {
  const categoriesById = new Map(categories.map((c) => [c.id, c]));
  const unitsById = new Map(units.map((u) => [u.id, u]));

  return apiProducts.map((p) => ({
    id: p.id,
    name: p.name,
    sku: p.sku,
    barcode: p.barcode,
    category: categoriesById.get(p.category_id)?.name ?? "Uncategorized",
    categoryId: p.category_id,
    unit: unitsById.get(p.unit_id)?.symbol ?? "",
    unitId: p.unit_id,
    productType: p.product_type,
    stock: Number(p.inventory?.current_stock ?? 0),
    lowStockThreshold: Number(p.low_stock_threshold),
    purchasePrice: Number(p.purchase_price),
    sellingPrice: Number(p.selling_price),
    isClearance: p.is_clearance ?? false,
    clearancePrice: p.clearance_price ? Number(p.clearance_price) : null,
    clearanceDiscountPercent: p.clearance_discount_percent ? Number(p.clearance_discount_percent) : null,
    clearanceImageUrl: p.clearance_image_url ?? null,
    clearanceDescription: p.clearance_description ?? null,
    imageUrl: p.image_url ?? null,
    syncedToWhatsapp: p.synced_to_whatsapp ?? false,
    variantGroup: p.variant_group ?? null,
    variantLabel: p.variant_label ?? null,
  }));
}

export function useWorkspace(): WorkspaceState & ProductActions {
  const { token } = useAuth();
  const [products, setProducts] = useState<Product[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [units, setUnits] = useState<Unit[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");

  const loadWorkspace = useCallback(
    async (filters?: ProductFilters) => {
      if (!token) return;
      setIsLoading(true);
      setError("");

      try {
        const [categoryList, unitList, productList] = await Promise.all([
          categoryService.getAll(),
          unitService.getAll(),
          productService.getAll(filters),
        ]);

        setCategories(categoryList);
        setUnits(unitList);
        setProducts(mapProducts(productList, categoryList, unitList));
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load workspace");
      } finally {
        setIsLoading(false);
      }
    },
    [token]
  );

  const createProduct = useCallback(
    async (form: ProductFormData) => {
      if (!token) return;
      setError("");

      await productService.create({
        category_id: Number(form.categoryId),
        unit_id: Number(form.unitId),
        name: form.name.trim(),
        sku: form.sku.trim() || null,
        barcode: form.barcode.trim() || null,
        product_type: form.productType,
        purchase_price: Number(form.purchasePrice).toFixed(2),
        selling_price: Number(form.sellingPrice).toFixed(2),
        low_stock_threshold: Number(form.lowStockThreshold).toFixed(3),
        opening_stock: Number(form.stock).toFixed(3),
        variant_group: form.variantGroup.trim() || null,
        variant_label: form.variantLabel.trim() || null,
      });

      await loadWorkspace();
    },
    [token, loadWorkspace]
  );

  const updateProduct = useCallback(
    async (productId: number, form: ProductFormData, currentStock: number) => {
      if (!token) return;
      setError("");

      await productService.update(productId, {
        name: form.name.trim(),
        category_id: Number(form.categoryId),
        unit_id: Number(form.unitId),
        product_type: form.productType,
        sku: form.sku.trim() || null,
        barcode: form.barcode.trim() || null,
        purchase_price: Number(form.purchasePrice).toFixed(2),
        selling_price: Number(form.sellingPrice).toFixed(2),
        low_stock_threshold: Number(form.lowStockThreshold).toFixed(3),
        variant_group: form.variantGroup.trim() || null,
        variant_label: form.variantLabel.trim() || null,
      });

      // Stock is changed through the audited adjustment endpoint (delta based).
      const newStock = Number(form.stock);
      const delta = newStock - currentStock;
      if (delta !== 0) {
        await productService.adjustStock(productId, delta, "Stock updated via product edit");
      }

      await loadWorkspace();
    },
    [token, loadWorkspace]
  );

  const adjustStock = useCallback(
    async (productId: number, quantity: number, reason: string = "Manual adjustment") => {
      if (!token) return;
      setError("");

      await productService.adjustStock(productId, quantity, reason);
      await loadWorkspace();
    },
    [token, loadWorkspace]
  );

  return {
    products,
    categories,
    units,
    isLoading,
    error,
    loadWorkspace,
    createProduct,
    updateProduct,
    adjustStock,
  };
}
