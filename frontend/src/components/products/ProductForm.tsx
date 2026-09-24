import { ProductFormData, ProductType } from "../../types/product";
import { Category } from "../../types/category";
import { Unit } from "../../types/unit";
import { Button } from "../ui/Button";
import { Input, Select } from "../ui/Input";

interface ProductFormProps {
  form: ProductFormData;
  categories: Category[];
  units: Unit[];
  isSubmitting: boolean;
  /** Group names already in use, offered as suggestions to avoid typos. */
  existingGroups: string[];
  onChange: (form: ProductFormData) => void;
  onSubmit: () => void;
}

export function ProductForm({
  form,
  categories,
  units,
  isSubmitting,
  existingGroups,
  onChange,
  onSubmit,
}: ProductFormProps) {
  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSubmit();
  };

  const update = (patch: Partial<ProductFormData>) => onChange({ ...form, ...patch });

  return (
    <form className="rounded-md border border-slate-200 bg-white p-4" onSubmit={handleSubmit}>
      <h2 className="text-base font-semibold">New Product</h2>
      <div className="mt-4 grid gap-3">
        <Input
          label="Name"
          value={form.name}
          onChange={(e) => update({ name: e.target.value })}
          required
          placeholder="Product name"
        />

        <Select
          label="Category"
          value={form.categoryId}
          onChange={(v) => update({ categoryId: v })}
        >
          {categories.length === 0 && <option value="">No categories</option>}
          {categories.map((cat) => (
            <option key={cat.id} value={cat.id}>
              {cat.name}
            </option>
          ))}
        </Select>

        <div className="grid gap-3 sm:grid-cols-2">
          <Select
            label="Unit"
            value={form.unitId}
            onChange={(v) => update({ unitId: v })}
          >
            {units.length === 0 && <option value="">No units</option>}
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
            label="Opening stock"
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

        {/* Sizes of one shopper-facing product. The shop lists each size as its
            own product (right for stock and billing), but a shopper wants to see
            "Milma Ghee" once and pick a size. Filling both fields does that.
            The datalist offers groups already in use, because a typo here would
            quietly split a group into two cards. */}
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <Input
              label="Groups with (optional)"
              list="variant-group-names"
              value={form.variantGroup}
              onChange={(e) => update({ variantGroup: e.target.value })}
              placeholder="e.g. Milma Ghee"
            />
            <datalist id="variant-group-names">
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

        <Button
          type="submit"
          loading={isSubmitting}
          disabled={isSubmitting || categories.length === 0 || units.length === 0 || !form.name.trim()}
        >
          Add Product
        </Button>
      </div>
    </form>
  );
}
