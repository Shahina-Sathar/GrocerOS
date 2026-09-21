import { Link } from "react-router-dom";
import { Clock, MapPin, MessageCircle, Navigation, Phone } from "lucide-react";

import { BRAND } from "../content";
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

  const linkCls = "inline-flex min-h-[32px] items-center text-sm text-brand-100/80 transition hover:text-white";

  return (
    <footer className="relative overflow-hidden bg-brand-950 text-brand-50">
      <div aria-hidden className="bg-grain pointer-events-none absolute inset-0 opacity-60" />
      <div className="page relative grid gap-10 py-14 sm:grid-cols-2 lg:grid-cols-[1.4fr_1fr_1.2fr_1fr]">
        <div>
          <Link to="/" aria-label={`${BRAND.name} – home`} className="inline-block rounded-lg">
            <StoreLogo tone="light" className="h-12" alt={BRAND.name} />
          </Link>
          <p className="mt-2 text-sm font-semibold text-accent-300">{store?.tagline || BRAND.tagline}</p>
          <p className="mt-4 max-w-xs text-sm leading-relaxed text-brand-100/80">
            Fresh produce, everyday groceries and household essentials, in store and online, with easy UPI
            payment.
          </p>
        </div>

        <nav aria-label="Footer">
          <h2 className="text-xs font-bold uppercase tracking-[0.16em] text-white">Quick links</h2>
          <ul className="mt-4 grid gap-1">
            <li><Link to="/" className={linkCls}>Home</Link></li>
            <li><Link to="/shop" className={linkCls}>Shop all products</Link></li>
            <li><Link to="/#offers" className={linkCls}>Today's offers</Link></li>
            <li><Link to="/#about" className={linkCls}>About us</Link></li>
            <li><Link to="/cart" className={linkCls}>Your cart</Link></li>
          </ul>
        </nav>

        {(store?.address || tel || wa || directions) && (
        <div>
          <h2 className="text-xs font-bold uppercase tracking-[0.16em] text-white">Contact</h2>
          <ul className="mt-4 grid gap-3 text-sm text-brand-100/80">
            {store?.address && (
              <li className="flex gap-2.5">
                <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-brand-300" aria-hidden />
                <span>{store.address}</span>
              </li>
            )}
            {tel && (
              <li>
                <a href={tel} className="flex items-center gap-2.5 hover:text-white">
                  <Phone className="h-4 w-4 shrink-0 text-brand-300" aria-hidden /> +{digits}
                </a>
              </li>
            )}
            {wa && (
              <li>
                <a href={wa} target="_blank" rel="noopener noreferrer" className="flex items-center gap-2.5 hover:text-white">
                  <MessageCircle className="h-4 w-4 shrink-0 text-brand-300" aria-hidden /> Chat on WhatsApp
                </a>
              </li>
            )}
            {directions && (
              <li>
                <a href={directions} target="_blank" rel="noopener noreferrer" className="flex items-center gap-2.5 hover:text-white">
                  <Navigation className="h-4 w-4 shrink-0 text-brand-300" aria-hidden /> Get directions
                </a>
              </li>
            )}
          </ul>
        </div>
        )}

        <div>
          <h2 className="text-xs font-bold uppercase tracking-[0.16em] text-white">Store hours</h2>
          {store && (
            <p className="mt-4 flex items-center gap-2.5 text-sm text-brand-100/80">
              <Clock className="h-4 w-4 shrink-0 text-brand-300" aria-hidden />
              {formatHoursRange(store.open_hour, store.close_hour)}
            </p>
          )}
          <p className="mt-2 text-xs text-brand-100/60">Order online anytime and pay easily with UPI.</p>
        </div>
      </div>
      <div className="relative border-t border-white/10">
        <div className="page flex flex-col items-center justify-between gap-2 py-5 text-xs text-brand-100/60 sm:flex-row">
          <p>© {new Date().getFullYear()} {BRAND.name}. All rights reserved.</p>
          <p>Powered by GrocerOS</p>
        </div>
      </div>
    </footer>
  );
}
