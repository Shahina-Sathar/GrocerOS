import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Plus } from "lucide-react";
import toast from "react-hot-toast";

import { getApiError } from "../services/api";
import { useCartStore } from "../stores/cartStore";
import { formatINR } from "../utils/format";
import { defaultVariant, variantImage, type ProductGroup } from "../utils/variants";
import { ProductImage } from "./ProductImage";
import { QuantityStepper } from "./QuantityStepper";
import { VariantSelector } from "./VariantSelector";

interface ProductCardProps {
  /** One shopper-facing product. Ungrouped products arrive as a group of one. */
  group: ProductGroup;
  /** Cart quantities by product id, so each size shows its own count. */
  qtyByProduct: Map<number, number>;
}

export function ProductCard({ group, qtyByProduct }: ProductCardProps) {
  const addItem = useCartStore((s) => s.addItem);
  const setProductQty = useCartStore((s) => s.setProductQty);

  const [selected, setSelected] = useState(() => defaultVariant(group));

  // The catalogue refetches on search and category changes, so the group's
  // sizes (and their stock) can be replaced under us. Re-pick if the selected
  // size is no longer among them.
  useEffect(() => {
    if (!group.variants.some((v) => v.id === selected.id)) {
      setSelected(defaultVariant(group));
    }
  }, [group, selected.id]);

  const product = group.variants.find((v) => v.id === selected.id) ?? selected;
  const inCartQty = qtyByProduct.get(product.id) ?? 0;

  const stock = Number(product.current_stock);
  const outOfStock = stock <= 0;
  const lowStock = !outOfStock && stock <= 5;
  const onSale = product.is_clearance && product.clearance_price != null;
  const price = onSale ? product.clearance_price! : product.selling_price;
  const step = product.allows_decimal ? 0.5 : 1;
  const discount = Math.round(Number(product.clearance_discount_percent || 0));

  const handleAdd = async () => {
    try {
      const added = await addItem(product.id, step, product.name);
      if (added) toast.success(`Added ${product.name}`);
    } catch (err) {
      toast.error(getApiError(err));
    }
  };

  const handleChange = async (qty: number) => {
    try {
      await setProductQty(product.id, qty);
    } catch (err) {
      toast.error(getApiError(err));
    }
  };

  return (
    <article className="group relative flex h-full flex-col overflow-hidden rounded-card bg-white shadow-card ring-1 ring-brand-900/5 transition duration-300 hover:-translate-y-1 hover:shadow-lift">
      <Link
        to={`/products/${product.id}`}
        className="relative block overflow-hidden bg-gradient-to-b from-brand-50/70 to-white"
        aria-label={group.title}
      >
        <ProductImage
          src={variantImage(group, product)}
          alt={group.title}
          fit="cover"
          className="aspect-square w-full transition duration-500 group-hover:scale-105"
        />
        {onSale && discount > 0 && (
          <span className="absolute left-3 top-3 rounded-pill bg-accent-400 px-2.5 py-1 text-[11px] font-extrabold text-brand-950 shadow-sm">
            {discount}% OFF
          </span>
        )}
        {outOfStock && (
          <div className="absolute inset-0 flex items-center justify-center bg-white/70 backdrop-blur-[2px]">
            <span className="rounded-pill bg-slate-800 px-4 py-1.5 text-xs font-bold text-white">
              Out of stock
            </span>
          </div>
        )}
      </Link>

      <div className="flex flex-1 flex-col gap-1 p-3 sm:p-4">
        <p className="text-[11px] font-bold uppercase tracking-wider text-brand-600">
          {product.category_name}
        </p>
        <h3 className="line-clamp-2 min-h-[2.5rem] font-sans text-sm font-semibold leading-snug text-ink">
          <Link to={`/products/${product.id}`} className="transition hover:text-brand-700">
            {group.title}
          </Link>
        </h3>
        {/* The unit is redundant once a size is on the button — "Gram" above a
            row reading 50g/100g/200g just adds noise. The low-stock warning is
            about the chosen size, so it stays either way. */}
        <p className="text-xs text-slate-500">
          {group.isGrouped ? "" : product.unit_name || "unit"}
          {lowStock && (
            <span className={`font-semibold text-accent-700 ${group.isGrouped ? "" : "ml-1.5"}`}>
              {group.isGrouped ? "" : "· "}Only {stock} left
            </span>
          )}
        </p>

        {group.isGrouped && (
          <div className="pt-1.5">
            <VariantSelector
              variants={group.variants}
              selected={product}
              onSelect={setSelected}
              label={group.title}
            />
          </div>
        )}

        <div className="mt-auto flex flex-wrap items-end justify-between gap-2 pt-2">
          <div className="flex flex-col leading-none">
            {onSale && (
              <span className="mb-1 text-xs text-slate-400 line-through">
                {formatINR(product.selling_price)}
              </span>
            )}
            <span className="text-lg font-extrabold tabular-nums text-ink sm:text-xl">{formatINR(price)}</span>
          </div>

          {outOfStock ? null : inCartQty > 0 ? (
            <QuantityStepper
              size="sm"
              min={0}
              quantity={inCartQty}
              step={step}
              label={product.name}
              onChange={handleChange}
            />
          ) : (
            <button
              type="button"
              onClick={handleAdd}
              aria-label={`Add ${product.name} to cart`}
              className="inline-flex h-11 min-w-[44px] items-center justify-center gap-1 rounded-pill bg-brand-700 px-3.5 text-sm font-bold text-white shadow-soft transition hover:bg-brand-800 active:scale-95"
            >
              <Plus className="h-4 w-4" strokeWidth={3} /> Add
            </button>
          )}
        </div>
      </div>
    </article>
  );
}
