/**
 * Temporary diagnostics for UPI deep links. Not linked from anywhere — open
 * /pay-test directly on a phone.
 *
 * Its job is to answer one question per row: does this scheme open the right
 * app, and does a ₹1 payment to our VPA actually go through?
 *
 * **What it has already told us.** The per-app schemes do open the right app, on
 * both platforms — the old "everything goes to WhatsApp" bug is fixed — but
 * Google Pay and PhonePe then refuse the payment, even for the plain link these
 * rows build (no `mc`, `mode` or `tr`). The QR on the order page carries the
 * *same* payload to the *same* VPA and is paid without complaint. Same payload,
 * two transports, one refused: UPI Intent is not enabled on the store's VPA.
 * Re-tested on iOS on 2026-09-30 after the provider was asked to enable it —
 * Google Pay still refused with "transaction may be risky".
 *
 * Keep this page. It is how to re-verify — with a real ₹1 payment — once the
 * provider enables Intent, before flipping UPI_INTENT_ENABLED back on. Typing a
 * personal UPI ID into the field below is also the quickest way to confirm the
 * VPA is the variable: if a personal ID accepts the payment, the links are fine.
 * That test has still not been run, and it is the one that would settle it.
 */
import { useState } from "react";
import { Link } from "react-router-dom";
import { ChevronLeft, ExternalLink } from "lucide-react";

import { useCartStore } from "../stores/cartStore";
import { storefrontApi } from "../services/storefrontApi";
import { useQuery } from "@tanstack/react-query";
import { GPAY_LEGACY_SCHEME, UPI_APPS, detectPlatform } from "../utils/upiLinks";

const params = new URLSearchParams(window.location.search);

