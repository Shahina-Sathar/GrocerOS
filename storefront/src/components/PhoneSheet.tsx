import { useState } from "react";
import toast from "react-hot-toast";
import { ArrowRight, Lock, X } from "lucide-react";

import { BRAND } from "../content";
import { useDialog } from "../hooks/useDialog";
import { getApiError } from "../services/api";
import { useCartStore } from "../stores/cartStore";
import { StoreLogo } from "./StoreLogo";

/**
 * Asks for the shopper's phone the first time they add to cart (browsing is
 * open to everyone). The phone keys their cart and delivery.
 */
export function PhoneSheet() {
  const open = useCartStore((s) => s.phonePromptOpen);
  const pending = useCartStore((s) => s.pendingAdd);
  const close = useCartStore((s) => s.closePhonePrompt);
  const init = useCartStore((s) => s.init);
  const [phone, setPhone] = useState("");
  const [loading, setLoading] = useState(false);
  const panelRef = useDialog<HTMLFormElement>(open, close);

  if (!open) return null;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = phone.replace(/[^\d]/g, "");
    if (cleaned.length < 8) {
      toast.error("Please enter a valid phone number");
      return;
    }
    const name = pending?.name;
    setLoading(true);
    try {
      await init(cleaned);
      toast.success(name ? `Added ${name}` : "Welcome to Greenland!");
    } catch (err) {
      toast.error(getApiError(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center sm:items-center sm:p-4" role="presentation">
      <div className="absolute inset-0 animate-fade-in bg-brand-950/50 backdrop-blur-sm" onClick={close} />
      <form
        ref={panelRef}
        onSubmit={submit}
        role="dialog"
        aria-modal="true"
        aria-labelledby="phone-sheet-title"
        className="relative w-full max-w-md animate-slide-up rounded-t-[2rem] bg-white p-6 pb-[max(1.5rem,env(safe-area-inset-bottom))] shadow-2xl sm:animate-scale-in sm:rounded-[2rem] sm:p-8"
      >
        <button
          type="button"
          onClick={close}
          aria-label="Close"
          className="absolute right-4 top-4 flex h-11 w-11 items-center justify-center rounded-full text-slate-500 transition hover:bg-brand-50"
        >
          <X className="h-5 w-5" />
        </button>
        <StoreLogo className="h-10" alt={BRAND.name} />
        <h2 id="phone-sheet-title" className="mt-5 font-display text-2xl font-semibold">
          Almost there!
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          Enter your mobile number to start your cart. We'll use it only for your order and delivery.
        </p>
        <label htmlFor="phone-input" className="mt-5 block text-xs font-bold uppercase tracking-wide text-slate-500">
          Mobile number
        </label>
        <div className="mt-1.5 flex items-center rounded-2xl border border-brand-100 bg-white px-4 transition focus-within:border-brand-500 focus-within:ring-4 focus-within:ring-brand-100">
          <span className="pr-2 text-base font-semibold text-slate-500">+91</span>
          <input
            id="phone-input"
            data-autofocus
            type="tel"
            inputMode="numeric"
            autoComplete="tel-national"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder="98765 43210"
            className="h-12 w-full bg-transparent text-base outline-none"
          />
        </div>
        <button type="submit" disabled={loading} className="btn-primary mt-5 w-full text-base">
          {loading ? "Starting your cart…" : pending ? "Continue & add to cart" : "Continue"}
          {!loading && <ArrowRight className="h-4 w-4" />}
        </button>
        <p className="mt-4 flex items-center justify-center gap-1.5 text-xs text-slate-500">
          <Lock className="h-3.5 w-3.5" aria-hidden /> No account or password needed
        </p>
      </form>
    </div>
  );
}
