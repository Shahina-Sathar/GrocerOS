import { Link } from "react-router-dom";
import { MessageCircle, PackageSearch, Phone, ShoppingBag, Store } from "lucide-react";

import { useStorefront } from "../hooks/useStorefront";
import { useTrackedOrders } from "../hooks/useTrackedOrders";
import { useCartStore } from "../stores/cartStore";
import { formatINR } from "../utils/format";
import { telHref, whatsappHref } from "../utils/contact";

/** Sticky bottom bar on phones: Call · WhatsApp · (Order) · Cart. */
export function MobileActionBar() {
  const { data: store } = useStorefront();
  const { active: activeOrders } = useTrackedOrders();
  const itemCount = useCartStore((s) => s.itemCount);
  const subtotal = useCartStore((s) => s.subtotal);
  const setDrawerOpen = useCartStore((s) => s.setDrawerOpen);
  const tel = telHref(store);
  const wa = whatsappHref(store);

  const side =
    "flex h-full min-w-[64px] flex-col items-center justify-center gap-0.5 rounded-2xl px-3 text-[11px] font-bold text-brand-900 transition active:scale-95 hover:bg-brand-50";

  return (
    <nav
      aria-label="Quick actions"
      className="fixed inset-x-0 bottom-0 z-40 border-t border-brand-900/10 bg-white/95 backdrop-blur-lg md:hidden"
      style={{ paddingBottom: "env(safe-area-inset-bottom)" }}
    >
      <div className="flex h-[var(--mobile-bar-h)] items-stretch gap-1 px-2 py-2">
        {tel ? (
          <a href={tel} className={side}>
            <Phone className="h-5 w-5" aria-hidden /> Call
          </a>
        ) : (
          <Link to="/" className={side}>
            <Store className="h-5 w-5" aria-hidden /> Home
          </Link>
        )}
        {wa && (
          <a href={wa} target="_blank" rel="noopener noreferrer" className={`${side} text-[#0F7A3F]`}>
            <MessageCircle className="h-5 w-5" aria-hidden /> WhatsApp
          </a>
        )}
        {/* Only while something is on its way. This bar is four buttons wide at
            most on a small phone, so a permanent fifth would squeeze the cart -
            and with no order to follow there would be nothing behind it. */}
        {activeOrders.length > 0 && (
          <Link
            to={`/order/${activeOrders[activeOrders.length - 1].reference}`}
            className={`${side} relative`}
            aria-label={`Track order ${activeOrders[activeOrders.length - 1].reference}`}
          >
            <PackageSearch className="h-5 w-5" aria-hidden /> Order
            {activeOrders.length > 1 && (
              <span className="absolute right-1.5 top-1.5 flex h-4 min-w-[1rem] items-center justify-center rounded-full bg-accent-400 px-1 text-[10px] font-extrabold text-brand-950">
                {activeOrders.length}
              </span>
            )}
          </Link>
        )}
        <button
          type="button"
          onClick={() => setDrawerOpen(true)}
          aria-label={`Open cart, ${itemCount} item${itemCount === 1 ? "" : "s"}`}
          className="ml-auto flex flex-1 items-center justify-between gap-2 rounded-2xl bg-brand-700 px-4 text-white shadow-soft transition active:scale-[0.98]"
        >
          <span className="flex items-center gap-2 text-sm font-bold">
            <span className="relative">
              <ShoppingBag className="h-5 w-5" aria-hidden />
              {itemCount > 0 && (
                <span className="absolute -right-2 -top-2 flex h-4 min-w-[1rem] items-center justify-center rounded-full bg-accent-400 px-1 text-[10px] font-extrabold text-brand-950">
                  {itemCount}
                </span>
              )}
            </span>
            {itemCount > 0 ? "View cart" : "Cart"}
          </span>
          {itemCount > 0 && <span className="text-sm font-extrabold tabular-nums">{formatINR(subtotal)}</span>}
        </button>
      </div>
    </nav>
  );
}
