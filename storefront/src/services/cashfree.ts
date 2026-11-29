/**
 * Loading Cashfree's checkout SDK.
 *
 * The script is fetched from Cashfree's own CDN and deliberately **not**
 * bundled: their terms require it, because a self-hosted copy would put our
 * build inside the PCI boundary. So this is a runtime loader, not an npm
 * dependency.
 *
 * Why a gateway at all: Google Pay and PhonePe refuse `upi://pay` links to
 * ordinary merchant VPAs on policy grounds — "payment through a link is not
 * allowed for this merchant" — whoever the merchant's bank is. Cashfree
 * originates the payment instead, and the apps accept it. That is the entire
 * reason this file exists.
 */

const SDK_URL = "https://sdk.cashfree.com/js/v3/cashfree.js";

/** How the checkout is opened. `_self` is a full navigation. */
type RedirectTarget = "_self" | "_blank" | "_top" | "_modal";

interface CashfreeInstance {
  checkout(options: {
    paymentSessionId: string;
    redirectTarget?: RedirectTarget;
  }): Promise<{ error?: { message?: string }; redirect?: boolean }>;
}

type CashfreeFactory = (options: { mode: "sandbox" | "production" }) => CashfreeInstance;

declare global {
  interface Window {
    Cashfree?: CashfreeFactory;
  }
}

/** One in-flight load shared by every caller, so the script loads once. */
let loading: Promise<CashfreeFactory> | null = null;

function loadSdk(): Promise<CashfreeFactory> {
  if (window.Cashfree) return Promise.resolve(window.Cashfree);
  if (loading) return loading;

  loading = new Promise<CashfreeFactory>((resolve, reject) => {
    const script = document.createElement("script");
    script.src = SDK_URL;
    script.async = true;
    script.onload = () => {
      if (window.Cashfree) resolve(window.Cashfree);
      else reject(new Error("Cashfree SDK loaded but exposed no global"));
    };
    script.onerror = () => {
      // Let a later attempt retry rather than caching the failure forever —
      // this is usually a flaky network on a phone, not a permanent fault.
      loading = null;
      reject(new Error("Could not load the payment SDK"));
    };
    document.head.appendChild(script);
  });

  return loading;
}

/**
 * Open Cashfree's checkout for a payment session.
 *
 * `_self` rather than a modal: the handoff into Google Pay or PhonePe is a real
 * navigation, and it is more reliable from a top-level page than from inside a
 * modal's iframe. The shopper returns to their order page afterwards, which
 * polls — so the status appears without them doing anything.
 */
export async function openCashfreeCheckout(
  paymentSessionId: string,
  testMode: boolean,
): Promise<void> {
  const factory = await loadSdk();
  const cashfree = factory({ mode: testMode ? "sandbox" : "production" });

  const result = await cashfree.checkout({
    paymentSessionId,
    redirectTarget: "_self",
  });

  // A redirect means the browser is already leaving; anything else with an
  // error attached is a real failure the shopper needs told about.
  if (result?.error && !result?.redirect) {
    throw new Error(result.error.message || "The payment could not be started");
  }
}
