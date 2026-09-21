import type { StorefrontStore } from "../types";
import { FALLBACK_PHONE } from "../content";

/** Digits-only phone with an Indian country code, or "" when unknown. */
export function storePhoneDigits(store?: StorefrontStore | null): string {
  const raw = (store?.phone || FALLBACK_PHONE || "").replace(/[^\d]/g, "");
  if (!raw) return "";
  return raw.length === 10 ? `91${raw}` : raw;
}

export function telHref(store?: StorefrontStore | null): string | null {
  const digits = storePhoneDigits(store);
  return digits ? `tel:+${digits}` : null;
}

export function whatsappHref(store?: StorefrontStore | null, text?: string): string | null {
  const digits = storePhoneDigits(store);
  if (!digits) return null;
  const msg = text ?? `Hi ${store?.name ?? "there"}, I have a question.`;
  return `https://wa.me/${digits}?text=${encodeURIComponent(msg)}`;
}

export function mapsQuery(store?: StorefrontStore | null): string | null {
  if (store?.latitude != null && store?.longitude != null) {
    return `${store.latitude},${store.longitude}`;
  }
  if (store?.address) return `${store.name}, ${store.address}`;
  return null;
}

export function mapsDirectionsHref(store?: StorefrontStore | null): string | null {
  const q = mapsQuery(store);
  return q ? `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(q)}` : null;
}

export function mapsEmbedSrc(store?: StorefrontStore | null): string | null {
  const q = mapsQuery(store);
  return q ? `https://maps.google.com/maps?q=${encodeURIComponent(q)}&z=16&output=embed` : null;
}
