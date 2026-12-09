/**
 * The fulfilment stages an order moves through, for the admin.
 *
 * This mirrors `backend/app/services/order_status_service.py`. It is a mirror
 * rather than a fetch because the stages change about once a year and a round
 * trip to render a row of buttons is not worth it — but it does mean the two
 * files have to be edited together, so each carries a note pointing at the
 * other.
 *
 * The labels here are the shop's, in the imperative: these are buttons that do
 * something. The customer sees different wording, which the backend owns, so
 * that the page, the WhatsApp message and the admin cannot drift apart.
 */

export type DeliveryStatus =
  | "pending"
  | "accepted"
  | "packing"
  | "ready"
  | "out_for_delivery"
  | "delivered"
  | "cancelled";

type BadgeVariant = "danger" | "warn" | "default" | "success";

export const DELIVERY_STATUS_COLOR: Record<string, BadgeVariant> = {
  pending: "danger",
  accepted: "warn",
  packing: "warn",
  ready: "warn",
  out_for_delivery: "default",
  delivered: "success",
  cancelled: "danger",
};

/** What the badge on the order says. */
export const DELIVERY_STATUS_LABEL: Record<string, string> = {
  pending: "New",
  accepted: "Accepted",
  packing: "Collecting",
  ready: "Packed",
  out_for_delivery: "Out for delivery",
  delivered: "Delivered",
  cancelled: "Cancelled",
};

/**
 * Where the shop can move an order next.
 *
 * `ready` is not offered: it predates the customer-facing stages and is kept
 * only so that orders already sitting on it still work. An order that reaches
 * it can still go out for delivery.
 */
export const NEXT_DELIVERY_STATUSES: Record<string, DeliveryStatus[]> = {
  pending: ["accepted", "cancelled"],
  accepted: ["packing", "cancelled"],
  packing: ["out_for_delivery", "cancelled"],
  ready: ["out_for_delivery", "cancelled"],
  out_for_delivery: ["delivered"],
};

/** The text on the button that moves an order to `status`. */
const ACTION_LABEL: Record<string, string> = {
  accepted: "Accept",
  packing: "Start collecting",
  out_for_delivery: "Out for delivery",
  delivered: "Delivered",
  cancelled: "Cancel",
};

export function deliveryActionLabel(status: string): string {
  return ACTION_LABEL[status] ?? status.replace(/_/g, " ");
}

export function deliveryStatusLabel(status: string): string {
  return DELIVERY_STATUS_LABEL[status] ?? status.replace(/_/g, " ");
}

/** Statuses after which the customer gets a WhatsApp message. */
const NOTIFIES = new Set([
  "accepted",
  "packing",
  "ready",
  "out_for_delivery",
  "delivered",
  "cancelled",
]);

export function notifiesCustomer(status: string): boolean {
  return NOTIFIES.has(status);
}
