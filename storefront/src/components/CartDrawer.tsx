import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, ShieldCheck, ShoppingBag, X } from "lucide-react";

import { useDialog } from "../hooks/useDialog";
import { useCartStore } from "../stores/cartStore";
import { formatINR } from "../utils/format";
import { CartItemsList } from "./CartItemsList";

export function CartDrawer() {
  const navigate = useNavigate();
  const open = useCartStore((s) => s.drawerOpen);
  const setOpen = useCartStore((s) => s.setDrawerOpen);
  const items = useCartStore((s) => s.items);
  const itemCount = useCartStore((s) => s.itemCount);
  const subtotal = useCartStore((s) => s.subtotal);
  const close = () => setOpen(false);
  const panelRef = useDialog<HTMLDivElement>(open, close);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50" role="presentation">
      <div className="absolute inset-0 animate-fade-in bg-brand-950/50 backdrop-blur-sm" onClick={close} />
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="cart-drawer-title"
        className="absolute inset-y-0 right-0 flex w-full max-w-md animate-slide-in flex-col bg-cream shadow-2xl"
      >
        <div className="flex items-center justify-between border-b border-brand-900/10 bg-white px-5 py-4">
          <div>
            <h2 id="cart-drawer-title" className="font-display text-2xl font-semibold">
              Your cart
            </h2>
            <p className="text-xs font-medium text-slate-500">
              {itemCount} item{itemCount === 1 ? "" : "s"}
            </p>
          </div>
          <button
            type="button"
            onClick={close}
            aria-label="Close cart"
            className="flex h-11 w-11 items-center justify-center rounded-full ring-1 ring-brand-900/10 transition hover:bg-brand-50"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {items.length === 0 ? (
          <div className="flex flex-1 flex-col items-center justify-center gap-3 px-8 text-center">
            <div className="flex h-20 w-20 items-center justify-center rounded-full bg-brand-100 text-brand-700">
              <ShoppingBag className="h-9 w-9" />
            </div>
            <p className="font-display text-xl font-semibold">Your cart is empty</p>
            <p className="text-sm text-slate-500">Add fresh groceries and they'll appear here.</p>
            <Link to="/shop" onClick={close} className="btn-primary mt-2">
              Start shopping
            </Link>
          </div>
        ) : (
          <>
            <div className="flex-1 overflow-y-auto px-4 py-4">
              <CartItemsList onNavigate={close} />
            </div>
            <div className="border-t border-brand-900/10 bg-white px-5 pb-[max(1.25rem,env(safe-area-inset-bottom))] pt-4">
              <div className="flex items-baseline justify-between">
                <span className="text-sm font-semibold text-slate-600">Subtotal</span>
                <span className="text-2xl font-extrabold tabular-nums">{formatINR(subtotal)}</span>
              </div>
              <p className="mt-1 text-xs text-slate-500">Delivery details and final confirmation at checkout.</p>
              <button
                type="button"
                onClick={() => {
                  close();
                  navigate("/checkout");
                }}
                className="btn-accent mt-4 w-full text-base"
              >
                Checkout &amp; pay via UPI <ArrowRight className="h-4 w-4" />
              </button>
              <p className="mt-3 flex items-center justify-center gap-1.5 text-xs text-slate-500">
                <ShieldCheck className="h-3.5 w-3.5 text-brand-600" aria-hidden /> Secure UPI payment
              </p>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
