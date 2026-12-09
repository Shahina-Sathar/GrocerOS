import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  ChevronLeft,
  Clock,
  Copy,
  Hourglass,
  PackageCheck,
  PackageX,
  RefreshCw,
  ShieldCheck,
  Truck,
  Wallet,
} from "lucide-react";
import toast from "react-hot-toast";

import { OrderTimeline } from "../components/OrderTimeline";
import { UpiAppPicker } from "../components/UpiAppPicker";
import { UpiQrPanel } from "../components/UpiQrPanel";
import { getApiError } from "../services/api";
import { openCashfreeCheckout } from "../services/cashfree";
import { storefrontApi } from "../services/storefrontApi";
import { useCartStore } from "../stores/cartStore";
import { formatINR } from "../utils/format";

export function OrderPage() {
  const { id } = useParams<{ id: string }>();
  const orderId = Number(id);
  const cartToken = useCartStore((s) => s.cartToken);
  const orderToken = useCartStore((s) => s.orderToken);
  const tracked = useCartStore((s) => s.orders);
  // This order's own token first. `orderToken` holds whichever order was
  // placed last, so relying on it alone meant placing a second order broke the
  // first one's page while it was still being delivered.
  const token =
    tracked?.find((o) => o.id === orderId)?.token || orderToken || cartToken || "";
  const queryClient = useQueryClient();

  const [reference, setReference] = useState("");
  const [showClaim, setShowClaim] = useState(false);

  const { data: order } = useQuery({
    queryKey: ["order", orderId],
    queryFn: () => storefrontApi.getOrder(orderId, token),
    enabled: Number.isFinite(orderId) && !!token,
    refetchInterval: 15000,
  });

  // Opening the gateway is two steps — our API mints a session, then Cashfree's
  // SDK takes over and navigates away. Nothing here marks the order paid: only
  // the verified webhook does that, so a shopper who abandons mid-flow simply
  // comes back to an order still waiting.
  const pay = useMutation({
    mutationFn: async () => {
      const session = await storefrontApi.createPaymentSession(orderId, token);
      await openCashfreeCheckout(session.payment_session_id, session.is_test_mode);
    },
    onError: (err) =>
      toast.error(getApiError(err) || "Could not start the payment — try the QR code below"),
  });

  const claim = useMutation({
    mutationFn: (ref: string) => storefrontApi.claimPayment(orderId, token, ref),
    onSuccess: (updated) => {
      queryClient.setQueryData(["order", orderId], updated);
      setShowClaim(false);
      setReference("");
      toast.success("Thanks — the store has been notified");
    },
    onError: (err) => toast.error(getApiError(err)),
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
  const claimed = order.payment_status === "claimed";
  // A pay-on-delivery order owes nothing online: no QR, no reference to give.
  const cod = order.payment_method === "cod";

  // Fulfilment is a separate axis from payment, and the one the customer keeps
  // coming back for. An older backend sends neither field, in which case the
  // page behaves exactly as it did before.
  const stage = order.delivery_status ?? "pending";
  const steps = order.timeline ?? [];
  const delivered = stage === "delivered";
  const onItsWay = stage === "out_for_delivery";
  const cancelled = stage === "cancelled";

  const copyUpi = () => {
    if (!order.upi_id) return;
    navigator.clipboard.writeText(order.upi_id).then(() => toast.success("UPI ID copied"));
  };

  // Once an order is moving, where it has got to matters more than how it was
  // paid for — "Payment received!" on an order already at the door is stale
  // news, and it was the only thing this page could ever say.
  const heading = cancelled
    ? "Order cancelled"
    : delivered
      ? "Delivered!"
      : onItsWay
        ? "On its way!"
        : paid
          ? "Payment received!"
          : cod
            ? "Order confirmed!"
            : claimed
              ? "Thanks — checking now"
              : "Order placed!";

  return (
    <div className="page max-w-xl py-10">
      <div className="animate-fade-in text-center">
        <div
          className={`mx-auto flex h-16 w-16 items-center justify-center rounded-full ${
            cancelled
              ? "bg-red-100 text-red-600"
              : paid || cod || delivered
                ? "bg-brand-100 text-brand-600"
                : "bg-amber-100 text-amber-600"
          }`}
        >
          {cancelled ? (
            <PackageX className="h-8 w-8" />
          ) : delivered ? (
            <PackageCheck className="h-9 w-9" />
          ) : onItsWay ? (
            <Truck className="h-8 w-8" />
          ) : paid ? (
            <CheckCircle2 className="h-9 w-9" />
          ) : cod ? (
            <Wallet className="h-8 w-8" />
          ) : claimed ? (
            <Hourglass className="h-8 w-8" />
          ) : (
            <Clock className="h-8 w-8" />
          )}
        </div>
        <h1 className="mt-4 font-display text-3xl font-semibold">{heading}</h1>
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

      {paid || cod || claimed ? (
        <div className="mt-8 animate-fade-in space-y-6">
          {/* Progress first. This is what the page is reopened for, and until
              now it was the one thing it could not show: the payload stopped
              at payment, so this spot held a fixed "We're preparing your
              order" from checkout until the groceries were at the door. */}
          {steps.length > 0 && (
            <div className="card p-6">
              <h2 className="text-sm font-bold uppercase tracking-wide text-slate-500">
                Your order
              </h2>
              <div className="mt-4">
                <OrderTimeline steps={steps} />
              </div>
              {!delivered && !cancelled && (
                <p className="mt-4 flex items-center justify-center gap-1.5 border-t border-slate-100 pt-4 text-xs text-slate-500">
                  <RefreshCw className="h-3.5 w-3.5" /> Updates by itself — we'll also
                  message you on WhatsApp
                </p>
              )}
            </div>
          )}

          {cod && !delivered && (
            <div className="card p-6 text-center">
              <p className="text-sm text-slate-600">
                Pay{" "}
                <span className="font-bold text-slate-900">{formatINR(order.total_amount)}</span>{" "}
                to the delivery person when your order arrives — cash or UPI, whichever suits
                you.
              </p>
            </div>
          )}

          {claimed && (
            <div className="card p-6 text-center">
              <p className="text-sm text-slate-600">
                We've told the store you've paid
                {order.payment_utr && (
                  <>
                    {" "}
                    (reference <span className="font-mono font-semibold">{order.payment_utr}</span>)
                  </>
                )}
                . They'll confirm it against their UPI app, and this page updates by itself the
                moment they do.
              </p>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-center gap-2">
            <Link to="/" className="btn-primary">
              Continue shopping
            </Link>
            <Link to="/orders" className="btn-secondary">
              My orders
            </Link>
          </div>
        </div>
      ) : (
        <div className="mt-8 animate-fade-in card p-6">
          <h2 className="text-center text-sm font-bold uppercase tracking-wide text-slate-500">
            Pay with UPI
          </h2>
          <p className="mt-2 text-center text-xs text-slate-500">
            Pay <span className="font-bold text-slate-700">{formatINR(order.total_amount)}</span>{" "}
            — the amount is filled in for you.
          </p>

          <div className="mt-5 flex flex-col items-center gap-5">
            <button
              type="button"
              onClick={() => pay.mutate()}
              disabled={pay.isPending}
              className="btn-primary w-full disabled:opacity-60"
            >
              <ShieldCheck className="h-4 w-4" aria-hidden />
              {pay.isPending ? "Opening payment…" : `Pay ${formatINR(order.total_amount)}`}
            </button>
            <p className="-mt-3 text-center text-xs text-slate-500">
              Opens Google Pay, PhonePe, Paytm or any UPI app. Cards and net banking too.
            </p>
          </div>

          {order.upi_intent ? (
            <div className="mt-5 flex flex-col items-center gap-5">
              <UpiAppPicker intent={order.upi_intent} />

              <p className="w-full border-t border-slate-100 pt-5 text-center text-xs font-bold uppercase tracking-wide text-slate-500">
                Other ways to pay
              </p>

              <UpiQrPanel
                intent={order.upi_intent}
                orderId={order.order_id}
                tone="secondary"
              />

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
                  <button type="button" onClick={copyUpi} className="btn-secondary mt-3 w-full">
                    <Copy className="h-4 w-4" /> Copy UPI ID
                  </button>
                </div>
              )}

              {/* Nothing can tell us the money arrived, so the shopper tells us
                  and the store is alerted to go and check. */}
              <div className="w-full border-t border-slate-100 pt-5">
                {showClaim ? (
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      const ref = reference.trim();
                      if (ref.length < 4) {
                        toast.error("Enter the reference number from your UPI app");
                        return;
                      }
                      claim.mutate(ref);
                    }}
                  >
                    <label htmlFor="upi-ref" className="text-sm font-semibold text-slate-700">
                      UPI reference number
                    </label>
                    <p className="mt-1 text-xs text-slate-500">
                      In your UPI app, open the payment you just made and copy the reference /
                      transaction ID (usually 12 digits).
                    </p>
                    <input
                      id="upi-ref"
                      value={reference}
                      onChange={(e) => setReference(e.target.value)}
                      inputMode="numeric"
                      autoComplete="off"
                      placeholder="e.g. 418812345678"
                      className="input-field mt-2 font-mono"
                    />
                    <div className="mt-3 flex gap-2">
                      <button
                        type="submit"
                        disabled={claim.isPending}
                        className="btn-primary flex-1"
                      >
                        {claim.isPending ? "Sending…" : "Send to store"}
                      </button>
                      <button
                        type="button"
                        onClick={() => setShowClaim(false)}
                        className="btn-secondary"
                      >
                        Cancel
                      </button>
                    </div>
                  </form>
                ) : (
                  <button
                    type="button"
                    onClick={() => setShowClaim(true)}
                    className="btn-primary w-full"
                  >
                    I've paid
                  </button>
                )}
              </div>
            </div>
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
