export type ProductType = "loose" | "packaged";

export interface ApiProduct {
  id: number;
  store_id: number;
  category_id: number;
  unit_id: number;
  name: string;
  sku: string | null;
  barcode: string | null;
  product_type: ProductType;
  purchase_price: string;
  selling_price: string;
  low_stock_threshold: string;
  is_active: boolean;
  inventory: { current_stock: string } | null;
  is_clearance?: boolean;
  clearance_price?: string | null;
  clearance_discount_percent?: string | null;
  clearance_image_url?: string | null;
  clearance_description?: string | null;
  synced_to_whatsapp?: boolean;
}

export interface Product {
  id: number;
  name: string;
  sku: string | null;
  barcode: string | null;
  category: string;
  categoryId: number;
  unit: string;
  unitId: number;
  productType: ProductType;
  stock: number;
  lowStockThreshold: number;
  purchasePrice: number;
  sellingPrice: number;
  // Clearance
  isClearance?: boolean;
  clearancePrice?: number | null;
  clearanceDiscountPercent?: number | null;
  clearanceImageUrl?: string | null;
  clearanceDescription?: string | null;
  syncedToWhatsapp?: boolean;
}

export interface ProductFormData {
  name: string;
  categoryId: string;
  unitId: string;
  productType: ProductType;
  sku: string;
  barcode: string;
  stock: string;
  lowStockThreshold: string;
  purchasePrice: string;
  sellingPrice: string;
}

export interface ProductCreate {
  category_id: number;
  unit_id: number;
  name: string;
  sku: string | null;
  barcode: string | null;
  product_type: ProductType;
  purchase_price: string;
  selling_price: string;
  low_stock_threshold: string;
  opening_stock: string;
}

export interface ProductUpdate {
  name?: string;
  category_id?: number;
  unit_id?: number;
  sku?: string | null;
  barcode?: string | null;
  product_type?: ProductType;
  purchase_price?: string;
  selling_price?: string;
  low_stock_threshold?: string;
  is_active?: boolean;
}

export interface StockAdjustment {
  quantity_change: number;
  reason: string;
}

export interface ProductFilters {
  search?: string;
  low_stock_only?: boolean;
  include_inactive?: boolean;
}
