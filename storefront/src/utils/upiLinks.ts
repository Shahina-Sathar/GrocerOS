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
 * Whether to offer hand-built UPI deep links. **False, and settled.**
 *
 * Google Pay and PhonePe refuse `upi://pay` links to ordinary merchant VPAs as
 * a matter of payer-app policy. PhonePe says so outright: "As per UPI
 * guidelines, payment through a link is not allowed for this merchant. Please
 * scan the merchant's QR code to pay." The link parses correctly first — the
 * right merchant name and amount are shown — and is then refused.
 *
 * Proven across four VPAs on four different providers, including one PhonePe
 * itself issued. So it is not about registration class or bank provisioning:
 * it is a channel rule, QR allowed and links not. Ruled out along the way:
 * `mc`, `mode=01` vs `04`, a reused `tr`, iOS schemes vs Android `intent://`,
 * generic chooser vs app-pinned, and raw `@` vs `%40`.
 *
 * Only a registered payment aggregator can originate a link payment those apps
 * accept, which is what `services/cashfree.ts` now does. These links stay in
 * the tree because /pay-test uses them to re-check the policy if it ever
 * changes — but nothing shipped to a shopper should depend on them.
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
  {
    // The one app observed to complete a payment to this VPA while Intent was
    // still refused elsewhere, so it earns a tile. `credpay` is CRED's
    // documented UPI scheme, but the path after it is a guess and untested on a
    // real install — check the CRED row on /pay-test before trusting this tile.
    id: "cred",
    name: "CRED",
    scheme: "credpay://upi/pay",
    androidPackage: "com.dreamplug.androidapp",
    tile: "bg-ink/5 ring-ink/15",
  },
];

/** Google Pay's older scheme, still registered by some installs. */
export const GPAY_LEGACY_SCHEME = "tez://upi/pay";

/** The query string of a `upi://pay?…` link, exactly as the backend wrote it. */
export function upiParams(intent: string): string {
  const q = intent.indexOf("?");
  return q === -1 ? "" : intent.slice(q + 1);
}

/**
 * UPI initiation modes — `mode` tells the network *how* the payment was started,
 * and the value has to match reality:
 *
 *   00 default · 01 QR code · 02 secure QR · 03 Bharat QR
 *   04 intent  · 05 secure intent · 06 NFC · 07 BLE
 *
 * The backend emits `mode=01` because the string it builds is rendered as a QR
 * on the order page, where "01" is true. Every link below is launched by intent
 * instead, so it must say `04` — claiming a scan that never happened is a
 * payload/transport mismatch, and the payer's app can decline it behind a
 * generic message ("exceeded the bank limit", "transaction may be risky").
 *
 * The backend cannot decide this: it does not know whether its string will be
 * scanned or tapped. Whichever side picks the transport owns the mode, which is
 * why the swap lives here and not there.
 */
export const QR_MODE = "01";
export const INTENT_MODE = "04";

/** The same params with `mode` forced to `mode`, appended if it was absent. */
export function withMode(params: string, mode: string): string {
  if (/(^|&)mode=/.test(params)) {
    return params.replace(/(^|&)mode=[^&]*/, `$1mode=${mode}`);
  }
  return params ? `${params}&mode=${mode}` : `mode=${mode}`;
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
  const params = withMode(upiParams(intent), INTENT_MODE);
  if (platform === "android") {
    return `intent://pay?${params}#Intent;scheme=upi;package=${app.androidPackage};end`;
  }
  return `${app.scheme}?${params}`;
}

/** The generic link: a real app chooser on Android, a lottery on iOS. */
export function genericLink(intent: string): string {
  // Still an intent launch, even though the URL keeps the plain `upi://` scheme.
  return `upi://pay?${withMode(upiParams(intent), INTENT_MODE)}`;
}
