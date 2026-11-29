import { Link } from "react-router-dom";
import { Clock, Mail, MapPin, MessageCircle, Navigation, Phone } from "lucide-react";

import { BRAND, LEGAL } from "../content";
import { useStorefront } from "../hooks/useStorefront";
import { mapsDirectionsHref, storePhoneDigits, telHref, whatsappHref } from "../utils/contact";
import { formatHoursRange } from "../utils/hours";
import { StoreLogo } from "./StoreLogo";

export function Footer() {
  const { data: store } = useStorefront();
  const tel = telHref(store);
  const wa = whatsappHref(store);
  const directions = mapsDirectionsHref(store);
  const digits = storePhoneDigits(store);

  const item = "flex items-center gap-2.5 text-sm text-brand-100/80";
  const link = `${item} min-h-[32px] transition hover:text-white`;

  return (
    <footer className="bg-brand-950 text-brand-50">
      <div className="page grid gap-8 py-10 sm:grid-cols-2 lg:grid-cols-[1.3fr_1fr_1fr]">
        <div>
          <Link to="/" aria-label={`${BRAND.name} – shop`} className="inline-block rounded-lg">
            <StoreLogo tone="light" className="h-11" alt={BRAND.name} />
          </Link>
          <p className="mt-2 text-sm font-semibold text-accent-300">{store?.tagline || BRAND.tagline}</p>
          <p className="mt-3 max-w-xs text-sm text-brand-100/70">
            Order online and pay easily with UPI.
          </p>
        </div>

        <div className="grid content-start gap-2">
          <h2 className="text-xs font-bold uppercase tracking-[0.16em] text-white">Store</h2>
          {store && (
            <p className={item}>
              <Clock className="h-4 w-4 shrink-0 text-brand-300" aria-hidden />
              {formatHoursRange(store.open_hour, store.close_hour)}
            </p>
          )}
          {store?.address && (
            <p className={`${item} items-start`}>
              <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-brand-300" aria-hidden />
              {store.address}
            </p>
          )}
          {directions && (
            <a href={directions} target="_blank" rel="noopener noreferrer" className={link}>
              <Navigation className="h-4 w-4 shrink-0 text-brand-300" aria-hidden /> Get directions
            </a>
          )}
        </div>

        {(tel || wa) && (
          <div className="grid content-start gap-2">
            <h2 className="text-xs font-bold uppercase tracking-[0.16em] text-white">Need help?</h2>
            {tel && (
              <a href={tel} className={link}>
                <Phone className="h-4 w-4 shrink-0 text-brand-300" aria-hidden /> +{digits}
              </a>
            )}
            {wa && (
              <a href={wa} target="_blank" rel="noopener noreferrer" className={link}>
                <MessageCircle className="h-4 w-4 shrink-0 text-brand-300" aria-hidden /> Chat on WhatsApp
              </a>
            )}
          </div>
        )}
      </div>
      {/* Who is actually taking the money. Required on the site by the payment
          aggregator and, behind them, the RBI — a shopper must be able to see
          who receives their payment. See LEGAL in content.ts. */}
      <div className="border-t border-white/10">
        <div className="page grid gap-2 py-5 text-xs text-brand-100/70">
          <h2 className="text-xs font-bold uppercase tracking-[0.16em] text-white">
            Business details
          </h2>
          <p>
            This shop is operated by{" "}
            <span className="font-semibold text-brand-50">{LEGAL.name}</span>, trading as{" "}
            {BRAND.name}.
          </p>
          <div className="flex flex-wrap gap-x-5 gap-y-1">
            <a
              href={`mailto:${LEGAL.email}`}
              className="flex min-h-[32px] items-center gap-2 transition hover:text-white"
            >
              <Mail className="h-3.5 w-3.5 shrink-0 text-brand-300" aria-hidden /> {LEGAL.email}
            </a>
            <a
              href={`tel:+91${LEGAL.phone}`}
              className="flex min-h-[32px] items-center gap-2 transition hover:text-white"
            >
              <Phone className="h-3.5 w-3.5 shrink-0 text-brand-300" aria-hidden /> +91 {LEGAL.phone}
            </a>
          </div>
          {store?.address && <p>{store.address}</p>}
          <nav className="mt-1 flex flex-wrap gap-x-4 gap-y-1" aria-label="Policies">
            {[
              ["/terms", "Terms"],
              ["/privacy", "Privacy"],
              ["/refunds", "Cancellation & refunds"],
              ["/shipping", "Delivery"],
            ].map(([href, label]) => (
              <Link
                key={href}
                to={href}
                className="flex min-h-[32px] items-center underline underline-offset-2 transition hover:text-white"
              >
                {label}
              </Link>
            ))}
          </nav>
        </div>
      </div>

      <div className="border-t border-white/10">
        <div className="page flex flex-col items-center justify-between gap-2 py-5 text-xs text-brand-100/60 sm:flex-row">
          <p>© {new Date().getFullYear()} {BRAND.name}</p>
          <p>Powered by GrocerOS</p>
        </div>
      </div>
    </footer>
  );
}
