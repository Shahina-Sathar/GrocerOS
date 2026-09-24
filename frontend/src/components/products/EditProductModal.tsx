import { useEffect, useState } from "react";
import { Modal } from "../ui/Modal";
import { Button } from "../ui/Button";
import { Input, Select } from "../ui/Input";
import { Product, ProductFormData, ProductType } from "../../types/product";
import { Category } from "../../types/category";
import { Unit } from "../../types/unit";

interface EditProductModalProps {
  isOpen: boolean;
  onClose: () => void;
  product: Product;
  categories: Category[];
  units: Unit[];
  /** Group names already in use, offered as suggestions to avoid typos. */
  existingGroups: string[];
  onSubmit: (productId: number, form: ProductFormData, currentStock: number) => Promise<void>;
}

export function EditProductModal({
  isOpen,
  onClose,
  product,
  categories,
  units,
  existingGroups,
  onSubmit,
}: EditProductModalProps) {
  const [form, setForm] = useState<ProductFormData | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (isOpen) {
      setForm({
        name: product.name,
        categoryId: product.categoryId.toString(),
        unitId: product.unitId.toString(),
        productType: product.productType,
        sku: product.sku ?? "",
        barcode: product.barcode ?? "",
        stock: product.stock.toString(),
        lowStockThreshold: product.lowStockThreshold.toString(),
        purchasePrice: product.purchasePrice.toString(),
        sellingPrice: product.sellingPrice.toString(),
        variantGroup: product.variantGroup ?? "",
        variantLabel: product.variantLabel ?? "",
      });
      setError("");
      setIsSubmitting(false);
    }
  }, [isOpen, product]);

  if (!form) return null;

  const update = (patch: Partial<ProductFormData>) => setForm({ ...form, ...patch });

  const handleSubmit = async () => {
    if (!form.name.trim() || !form.categoryId || !form.unitId) return;
    setIsSubmitting(true);
    setError("");
    try {
      await onSubmit(product.id, form, product.stock);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update product");
      setIsSubmitting(false);
    }
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={`Edit Product: ${product.name}`}>
      <div className="grid gap-3">
        {error && (
          <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">
            {error}
          </div>
        )}

        <Input
          label="Name"
          value={form.name}
          onChange={(e) => update({ name: e.target.value })}
          required
        />

        <Select label="Category" value={form.categoryId} onChange={(v) => update({ categoryId: v })}>
          {categories.map((cat) => (
            <option key={cat.id} value={cat.id}>
              {cat.name}
            </option>
          ))}
        </Select>

        <div className="grid gap-3 sm:grid-cols-2">
          <Select label="Unit" value={form.unitId} onChange={(v) => update({ unitId: v })}>
            {units.map((u) => (
              <option key={u.id} value={u.id}>
                {u.name} ({u.symbol})
              </option>
            ))}
          </Select>

          <label className="text-sm">
            <span className="text-slate-600">Type</span>
            <select
              className="mt-1 h-11 w-full rounded-md border border-slate-300 bg-white px-3 text-base sm:h-10 sm:text-sm"
              value={form.productType}
              onChange={(e) => update({ productType: e.target.value as ProductType })}
            >
              <option value="packaged">Packaged</option>
              <option value="loose">Loose</option>
            </select>
          </label>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <Input label="SKU" value={form.sku} onChange={(e) => update({ sku: e.target.value })} />
          <Input
            label="Barcode"
            value={form.barcode}
            onChange={(e) => update({ barcode: e.target.value })}
          />
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <Input
            label="Stock (absolute)"
            type="number"
            min="0"
            step="0.001"
            value={form.stock}
            onChange={(e) => update({ stock: e.target.value })}
          />
          <Input
            label="Low stock threshold"
            type="number"
            min="0"
            step="0.001"
            value={form.lowStockThreshold}
            onChange={(e) => update({ lowStockThreshold: e.target.value })}
          />
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <Input
            label="Purchase price"
            type="number"
            min="0"
            step="0.01"
            value={form.purchasePrice}
            onChange={(e) => update({ purchasePrice: e.target.value })}
          />
          <Input
            label="Selling price"
            type="number"
            min="0"
            step="0.01"
            value={form.sellingPrice}
            onChange={(e) => update({ sellingPrice: e.target.value })}
          />
        </div>

        {/* Sizes of one shopper-facing product — see ProductForm for why both
            fields are needed and why the group name is suggested, not typed. */}
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <Input
              label="Groups with (optional)"
              list="edit-variant-group-names"
              value={form.variantGroup}
              onChange={(e) => update({ variantGroup: e.target.value })}
              placeholder="e.g. Milma Ghee"
            />
            <datalist id="edit-variant-group-names">
              {existingGroups.map((g) => (
                <option key={g} value={g} />
              ))}
            </datalist>
          </div>
          <Input
            label="Size label"
            value={form.variantLabel}
            onChange={(e) => update({ variantLabel: e.target.value })}
            placeholder="e.g. 200g"
          />
        </div>
        {form.variantGroup.trim() !== "" && form.variantLabel.trim() === "" && (
          <p className="-mt-1 text-xs text-amber-700">
            Add a size label too — a group needs both, so this stays its own product until you do.
          </p>
        )}

        <div className="flex justify-end gap-2 pt-1">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button
            onClick={handleSubmit}
            loading={isSubmitting}
            disabled={!form.name.trim() || !form.categoryId || !form.unitId}
          >
            Save
          </Button>
        </div>
      </div>
    </Modal>
  );
}