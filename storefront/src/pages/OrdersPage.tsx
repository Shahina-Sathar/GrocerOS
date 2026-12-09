import { Link } from "react-router-dom";
import { ChevronRight, PackageSearch, ShoppingBag } from "lucide-react";

import { OrderTimeline } from "../components/OrderTimeline";
import { isOrderFinished, useTrackedOrders } from "../hooks/useTrackedOrders";
import type { Order } from "../types";
import { formatINR } from "../utils/format";

/**
 * The shopper's way back to an order after closing the tab.
 *
 * Everything here comes out of this browser's own storage — there is no login,
 * so there is no server-side notion of "my orders". That is also the honest
 * limit of the page, and it says so at the bottom: an order placed on another
 * phone is reachable only through the link in its WhatsApp message.
 */
export function OrdersPage() {
  const { orders, isLoading, trackedCount } = useTrackedOrders();

  if (trackedCount === 0) return <NoOrders />;

  if (isLoading && orders.length === 0) {
    return (
      <div className="page max-w-xl py-10">
        <h1 className="font-display text-3xl font-semibold">My orders</h1>
        <div className="mt-6 space-y-4">
          {Array.from({ length: Math.min(trackedCount, 2) }).map((_, i) => (
            <div key={i} className="card h-40 animate-pulse bg-slate-100" />
          ))}
        </div>
      </div>
    );
  }

  // Every token was rejected — the orders are gone server-side, or this is a
  // copied link. Showing an empty page with no explanation would read as a bug.
  if (orders.length === 0) return <NoOrders unreachable />;

  const active = orders.filter((o) => !isOrderFinished(o));
  const past = orders.filter(isOrderFinished);

  return (
    <div className="page max-w-xl py-10">
      <h1 className="font-display text-3xl font-semibold">My orders</h1>

      {active.length > 0 && (
        <section className="mt-6">
          <h2 className="text-sm font-bold uppercase tracking-wide text-slate-500">
            On its way
          </h2>
          <div className="mt-3 space-y-4">
            {active.map((order) => (
              <OrderCard key={order.reference} order={order} expanded />
            ))}
          </div>
        </section>
      )}

      {past.length > 0 && (
        <section className="mt-8">
          <h2 className="text-sm font-bold uppercase tracking-wide text-slate-500">
            Completed
          </h2>
          <div className="mt-3 space-y-3">
            {past.map((order) => (
              <OrderCard key={order.reference} order={order} />
            ))}
          </div>
        </section>
      )}

      <p className="mt-8 rounded-2xl bg-slate-50 p-4 text-xs leading-relaxed text-slate-500">
        These are the orders placed from this device. Ordering doesn't need an
        account, so an order placed on another phone won't appear here — open the
        link in its WhatsApp message instead.
      </p>
    </div>
  );
}

function OrderCard({ order, expanded = false }: { order: Order; expanded?: boolean }) {
  const steps = order.timeline ?? [];
  const stage = order.delivery_status_label ?? "Order placed";
  const cancelled = order.delivery_status === "cancelled";

  return (
    <div className="card p-5">
      <Link
        to={`/order/${order.reference}`}
        className="flex items-start justify-between gap-3 rounded-xl"
      >
        <div className="min-w-0">
          <p className="font-bold text-slate-900">Order #{order.reference}</p>
          <p
            className={`mt-0.5 text-sm font-semibold ${
              cancelled ? "text-red-600" : "text-brand-700"
            }`}
          >
            {stage}
          </p>
          {order.payment_method === "cod" && !isOrderFinished(order) && (
            <p className="mt-1 text-xs text-slate-500">
              Pay {formatINR(order.total_amount)} on delivery
            </p>
          )}
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <span className="font-extrabold tabular-nums text-slate-900">
            {formatINR(order.total_amount)}
          </span>
          <ChevronRight className="h-4 w-4 text-slate-400" aria-hidden />
        </div>
      </Link>

      {/* Only the orders still moving show their stages here. For a finished
          one the single line above is the whole story, and five ticks would
          push the list the shopper is scanning off the screen. */}
      {expanded && steps.length > 0 && (
        <div className="mt-4 border-t border-slate-100 pt-4">
          <OrderTimeline steps={steps} />
        </div>
      )}
    </div>
  );
}

function NoOrders({ unreachable = false }: { unreachable?: boolean }) {
  return (
    <div className="page max-w-md py-16 text-center">
      <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-brand-50 text-brand-600">
        <PackageSearch className="h-8 w-8" aria-hidden />
      </div>
      <h1 className="mt-4 font-display text-2xl font-semibold">
        {unreachable ? "We couldn't find those orders" : "No orders yet"}
      </h1>
      <p className="mt-2 text-sm leading-relaxed text-slate-500">
        {unreachable
          ? "They may have been completed a while ago. If you're expecting an order, open the link in its WhatsApp message."
          : "Once you place an order, you can follow it here — from the store accepting it to it reaching your door."}
      </p>
      <Link to="/" className="btn-primary mt-6">
        <ShoppingBag className="h-4 w-4" aria-hidden /> Start shopping
      </Link>
    </div>
  );
}
