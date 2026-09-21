import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, ShieldCheck, ShoppingCart } from "lucide-react";

import { CartItemsList } from "../components/CartItemsList";
import { EmptyState } from "../components/EmptyState";
import { useCartStore } from "../stores/cartStore";
import { formatINR } from "../utils/format";

export function CartPage() {
  const navigate = useNavigate();
  const { items, subtotal, itemCount } = useCartStore();

  if (items.length === 0) {
    return (
      <div className="page max-w-xl">
        <EmptyState
          icon={<ShoppingCart className="h-8 w-8" />}
          title="Your cart is empty"
          subtitle="Add some fresh groceries and they'll show up here."
          action={
            <Link to="/shop" className="btn-primary mt-2">
              Browse products
            </Link>
          }
        />
      </div>
    );
  }

  return (
    <div className="page max-w-5xl py-8">
      <h1 className="font-display text-3xl font-semibold sm:text-4xl">Your cart</h1>
      <p className="mt-1 text-sm text-slate-600">
        {itemCount} item{itemCount === 1 ? "" : "s"} · Pay via UPI at checkout
      </p>

      <div className="mt-6 grid items-start gap-6 lg:grid-cols-[1fr_340px]">
        <CartItemsList />
        <aside className="card p-5 lg:sticky lg:top-[calc(var(--header-h)+1.5rem)]">
          <h2 className="text-sm font-bold uppercase tracking-wide text-slate-500">Order summary</h2>
          <div className="mt-4 flex items-baseline justify-between">
            <span className="text-sm font-semibold text-slate-600">Subtotal</span>
            <span className="text-2xl font-extrabold tabular-nums">{formatINR(subtotal)}</span>
          </div>
          <p className="mt-1 text-xs text-slate-500">Delivery details and final confirmation at checkout.</p>
          <button type="button" onClick={() => navigate("/checkout")} className="btn-accent mt-5 w-full text-base">
            Proceed to checkout <ArrowRight className="h-4 w-4" />
          </button>
          <p className="mt-3 flex items-center justify-center gap-1.5 text-xs text-slate-500">
            <ShieldCheck className="h-3.5 w-3.5 text-brand-600" aria-hidden /> Secure UPI payment
          </p>
        </aside>
      </div>
    </div>
  );
}
