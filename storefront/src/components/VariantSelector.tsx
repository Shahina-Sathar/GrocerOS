/**
 * Picks which size of a product the shopper wants.
 *
 * Pills up to `PILL_LIMIT` sizes, so every option and the act of switching are
 * one tap — a dropdown hides the range behind an extra tap and makes comparing
 * prices awkward on a phone. Past that many, pills wrap into a mess and a plain
 * `<select>` is the better control.
 *
 * Sold-out sizes stay visible but disabled: knowing the 500g exists and is out
 * of stock is more useful than it silently vanishing.
 */
import type { Product } from "../types";
import { formatINR } from "../utils/format";

const PILL_LIMIT = 4;

interface VariantSelectorProps {
  variants: Product[];
  selected: Product;
  onSelect: (variant: Product) => void;
  /** Names the group for screen readers, e.g. "Milma Ghee". */
  label: string;
}

const priceOf = (p: Product) =>
  p.is_clearance && p.clearance_price != null ? p.clearance_price : p.selling_price;

export function VariantSelector({ variants, selected, onSelect, label }: VariantSelectorProps) {
  if (variants.length < 2) return null;

  if (variants.length > PILL_LIMIT) {
    return (
      <label className="block">
        <span className="sr-only">Size of {label}</span>
        <select
          value={selected.id}
          onChange={(e) => {
            const next = variants.find((v) => v.id === Number(e.target.value));
            if (next) onSelect(next);
          }}
          className="w-full rounded-xl border border-slate-200 bg-white px-2.5 py-2 text-sm font-semibold text-ink focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-200"
        >
          {variants.map((v) => (
            <option key={v.id} value={v.id} disabled={Number(v.current_stock) <= 0}>
              {v.variant_label} — {formatINR(priceOf(v))}
              {Number(v.current_stock) <= 0 ? " (out of stock)" : ""}
            </option>
          ))}
        </select>
      </label>
    );
  }

  return (
    <div role="group" aria-label={`Size of ${label}`} className="flex flex-wrap gap-1.5">
      {variants.map((v) => {
        const isSelected = v.id === selected.id;
        const soldOut = Number(v.current_stock) <= 0;
        return (
          <button
            key={v.id}
            type="button"
            onClick={() => onSelect(v)}
            disabled={soldOut}
            aria-pressed={isSelected}
            title={soldOut ? `${v.variant_label} — out of stock` : undefined}
            className={`min-h-[32px] rounded-pill px-2.5 py-1 text-xs font-bold transition ${
              isSelected
                ? "bg-brand-700 text-white shadow-soft"
                : soldOut
                  ? "bg-slate-50 text-slate-300 line-through"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
            }`}
          >
            {v.variant_label}
          </button>
        );
      })}
    </div>
  );
}
