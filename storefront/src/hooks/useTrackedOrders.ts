import { useQueries } from "@tanstack/react-query";

import { storefrontApi } from "../services/storefrontApi";
import { useCartStore } from "../stores/cartStore";
import type { Order } from "../types";

/** Stages after which there is nothing left to follow. */
const FINISHED = new Set(["delivered", "cancelled"]);

/** How often an unfinished order is re-checked, in ms. */
const POLL_MS = 30_000;

export function isOrderFinished(order: Order | undefined): boolean {
  return !!order && FINISHED.has(order.delivery_status ?? "");
}

/**
 * Every order this browser remembers, with its current status.
 *
 * One query per order, sharing react-query's cache with the order page, so
 * opening an order the banner is already watching costs no extra request.
 *
 * Only unfinished orders poll. A delivered order is a fact that cannot change,
 * and the shop runs on a 1GB VM where the sweep for abandoned carts happens
 * inside these very requests — so polling orders nobody is waiting for is not
 * free.
 */
export function useTrackedOrders() {
  const orders = useCartStore((s) => s.orders);

  const results = useQueries({
    queries: (orders ?? []).map(({ ref, token }) => ({
      queryKey: ["order", ref],
      queryFn: () => storefrontApi.getOrder(ref, token),
      // The order page uses the same key, so a stale-but-present order shows
      // instantly on navigation and refreshes behind the scenes.
      staleTime: 10_000,
      refetchInterval: (query: { state: { data?: Order } }) =>
        isOrderFinished(query.state.data) ? false : POLL_MS,
      // A token that no longer resolves (an order purged server-side, or a
      // tampered link) returns 404. Retrying that just burns requests.
      retry: false,
    })),
  });

  const loaded = results
    .map((r) => r.data)
    .filter((order): order is Order => !!order);

  return {
    /** Known orders, most recent first — the order the store keeps them in. */
    orders: loaded,
    /** Orders still worth following. */
    active: loaded.filter((order) => !isOrderFinished(order)),
    /** True while nothing has come back yet and something was expected. */
    isLoading: results.some((r) => r.isLoading),
    /** How many orders this browser remembers, answered without a request. */
    trackedCount: (orders ?? []).length,
  };
}
