import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import QRCode from "react-qr-code";
import {
  CheckCircle2,
  ChevronLeft,
  Clock,
  Copy,
  RefreshCw,
  Smartphone,
} from "lucide-react";
import toast from "react-hot-toast";

import { storefrontApi } from "../services/storefrontApi";
import { useCartStore } from "../stores/cartStore";
import { formatINR } from "../utils/format";

export function OrderPage() {
  const { id } = useParams<{ id: string }>();
  const orderId = Number(id);
  const cartToken = useCartStore((s) => s.cartToken);
  const orderToken = useCartStore((s) => s.orderToken);
  const isDebug = new URLSearchParams(window.location.search).has("debug");

  const { data: order } = useQuery({
    queryKey: ["order", orderId],
    queryFn: () => storefrontApi.getOrder(orderId, orderToken || cartToken || ""),
    enabled: Number.isFinite(orderId) && !!(orderToken || cartToken),
    refetchInterval: 15000,
  });

  if (!order) {
    return (
      <div className="page max-w-xl py-16 text-center">
        <p className="font-semibold text-slate-700">Loading your order…</p>
        <Link to="/" className="btn-secondary mt-4">
          <ChevronLeft className="h-4 w-4" /> Back to store
        </Link>
      </div>
    );
  }

  const paid = order.payment_status === "paid";
  const copyUpi = () => {
    if (!order.upi_id) return;
    navigator.clipboard.writeText(order.upi_id).then(() => toast.success("UPI ID copied"));
  };

  return (
    <div className="page max-w-xl py-10">
      <div className="animate-fade-in text-center">
        {paid ? (
          <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-brand-100 text-brand-600">
            <CheckCircle2 className="h-9 w-9" />
          </div>
        ) : (
          <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-amber-100 text-amber-600">
            <Clock className="h-8 w-8" />
          </div>
        )}
        <h1 className="mt-4 font-display text-3xl font-semibold">
          {paid ? "Payment received!" : "Order placed!"}
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          Order <span className="font-bold text-slate-700">#{order.order_id}</span>
        </p>

        <div className="mt-4 inline-flex items-center gap-2 rounded-full bg-white px-4 py-2 shadow-card ring-1 ring-slate-100">
          <span className="text-sm font-semibold text-slate-500">Total</span>
          <span className="text-xl font-extrabold tabular-nums text-slate-900">
            {formatINR(order.total_amount)}
          </span>
        </div>
      </div>

      {paid ? (
        <div className="mt-8 animate-fade-in rounded-3xl bg-white p-6 text-center shadow-card ring-1 ring-slate-100">
          <p className="text-sm text-slate-600">
            We're preparing your order. The store will confirm delivery shortly.
          </p>
          <Link to="/" className="btn-primary mt-5">
            Continue shopping
          </Link>
        </div>
      ) : (
        <div className="mt-8 animate-fade-in card p-6">
          <h2 className="text-center text-sm font-bold uppercase tracking-wide text-slate-500">
            Pay with UPI
          </h2>
          <p className="mt-2 text-center text-xs text-slate-500">
            Scan the QR, tap an app, or pay manually to the UPI ID for{" "}
            <span className="font-bold text-slate-700">{formatINR(order.total_amount)}</span>. Your
            order is confirmed once the store receives the payment.
          </p>

          {order.upi_intent ? (
            (() => {
              // Use the generic `upi://pay` link so the phone shows its UPI app
              // chooser. Links pinned to one app (intent:// with a package,
              // gpay://, tez://, phonepe://) are rejected for this merchant
              // VPA ("risky" in GPay, "receiver not accepting" in PhonePe).
              const isMobile = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent);
              return (
                <div className="mt-5 flex flex-col items-center gap-4">
                  <div className="rounded-2xl bg-white p-4 ring-1 ring-slate-200">
                    <QRCode value={order.upi_intent} size={176} />
                  </div>

                  {isMobile && (
                    <a href={order.upi_intent} className="btn-primary w-full">
                      <Smartphone className="h-4 w-4" /> Pay with UPI app
                    </a>
                  )}

                  {order.upi_id && (
                    <div className="w-full rounded-2xl border border-dashed border-slate-300 bg-slate-50 p-4">
                      <p className="text-center text-xs font-bold uppercase tracking-wide text-slate-500">
                        Prefer to pay manually?
                      </p>
                      <ol className="mt-2 list-inside list-decimal text-left text-sm leading-relaxed text-slate-600">
                        <li>Tap “Copy UPI ID” below</li>
                        <li>Open Google Pay / PhonePe / BHIM</li>
                        <li>Tap “Pay” and paste the UPI ID</li>
                        <li>
                          Enter <span className="font-semibold">{formatINR(order.total_amount)}</span>{" "}
                          and confirm with your PIN
                        </li>
                      </ol>
                      <button type="button" onClick={copyUpi} className="btn-primary mt-3 w-full">
                        <Copy className="h-4 w-4" /> Copy UPI ID
                      </button>
                    </div>
                  )}

                  {isDebug && order.upi_id && (
                    <div className="w-full rounded-xl border border-dashed border-slate-400 bg-slate-50 p-3 text-left text-xs">
                      <p className="font-bold text-slate-700">Payment diagnostics (temporary)</p>
                      <p className="mt-1 text-slate-500">
                        Tap each link, then report which work vs which show “VPA is not available”.
                        For chooser tests, choose Google Pay.
                      </p>
                      <div className="mt-2 flex flex-col gap-1.5">
                        <a
                          href={`upi://pay?pa=${order.upi_id}&pn=${encodeURIComponent(order.upi_name || order.upi_id)}&am=1.00&cu=INR`}
                          className="text-teal-700 underline"
                        >
                          1. Minimal ₹1 – generic chooser
                        </a>
                        <a
                          href={`intent://pay?pa=${order.upi_id}&pn=${encodeURIComponent(order.upi_name || order.upi_id)}&am=1.00&cu=INR#Intent;scheme=upi;package=com.google.android.apps.nbu.paisa.user;end`}
                          className="text-teal-700 underline"
                        >
                          2. Minimal ₹1 – Google Pay (intent)
                        </a>
                        <a
                          href={`intent://pay?pa=${order.upi_id}&pn=${encodeURIComponent(order.upi_name || order.upi_id)}&am=1.00&cu=INR#Intent;scheme=upi;package=com.phonepe.app;end`}
                          className="text-teal-700 underline"
                        >
                          3. Minimal ₹1 – PhonePe (intent)
                        </a>
                        <a href={order.upi_intent} className="text-teal-700 underline">
                          4. Full amount – generic chooser (same as “Other UPI apps”)
                        </a>
                      </div>
                    </div>
                  )}
                </div>
              );
            })()
          ) : (
            <p className="mt-5 rounded-xl bg-amber-50 p-3 text-center text-sm text-amber-800">
              Payment details aren't available right now. Please contact the store to complete your
              payment.
            </p>
          )}

          <div className="mt-5 flex items-center justify-center gap-1.5 text-xs text-slate-500">
            <RefreshCw className="h-3.5 w-3.5" /> Status refreshes automatically
          </div>
        </div>
      )}
    </div>
  );
}