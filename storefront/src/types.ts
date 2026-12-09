export interface StorefrontStore {
  slug: string | null;
  name: string;
  logo_url: string | null;
  tagline: string | null;
  open_hour: number;
  close_hour: number;
  timezone: string;
  delivery_radius_km: number | null;
  storefront_url: string | null;
  upi_name: string | null;
  phone: string | null;
  address: string | null;
  latitude: number | string | null;
  longitude: number | string | null;
}

export interface Category {
  id: number;
  name: string;
}

export interface Product {
  id: number;
  name: string;
  category_id: number;
  category_name: string;
  unit_name: string;
  unit_symbol: string;
  allows_decimal: boolean;
  selling_price: number;
  image_url: string | null;
  current_stock: number;
  is_clearance: boolean;
  clearance_price: number | null;
  clearance_discount_percent: number | null;
  clearance_description: string | null;
  /** Set together: this product is one size of `variant_group`, labelled `variant_label`. */
  variant_group: string | null;
  variant_label: string | null;
}

export interface CartItem {
  id: number;
  product_id: number;
  name: string;
  image_url: string | null;
  unit_symbol: string;
  unit_price: number;
  quantity: number;
  line_total: number;
  current_stock: number;
}

export interface Cart {
  cart_id: number;
  cart_token: string;
  status: string;
  items: CartItem[];
  totals: { subtotal: number; item_count: number };
}

/** pending -> claimed (shopper says they paid) -> paid | failed | refunded. */
export type PaymentStatus = "pending" | "claimed" | "paid" | "failed" | "refunded";

/** "upi" is paid online before delivery; "cod" is paid to the delivery person. */
export type PaymentMethod = "upi" | "cod";

/** What the backend returns when it opens a gateway payment for an order. */
export interface PaymentSession {
  payment_session_id: string;
  /** The customer-facing order code. Named order_id for wire compatibility. */
  order_id: string;
  /** Sandbox keys, so the SDK must be started in sandbox mode too. */
  is_test_mode: boolean;
}

/** One stage of an order's progress. The backend decides done/current. */
export interface OrderTimelineStep {
  status: string;
  label: string;
  description: string;
  /** When this stage was reached; null if not yet, or if the shop skipped it. */
  at: string | null;
  done: boolean;
  current: boolean;
}

export interface Order {
  /**
   * The order number shown to the customer, e.g. "4K7M2P".
   *
   * Deliberately not the sale's database id: that counts every sale the shop
   * has ever made, so showing it tells the customer the shop's order volume
   * and lets them watch it climb between visits.
   */
  reference: string;
  total_amount: number;
  payment_status: PaymentStatus | string;
  payment_method: PaymentMethod | string;
  upi_intent: string;
  upi_id: string;
  upi_name: string | null;
  /** The UPI reference the shopper gave us, once they have claimed payment. */
  payment_utr: string | null;
  note: string;
  created_at: string;
  /**
   * How far along the order is. Separate from payment: a pay-on-delivery
   * order is unpaid right up to the doorstep and still moves through every
   * stage below.
   *
   * Optional because an older backend does not send it, and the page must
   * degrade to its previous behaviour rather than crash on a missing array.
   */
  delivery_status?: string;
  delivery_status_label?: string;
  timeline?: OrderTimelineStep[];
}