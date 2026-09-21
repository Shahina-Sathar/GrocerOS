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

interface CartState {
  phone: string | null;
  cartToken: string | null;
  /** Token of the last placed order (its cart is converted after checkout). */
  orderToken: string | null;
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
  reset: () => void;
}

export const useCartStore = create<CartState>()(
  persist(
    (set, get) => ({
      phone: null,
      cartToken: null,
      orderToken: null,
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
      partialize: (s) => ({ phone: s.phone, cartToken: s.cartToken, orderToken: s.orderToken }),
    }
  )
);
