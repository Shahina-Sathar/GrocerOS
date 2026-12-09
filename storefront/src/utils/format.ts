export function formatINR(value: number): string {
  const n = Number(value);
  if (Number.isNaN(n)) return "₹0";
  if (n % 1 === 0) return `₹${n}`;
  return `₹${n.toFixed(2)}`;
}

export function formatPhone(phone: string | null): string {
  if (!phone) return "";
  if (phone.length === 12) return `+${phone.slice(0, 2)} ${phone.slice(2, 7)} ${phone.slice(7)}`;
  if (phone.length === 10) return `${phone.slice(0, 5)} ${phone.slice(5)}`;
  return phone;
}
/**
 * True when the product has its own photo rather than the generic stock images
 * (Wikimedia) seeded for the WhatsApp catalog. Used to feature real photos first.
 */
export function hasOwnPhoto(imageUrl: string | null | undefined): boolean {
  return !!imageUrl && !imageUrl.includes("wikimedia.org");
}

/**
 * The time of day a delivery stage was reached, in the shop's timezone.
 *
 * Pinned to Asia/Kolkata rather than the device's zone: this timestamp sits
 * next to "Out for delivery" on a page the customer may well be reading on a
 * phone that has travelled, and a delivery that appears to have left two hours
 * from now reads as a broken page.
 */
export function formatStageTime(iso: string | null): string {
  if (!iso) return "";
  const at = new Date(iso);
  if (Number.isNaN(at.getTime())) return "";
  return at.toLocaleTimeString("en-IN", {
    hour: "numeric",
    minute: "2-digit",
    timeZone: "Asia/Kolkata",
  });
}