export function PayTestPage() {
  const platform = detectPlatform();
  const orderToken = useCartStore((s) => s.orderToken);
  const cartToken = useCartStore((s) => s.cartToken);

  // Convenience: if this browser has a recent order, borrow its UPI id so the
  // tester does not have to type it. ?vpa= always wins.
  // ?order= takes an order code now. A bare number still resolves, so a link
  // someone had saved for this diagnostics page keeps working.
  const lastOrderRef = (params.get("order") || "").trim();
  const { data: order } = useQuery({
    queryKey: ["paytest-order", lastOrderRef],
    queryFn: () => storefrontApi.getOrder(lastOrderRef, orderToken || cartToken || ""),
    enabled: !!lastOrderRef && !!(orderToken || cartToken),
  });

  const [vpa, setVpa] = useState(params.get("vpa") || "");
  const [payee, setPayee] = useState(params.get("pn") || "Greenland Supermarket");
  const [amount, setAmount] = useState(params.get("am") || "1.00");

  const effectiveVpa = vpa || order?.upi_id || "";
  const effectivePayee = payee || order?.upi_name || "Store";

  // Built exactly as the backend builds it: raw "@" in pa (encoding it to %40
  // makes some apps read "abc 40upi" and fail), everything else encoded.
  const qs =
    `pa=${effectiveVpa}` +
    `&pn=${encodeURIComponent(effectivePayee)}` +
    `&am=${encodeURIComponent(amount)}` +
    `&cu=INR&tn=${encodeURIComponent("UPI link test")}`;

  // Google Pay is the app that fails, so the matrix below goes through it. Use
  // the form that actually opens it on this platform: intent:// pins a package
  // on Android, and only the custom scheme reaches a chosen app on iOS.
  const gpay = UPI_APPS.find((a) => a.id === "gpay");
  const gpayLink = (query: string): string => {
    if (!gpay) return `upi://pay?${query}`;
    return platform === "android"
      ? `intent://pay?${query}#Intent;scheme=upi;package=${gpay.androidPackage};end`
      : `${gpay.scheme}?${query}`;
  };

  const rows: Array<{ label: string; url: string; note?: string }> = [
    { label: "Generic upi:// (app chooser)", url: `upi://pay?${qs}`, note: "Android shows a chooser. On iOS this is the one that wrongly opens WhatsApp." },
    ...UPI_APPS.map((a) => ({
      label: `${a.name} — custom scheme`,
      url: `${a.scheme}?${qs}`,
      note: a.scheme,
    })),
    { label: "Google Pay — legacy tez:// scheme", url: `${GPAY_LEGACY_SCHEME}?${qs}`, note: GPAY_LEGACY_SCHEME },
    ...UPI_APPS.map((a) => ({
      label: `${a.name} — Android intent://`,
      url: `intent://pay?${qs}#Intent;scheme=upi;package=${a.androidPackage};end`,
      note: "Android only — does nothing on iOS.",
    })),
    // ── mode / mc matrix ────────────────────────────────────────────────────
    // The rows above send neither `mode` nor `mc`. These four add them back one
    // at a time, through Google Pay, so a decline can be pinned on a specific
    // parameter instead of the whole payload. `mode` is the initiation mode:
    // 01 = QR code, 04 = intent. A tapped link is an intent, so 01 claims a scan
    // that never happened — which is what the live order page has been sending.
    ...([
      { suffix: "&mode=04", label: "mode=04 (intent) — the corrected value" },
      { suffix: "&mode=01", label: "mode=01 (QR) — control, what shipped before" },
      { suffix: "&mode=04&mc=5411", label: "mode=04 + mc=5411 (declares a merchant)" },
      { suffix: "&mode=04&tr=PayTest" + Date.now(), label: "mode=04 + a fresh unique tr" },
    ].map((v) => ({
      label: `Google Pay — ${v.label}`,
      url: gpayLink(`${qs}${v.suffix}`),
      note: `Compare against the plain Google Pay row above — only this changes.`,
    }))),
  ];

  return (
    <div className="page max-w-xl py-10">
      <Link to="/" className="btn-secondary mb-6">
        <ChevronLeft className="h-4 w-4" /> Back to store
      </Link>

      <h1 className="font-display text-2xl font-semibold">UPI link test</h1>
      <p className="mt-2 text-sm text-slate-600">
        Detected platform: <span className="font-bold text-ink">{platform}</span>. Tap each row and
        note what happens: which app opened, and whether a ₹{amount} payment went through or was
        refused.
      </p>
      <p className="mt-3 rounded-xl bg-amber-50 p-3 text-xs leading-relaxed text-amber-900">
        <span className="font-bold">Known result:</span> the app opens, then refuses the payment
        ("risky" / "receiver not accepting"), while the order-page QR carrying the same payload is
        accepted — so UPI Intent is not enabled on the store's VPA. Still true as of 2026-09-30. On
        iOS the <span className="font-semibold">Android intent://</span> rows do nothing by design,
        and a row that opens nothing means that app is not installed. Put a{" "}
        <span className="font-semibold">personal</span> UPI ID in the field above to confirm the VPA
        is the only variable — that test has not been run yet.
      </p>

      <div className="card mt-6 grid gap-3 p-5">
        <label className="text-xs font-bold uppercase tracking-wide text-slate-500">
          Store UPI ID
          <input
            value={effectiveVpa}
            onChange={(e) => setVpa(e.target.value)}
            placeholder="greenland@okhdfcbank"
            className="input-field mt-1 font-mono"
          />
        </label>
        <label className="text-xs font-bold uppercase tracking-wide text-slate-500">
          Payee name
          <input value={effectivePayee} onChange={(e) => setPayee(e.target.value)} className="input-field mt-1" />
        </label>
        <label className="text-xs font-bold uppercase tracking-wide text-slate-500">
          Amount
          <input value={amount} onChange={(e) => setAmount(e.target.value)} inputMode="decimal" className="input-field mt-1" />
        </label>
      </div>

      {!effectiveVpa && (
        <p className="mt-4 rounded-xl bg-amber-50 p-3 text-sm text-amber-800">
          Enter the store's UPI ID above to generate the test links.
        </p>
      )}

      {effectiveVpa && (
        <ol className="mt-6 grid gap-3">
          {rows.map((r, i) => (
            <li key={r.url} className="card p-4">
              <a href={r.url} className="flex items-start gap-3">
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand-100 text-xs font-bold text-brand-800">
                  {i + 1}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="flex items-center gap-1.5 font-bold text-brand-800">
                    {r.label} <ExternalLink className="h-3.5 w-3.5 shrink-0" aria-hidden />
                  </span>
                  {r.note && <span className="mt-0.5 block text-xs text-slate-500">{r.note}</span>}
                  <span className="mt-1 block break-all font-mono text-[10px] leading-snug text-slate-400">
                    {r.url}
                  </span>
                </span>
              </a>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
