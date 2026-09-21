import { Link } from "react-router-dom";
import { Trash2 } from "lucide-react";
import toast from "react-hot-toast";

import { getApiError } from "../services/api";
import { useCartStore } from "../stores/cartStore";
import { formatINR } from "../utils/format";
import { ProductImage } from "./ProductImage";
import { QuantityStepper } from "./QuantityStepper";

/** Cart lines with quantity controls; shared by the drawer and the /cart page. */
export function CartItemsList({ onNavigate }: { onNavigate?: () => void }) {
  const { items, setProductQty, removeItem } = useCartStore();

  const handleChange = async (productId: number, qty: number) => {
    try {
      await setProductQty(productId, qty);
    } catch (err) {
      toast.error(getApiError(err));
    }
  };

  const handleRemove = async (itemId: number) => {
    try {
      await removeItem(itemId);
      toast.success("Removed from cart");
    } catch (err) {
      toast.error(getApiError(err));
    }
  };

  return (
    <ul className="space-y-3">
      {items.map((item) => (
        <li
          key={item.id}
          className="flex animate-fade-in gap-3 rounded-2xl bg-white p-3 shadow-card ring-1 ring-brand-900/5"
        >
          <Link to={`/products/${item.product_id}`} onClick={onNavigate} className="shrink-0">
            <ProductImage
              src={item.image_url}
              alt={item.name}
              fit="cover"
              className="h-20 w-20 rounded-xl bg-brand-50/60"
            />
          </Link>
          <div className="flex min-w-0 flex-1 flex-col">
            <div className="flex items-start justify-between gap-2">
              <Link
                to={`/products/${item.product_id}`}
                onClick={onNavigate}
                className="line-clamp-2 text-sm font-semibold text-ink hover:text-brand-700"
              >
                {item.name}
              </Link>
              <button
                type="button"
                onClick={() => handleRemove(item.id)}
                aria-label={`Remove ${item.name}`}
                className="-mr-1 -mt-1 flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-slate-400 transition hover:bg-rose-50 hover:text-rose-600"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
            <p className="text-xs text-slate-500">
              {formatINR(item.unit_price)} / {item.unit_symbol || "unit"}
            </p>
            <div className="mt-auto flex flex-wrap items-center justify-between gap-2 pt-2">
              <QuantityStepper
                size="sm"
                quantity={Number(item.quantity)}
                step={item.unit_symbol === "kg" ? 0.5 : 1}
                label={item.name}
                onChange={(q) => handleChange(item.product_id, q)}
              />
              <span className="text-base font-extrabold tabular-nums text-ink">
                {formatINR(item.line_total)}
              </span>
            </div>
          </div>
        </li>
      ))}
    </ul>
  );
}
