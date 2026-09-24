/**
 * Turns the one `upi://pay?…` link the backend generates into per-app links.
 *
 * Why per-app links exist at all: Android shows a chooser for `upi://`, but
 * **iOS has no chooser**. There, a `upi://` URL goes to whichever app happens to
 * have registered the scheme — on a phone with WhatsApp Payments that is
 * WhatsApp, not the app the shopper wanted. The only way to reach a specific
 * app on iOS is that app's own scheme.
 *
 * The query string is copied verbatim and never re-encoded. `build_upi_intent`
 * in the backend deliberately leaves the payee's "@" raw, because some UPI apps
 * mis-parse `%40` and fail the transaction; round-tripping it through
 * URLSearchParams here would re-encode it and reintroduce that bug.
 */

/**
 * Whether to offer UPI deep links at all. Currently **false**, and the reason is
 * worth keeping, because the links themselves are fine:
 *
 *   - `gpay://upi/pay` and `phonepe://pay` do open the right app on iOS. The
 *     original "it always opens WhatsApp" bug is genuinely fixed.
 *   - But the apps then *refuse* the payment ("risky" in Google Pay, "receiver
 *     not accepting" in PhonePe), and they refuse a plain link with no `mc`,
 *     `mode` or `tr` too — so our merchant parameters are not the cause.
 *   - Meanwhile the QR code, which encodes the *same* `upi://pay?…` string to
 *     the *same* VPA, completes a payment without complaint.
 *
 * Same payload, two transports, one refused: UPI Intent is not enabled on the
 * store's VPA by its provider. Nothing in this repo can change that, and a
 * button that reliably ends in "risky" costs more trust than it earns.
 *
 * Flip this back to `true` once the provider enables Intent — re-verify first
 * with a ₹1 payment from /pay-test, which is kept for exactly that purpose.
 */
export const UPI_INTENT_ENABLED = false;

export type Platform = "ios" | "android" | "desktop";

export interface UpiApp {
  id: string;
  name: string;
  /** Custom scheme, used on iOS (and as the fallback anywhere else). */
  scheme: string;
  /** Android package, used to pin an `intent://` link to this app. */
  androidPackage: string;
  /** Tailwind classes for the app's tile. */
  tile: string;
}

/**
 * The apps worth offering in India. Order matters — it is the order shown.
 * A scheme listed here is not a promise that it works: whether a UPI app
 * accepts a deep link also depends on UPI Intent being enabled on the payee's
 * VPA by their provider, which no code here can influence.
 */
export const UPI_APPS: UpiApp[] = [
  {
    id: "gpay",
    name: "Google Pay",
    scheme: "gpay://upi/pay",
    androidPackage: "com.google.android.apps.nbu.paisa.user",
    tile: "bg-white ring-slate-200",
  },
  {
    id: "phonepe",
    name: "PhonePe",
    scheme: "phonepe://pay",
    androidPackage: "com.phonepe.app",
    tile: "bg-[#5f259f]/5 ring-[#5f259f]/20",
  },
  {
    id: "paytm",
    name: "Paytm",
    scheme: "paytmmp://pay",
    androidPackage: "net.one97.paytm",
    tile: "bg-[#00baf2]/5 ring-[#00baf2]/25",
  },
  {
    id: "bhim",
    name: "BHIM",
    scheme: "bhim://upi/pay",
    androidPackage: "in.org.npci.upiapp",
    tile: "bg-brand-50 ring-brand-200",
  },
];

/** Google Pay's older scheme, still registered by some installs. */
export const GPAY_LEGACY_SCHEME = "tez://upi/pay";

/** The query string of a `upi://pay?…` link, exactly as the backend wrote it. */
export function upiParams(intent: string): string {
  const q = intent.indexOf("?");
  return q === -1 ? "" : intent.slice(q + 1);
}

export function detectPlatform(ua: string = navigator.userAgent): Platform {
  if (/iPhone|iPad|iPod/i.test(ua)) return "ios";
  // iPadOS 13+ reports a Mac user agent; a touch-capable "Mac" is an iPad.
  if (/Macintosh/i.test(ua) && typeof navigator !== "undefined" && navigator.maxTouchPoints > 1) {
    return "ios";
  }
  if (/Android/i.test(ua)) return "android";
  return "desktop";
}

/** A link that opens `app` directly, in the way that works on `platform`. */
export function appLink(intent: string, app: UpiApp, platform: Platform): string {
  const params = upiParams(intent);
  if (platform === "android") {
    return `intent://pay?${params}#Intent;scheme=upi;package=${app.androidPackage};end`;
  }
  return `${app.scheme}?${params}`;
}

/** The generic link: a real app chooser on Android, a lottery on iOS. */
export function genericLink(intent: string): string {
  return intent;
}
