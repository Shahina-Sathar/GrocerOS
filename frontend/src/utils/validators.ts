import { ProductFormData, ProductType } from "../types/product";

export function validateProductForm(form: ProductFormData): string | null {
  if (!form.name.trim()) {
    return "Product name is required";
  }
  if (!form.categoryId) {
    return "Category is required";
  }
  if (!form.unitId) {
    return "Unit is required";
  }
  if (Number(form.purchasePrice) < 0) {
    return "Purchase price must be non-negative";
  }
  if (Number(form.sellingPrice) < 0) {
    return "Selling price must be non-negative";
  }
  if (Number(form.stock) < 0) {
    return "Opening stock must be non-negative";
  }
  if (Number(form.lowStockThreshold) < 0) {
    return "Low stock threshold must be non-negative";
  }
  return null;
}

export function validateStockAdjustment(
  currentStock: number,
  quantityChange: number
): string | null {
  if (quantityChange === 0) {
    return "Quantity change cannot be zero";
  }
  if (currentStock + quantityChange < 0) {
    return "Stock cannot go below zero";
  }
  return null;
}

export function clamp(value: number, min: number, max: number): number {
  return Math.min(Math.max(value, min), max);
}

export function isDecimalUnit(unitSymbol: string): boolean {
  const decimalUnits = ["kg", "g", "l", "ml", "oz"];
  return decimalUnits.includes(unitSymbol.toLowerCase());
}
