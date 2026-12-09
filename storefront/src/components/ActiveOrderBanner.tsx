import { Link, useLocation } from "react-router-dom";
import { ChevronRight, PackageSearch } from "lucide-react";

import { useTrackedOrders } from "../hooks/useTrackedOrders";

/**
 * A strip under the header while an order is on its way.
 *
 * The order page is where the detail lives, but a shopper who has closed that
 * tab has no reason to think to go back to it — so the shop itself has to carry
 * the reminder. This is that reminder: one line, the stage it has reached, and
 * a way through.
 *
 * Hidden on the order pages themselves, where it would only repeat what the
 * page already says in full.
 */
export function ActiveOrderBanner() {
  const { pathname } = useLocation();
  const { active } = useTrackedOrders();

  const onOrderPages = pathname.startsWith("/order") || pathname.startsWith("/t/");
  if (onOrderPages || active.length === 0) return null;

  // The oldest unfinished order: the one that has been waiting longest is the
  // one the shopper is most likely wondering about.
  const order = active[active.length - 1];
  const stage = order.delivery_status_label ?? "Order placed";

  return (
    <div className="border-b border-brand-900/10 bg-brand-50">
      <Link
        to={`/order/${order.reference}`}
        className="page flex min-h-[44px] items-center gap-3 py-2 text-sm transition hover:bg-brand-100/60"
      >
        <span className="relative flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand-700 text-white">
          <PackageSearch className="h-4 w-4" aria-hidden />
          {/* A quiet pulse, so a glance at the shop shows something is moving. */}
          <span className="absolute inset-0 animate-ping rounded-full bg-brand-500 opacity-40" />
        </span>
        <span className="min-w-0 flex-1 truncate">
          <span className="font-bold text-brand-900">Order #{order.reference}</span>
          <span className="text-brand-800"> · {stage}</span>
          {active.length > 1 && (
            <span className="text-brand-700"> (+{active.length - 1} more)</span>
          )}
        </span>
        <span className="flex shrink-0 items-center gap-0.5 font-bold text-brand-800">
          Track <ChevronRight className="h-4 w-4" aria-hidden />
        </span>
      </Link>
    </div>
  );
}
