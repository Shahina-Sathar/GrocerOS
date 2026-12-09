import { create } from "zustand";
import { persist } from "zustand/middleware";

import { CART_STORAGE_KEY } from "../config";
import type { Cart, CartItem } from "../types";
import { setCartToken } from "../services/api";
import { storefrontApi } from "../services/storefrontApi";

/** An "Add" tapped before the shopper gave their phone; replayed after init. */
interface PendingAdd {
  productId: number;
  quantity: number;
  name: string;
}

/**
 * An order this browser has placed, kept so the shopper can find it again.
 *
 * The token is what authorises the order page without a login, so it has to be
 * stored alongside the id: on its own, an order number opens nothing. Keeping a
 * list rather than a single token also fixes a quieter bug — placing a second
 * order used to overwrite the first one's token, which silently broke the first
 * order's page while it was still being delivered.
 */
export interface TrackedOrder {
  /** The customer-facing order code, e.g. "4K7M2P". */
  ref: string;
  token: string;
  /** ISO timestamp, used only to drop orders old enough to be uninteresting. */
  placedAt: string;
}

/** What this list looked like before orders were keyed by reference. */
interface LegacyTrackedOrder {
  id?: number;
  ref?: string;
  token: string;
  placedAt: string;
}

/** How many to keep, and for how long. Enough for a normal week of shopping;
 *  past that the list is just requests nobody reads. */
const MAX_TRACKED = 6;
const TRACKED_DAYS = 14;

function prune(orders: TrackedOrder[]): TrackedOrder[] {
  const cutoff = Date.now() - TRACKED_DAYS * 86_400_000;
  return orders
    .filter((o) => {
      const at = Date.parse(o.placedAt);
      return Number.isNaN(at) || at >= cutoff;
    })
    .slice(0, MAX_TRACKED);
}

/**
 * Bring a stored list forward to being keyed by reference.
 *
 * Shoppers have orders saved under a numeric id from before references
 * existed. The API still resolves those ids, so carrying them over as the
 * `ref` keeps a tracked order reachable instead of quietly dropping it from
 * someone's list mid-delivery.
 */
function adopt(orders: LegacyTrackedOrder[]): TrackedOrder[] {
  return orders
    .map(({ id, ref, token, placedAt }) => ({
      ref: ref ?? (id !== undefined ? String(id) : ""),
      token,
      placedAt,
    }))
    .filter((o) => o.ref && o.token);
}

interface CartState {
  phone: string | null;
  cartToken: string | null;
  /** Token of the last placed order (its cart is converted after checkout). */
  orderToken: string | null;
  /** Every order this browser knows about, most recent first. */
  orders: TrackedOrder[];
  items: CartItem[];
  itemCount: number;
  subtotal: number;
  ready: boolean;
  /** UI: phone prompt (shown on first Add) and cart drawer. */
  phonePromptOpen: boolean;
  pendingAdd: PendingAdd | null;
  drawerOpen: boolean;
  init: (phone: string) => Promise<void>;
  refresh: () => Promise<void>;
  applyCart: (cart: Cart) => void;
  /** Adds to the cart. Returns false when the phone prompt was opened instead. */
  addItem: (productId: number, quantity: number, name?: string) => Promise<boolean>;
  setProductQty: (productId: number, quantity: number) => Promise<void>;
  removeItem: (itemId: number) => Promise<void>;
  closePhonePrompt: () => void;
  setDrawerOpen: (open: boolean) => void;
  /** Remember an order so it can be reopened later. Idempotent per reference. */
  trackOrder: (ref: string, token: string) => void;
  reset: () => void;
}

export const useCartStore = create<CartState>()(
  persist(
    (set, get) => ({
      phone: null,
      cartToken: null,
      orderToken: null,
      orders: [],
      items: [],
      itemCount: 0,
      subtotal: 0,
      ready: false,
      phonePromptOpen: false,
      pendingAdd: null,
      drawerOpen: false,

      init: async (phone) => {
        // Always reconcile with the server: get or create the ACTIVE cart for
        // this phone. Never blindly reuse a persisted token — after a checkout
        // the old cart is converted and adding to it returns "Cart not found".
        const cart = await storefrontApi.getOrCreateCart(phone);
        setCartToken(cart.cart_token);
        get().applyCart(cart);
        set({ phone, ready: true, phonePromptOpen: false });

        const pending = get().pendingAdd;
        if (pending) {
          set({ pendingAdd: null });
          await get().addItem(pending.productId, pending.quantity);
        }
      },

      refresh: async () => {
        if (!get().cartToken) return;
        setCartToken(get().cartToken);
        try {
          const cart = await storefrontApi.getCart();
          get().applyCart(cart);
        } catch {
          set({ items: [], itemCount: 0, subtotal: 0 });
        }
      },

      applyCart: (cart) => {
        setCartToken(cart.cart_token);
        set({
          cartToken: cart.cart_token,
          items: cart.items,
          itemCount: cart.totals.item_count,
          subtotal: Number(cart.totals.subtotal),
        });
      },

      addItem: async (productId, quantity, name = "") => {
        if (!get().ready) {
          set({ pendingAdd: { productId, quantity, name }, phonePromptOpen: true });
          return false;
        }
        const cart = await storefrontApi.addItem(productId, quantity);
        get().applyCart(cart);
        return true;
      },

      setProductQty: async (productId, quantity) => {
        const item = get().items.find((i) => i.product_id === productId);
        let cart: Cart;
        if (item) {
          if (quantity <= 0) {
            cart = await storefrontApi.removeItem(item.id);
          } else {
            cart = await storefrontApi.updateItem(item.id, quantity);
          }
        } else {
          cart = await storefrontApi.addItem(productId, quantity);
        }
        get().applyCart(cart);
      },

      removeItem: async (itemId) => {
        const cart = await storefrontApi.removeItem(itemId);
        get().applyCart(cart);
      },

      closePhonePrompt: () => set({ phonePromptOpen: false, pendingAdd: null }),

      setDrawerOpen: (open) => set({ drawerOpen: open }),

      trackOrder: (ref, token) => {
        if (!ref || !token) return;
        const existing = get().orders ?? [];
        // Re-adding is normal: a tracking link can be opened repeatedly, and
        // the token in the link is the one to trust over anything stored.
        const rest = existing.filter((o) => o.ref !== ref);
        const placedAt = existing.find((o) => o.ref === ref)?.placedAt ?? new Date().toISOString();
        set({
          orders: prune([{ ref, token, placedAt }, ...rest]),
          orderToken: token,
        });
      },

      // Deliberately leaves `orders` alone: forgetting the cart must not lose
      // the shopper's way back to an order that is still being delivered.
      reset: () =>
        set({
          phone: null,
          cartToken: null,
          orderToken: null,
          items: [],
          itemCount: 0,
          subtotal: 0,
          ready: false,
          pendingAdd: null,
        }),
    }),
    {
      name: CART_STORAGE_KEY,
      partialize: (s) => ({
        phone: s.phone,
        cartToken: s.cartToken,
        orderToken: s.orderToken,
        orders: s.orders,
      }),
      // A browser that stored state before `orders` existed has an order token
      // but no key to use it with, so there is nothing to recover - it simply
      // starts with an empty list. Entries saved under a numeric id are
      // carried over by `adopt`. Pruned on load so a long-abandoned order does
      // not sit in the nav forever.
      merge: (persisted, current) => {
        const saved = (persisted ?? {}) as Partial<CartState> & {
          orders?: LegacyTrackedOrder[];
        };
        return { ...current, ...saved, orders: prune(adopt(saved.orders ?? [])) };
      },
    }
  )
);
