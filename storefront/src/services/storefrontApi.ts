import { STORE_SLUG } from "../config";
import type {
  Cart,
  Category,
  Order,
  PaymentMethod,
  PaymentSession,
  Product,
  StorefrontStore,
} from "../types";
import api from "./api";

export const storefrontApi = {
  getStore: () => api.get<StorefrontStore>(`/storefront/${STORE_SLUG}`).then((r) => r.data),

  getCategories: () =>
    api.get<Category[]>(`/storefront/${STORE_SLUG}/categories`).then((r) => r.data),

  getProducts: (params?: { category_id?: number; search?: string; variant_group?: string }) =>
    api.get<Product[]>(`/storefront/${STORE_SLUG}/products`, { params }).then((r) => r.data),

  getProduct: (id: number) =>
    api.get<Product>(`/storefront/${STORE_SLUG}/products/${id}`).then((r) => r.data),

  getOrCreateCart: (phone: string) =>
    api.post<Cart>(`/storefront/${STORE_SLUG}/cart`, { phone }).then((r) => r.data),

  getCart: () => api.get<Cart>(`/storefront/${STORE_SLUG}/cart`).then((r) => r.data),

  addItem: (productId: number, quantity: number) =>
    api.post<Cart>(`/storefront/${STORE_SLUG}/cart/items`, { product_id: productId, quantity }).then((r) => r.data),

  updateItem: (itemId: number, quantity: number) =>
    api.patch<Cart>(`/storefront/${STORE_SLUG}/cart/items/${itemId}`, { quantity }).then((r) => r.data),

  removeItem: (itemId: number) =>
    api.delete<Cart>(`/storefront/${STORE_SLUG}/cart/items/${itemId}`).then((r) => r.data),

  checkout: (payload: {
    name: string;
    delivery_address: string;
    phone?: string;
    notes?: string;
    payment_method: PaymentMethod;
  }) =>
    api.post<Order>(`/storefront/${STORE_SLUG}/checkout`, payload).then((r) => r.data),

  getOrder: (reference: string, token: string) =>
    api
      .get<Order>(`/storefront/${STORE_SLUG}/orders/${reference}`, { params: { token } })
      .then((r) => r.data),

  /** Open a gateway payment for an order; returns the checkout session. */
  createPaymentSession: (reference: string, token: string) =>
    api
      .post<PaymentSession>(
        `/payments/${STORE_SLUG}/session`,
        null,
        // Still called order_id on the wire so an order page served from a
        // cached bundle keeps working; the value is the customer-facing code.
        { params: { order_id: reference, token } }
      )
      .then((r) => r.data),

  /** Tell the store the shopper has paid, with the reference from their UPI app. */
  claimPayment: (orderRef: string, token: string, reference: string) =>
    api
      .post<Order>(
        `/storefront/${STORE_SLUG}/orders/${orderRef}/claim-payment`,
        { reference },
        { params: { token } }
      )
      .then((r) => r.data),
};