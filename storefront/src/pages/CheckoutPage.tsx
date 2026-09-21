import { useState } from "react";
import { useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import { Lock, MapPin, User } from "lucide-react";

import { getApiError } from "../services/api";
import { storefrontApi } from "../services/storefrontApi";
import { useCartStore } from "../stores/cartStore";
import { formatINR } from "../utils/format";

export function CheckoutPage() {
  const navigate = useNavigate();
  const { items, subtotal, cartToken } = useCartStore();
  const phone = useCartStore((s) => s.phone);

  const [name, setName] = useState("");
  const [address, setAddress] = useState("");
  const [notes, setNotes] = useState("");
  const [loading, setLoading] = useState(false);

  const phoneValue = phone ?? "";

  const placeOrder = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return toast.error("Please enter your name");
    if (address.trim().length < 5) return toast.error("Please enter your delivery address");
    if (items.length === 0) return toast.error("Your cart is empty");

    setLoading(true);
    try {
      const order = await storefrontApi.checkout({
        name: name.trim(),
        delivery_address: address.trim(),
        phone: phoneValue || undefined,
        notes: notes.trim() || undefined,
      });
      // Remember the token used for this order (its cart is converted after
      // checkout), then clear the cart and establish a fresh active cart so
      // the customer can keep shopping.
      useCartStore.setState({ orderToken: cartToken, items: [], itemCount: 0, subtotal: 0 });
      try {
        const fresh = await storefrontApi.getOrCreateCart(phoneValue || "");
        useCartStore.getState().applyCart(fresh);
      } catch {
        // Non-fatal: the next init will reconcile the cart.
      }
      navigate(`/order/${order.order_id}`, { replace: true });
    } catch (err) {
      toast.error(getApiError(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page max-w-3xl py-8">
      <h1 className="font-display text-3xl font-semibold sm:text-4xl">Checkout</h1>
      <p className="mt-1 text-sm text-slate-500">Almost done — tell us where to deliver.</p>

      <form onSubmit={placeOrder} className="mt-5 space-y-5">
        <div className="space-y-3 card p-5">
          <h2 className="text-sm font-bold uppercase tracking-wide text-slate-500">Delivery details</h2>

          <label className="block">
            <span className="mb-1 flex items-center gap-1.5 text-xs font-bold text-slate-600">
              <User className="h-3.5 w-3.5" /> Full name
            </span>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Your name"
              className="input-field"
            />
          </label>

          <label className="block">
            <span className="mb-1 flex items-center gap-1.5 text-xs font-bold text-slate-600">
              Phone
            </span>
            <input
              type="tel"
              value={phoneValue}
              onChange={(e) => useCartStore.setState({ phone: e.target.value.replace(/[^\d]/g, "") })}
              placeholder="Phone number"
              className="input-field"
            />
          </label>

          <label className="block">
            <span className="mb-1 flex items-center gap-1.5 text-xs font-bold text-slate-600">
              <MapPin className="h-3.5 w-3.5" /> Delivery address
            </span>
            <textarea
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              rows={3}
              placeholder="House no, street, area, landmark…"
              className="input-field resize-none"
            />
          </label>

          <label className="block">
            <span className="mb-1 block text-xs font-bold text-slate-600">Notes (optional)</span>
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="e.g. call when you arrive"
              className="input-field"
            />
          </label>
        </div>

        <div className="card p-5">
          <h2 className="text-sm font-bold uppercase tracking-wide text-slate-500">Order summary</h2>
          <ul className="mt-3 space-y-2">
            {items.map((item) => (
              <li key={item.id} className="flex items-center justify-between text-sm">
                <span className="text-slate-700">
                  {item.name}{" "}
                  <span className="text-slate-500">× {Number(item.quantity)}</span>
                </span>
                <span className="font-semibold tabular-nums text-slate-900">
                  {formatINR(item.line_total)}
                </span>
              </li>
            ))}
          </ul>
          <div className="mt-3 flex items-center justify-between border-t border-dashed border-slate-200 pt-3">
            <span className="text-sm font-semibold text-slate-600">Total</span>
            <span className="text-xl font-extrabold tabular-nums text-slate-900">
              {formatINR(subtotal)}
            </span>
          </div>
        </div>

        <button type="submit" disabled={loading} className="btn-accent w-full text-base">
          <Lock className="h-4 w-4" />
          {loading ? "Placing order…" : `Place order · ${formatINR(subtotal)}`}
        </button>
        <p className="pb-6 text-center text-xs text-slate-500">
          {cartToken ? "You'll pay via UPI right after placing your order." : "Secure checkout."}
        </p>
      </form>
    </div>
  );
}