/**
 * Temporary diagnostics for UPI deep links. Not linked from anywhere — open
 * /pay-test directly on a phone.
 *
 * Its job is to answer one question per row: does this scheme open the right
 * app, and does a ₹1 payment to our VPA actually go through? Whichever rows
 * pass are the ones worth shipping in the real app picker; a row that opens the
 * app but then refuses the payment is the VPA's UPI Intent setting, which is a
 * question for the UPI provider rather than something to fix here.
 *
 * Delete this page once the picker is settled.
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
  const lastOrderId = Number(params.get("order") || 0);
  const { data: order } = useQuery({
    queryKey: ["paytest-order", lastOrderId],
    queryFn: () => storefrontApi.getOrder(lastOrderId, orderToken || cartToken || ""),
    enabled: Number.isFinite(lastOrderId) && lastOrderId > 0 && !!(orderToken || cartToken),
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
