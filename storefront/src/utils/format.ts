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
