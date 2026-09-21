import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Clock,
  Leaf,
  MapPin,
  MessageCircle,
  Navigation,
  Phone,
  Quote,
  Star,
  Store,
  Tag,
  Truck,
  Zap,
} from "lucide-react";

import { ABOUT, BRAND, REVIEWS, WHY_US } from "../../content";
import type { Category, Product, StorefrontStore } from "../../types";
import { categoryStyle } from "../../utils/categoryStyle";
import { mapsDirectionsHref, mapsEmbedSrc, telHref, whatsappHref } from "../../utils/contact";
import { hasOwnPhoto } from "../../utils/format";
import { formatHoursRange, isOpenNow } from "../../utils/hours";
import { ProductCard } from "../ProductCard";
import { ProductGridSkeleton } from "../ProductGridSkeleton";

function SectionHeader({
  id,
  eyebrow,
  title,
  sub,
  action,
}: {
  id: string;
  eyebrow: string;
  title: string;
  sub?: string;
  action?: ReactNode;
}) {
  return (
    <div className="reveal flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <p className="eyebrow">
          <span className="h-px w-6 bg-brand-400" aria-hidden /> {eyebrow}
        </p>
        <h2 id={id} className="section-title mt-2">
          {title}
        </h2>
        {sub && <p className="section-sub">{sub}</p>}
      </div>
      {action}
    </div>
  );
}

/* ── 3. Shop by category ─────────────────────────────────────────────────── */

export function CategoryGrid({ categories, loading }: { categories: Category[]; loading: boolean }) {
  if (!loading && categories.length === 0) return null;
  return (
    <section aria-labelledby="cat-title" className="page py-12 sm:py-16">
      <SectionHeader
        id="cat-title"
        eyebrow="Browse the aisles"
        title="Shop by category"
        action={
          <Link to="/shop" className="btn-secondary self-start sm:self-auto">
            All products <ArrowRight className="h-4 w-4" />
          </Link>
        }
      />
      <ul className="mt-8 grid grid-cols-3 gap-2.5 sm:grid-cols-4 sm:gap-4 lg:grid-cols-6">
        {loading
          ? Array.from({ length: 6 }).map((_, i) => (
              <li key={i} className="h-28 animate-pulse sm:h-36 rounded-card bg-white ring-1 ring-brand-900/5" />
            ))
          : categories.map((cat, i) => {
              const { icon: Icon, tile } = categoryStyle(cat.name);
              return (
                <li key={cat.id} className="reveal" style={{ ["--reveal-delay" as string]: `${(i % 6) * 60}ms` }}>
                  <Link
                    to={`/shop?category=${cat.id}`}
                    className="group flex h-full min-h-[7.5rem] flex-col items-center justify-center gap-2 rounded-2xl bg-white p-2.5 text-center sm:min-h-[9rem] sm:gap-3 sm:rounded-card sm:p-4 shadow-card ring-1 ring-brand-900/5 transition duration-300 hover:-translate-y-1 hover:shadow-lift hover:ring-brand-300"
                  >
                    <span
                      className={`flex h-12 w-12 items-center justify-center rounded-2xl transition sm:h-16 sm:w-16 duration-300 group-hover:scale-110 group-hover:rotate-[-4deg] ${tile}`}
                    >
                      <Icon className="h-6 w-6 sm:h-8 sm:w-8" strokeWidth={1.75} aria-hidden />
                    </span>
                    <span className="text-xs font-bold leading-tight text-ink sm:text-sm">{cat.name}</span>
                  </Link>
                </li>
              );
            })}
      </ul>
    </section>
  );
}

/* ── 4. Today's offers / featured ─────────────────────────────────────────── */

export function OffersSection({
  products,
  loading,
  qtyByProduct,
}: {
  products: Product[];
  loading: boolean;
  qtyByProduct: Map<number, number>;
}) {
  const offers = products.filter((p) => p.is_clearance && p.clearance_price != null && Number(p.current_stock) > 0);
  const hasOffers = offers.length > 0;
  const featured = products
    .filter((p) => Number(p.current_stock) > 0)
    .sort((a, b) => Number(hasOwnPhoto(b.image_url)) - Number(hasOwnPhoto(a.image_url)));
  const list = (hasOffers ? offers : featured).slice(0, 8);

  if (!loading && list.length === 0) return null;

  return (
    <section id="offers" aria-labelledby="offers-title" className="relative isolate py-12 sm:py-16">
      <div aria-hidden className="absolute inset-x-0 top-0 -z-10 h-full bg-gradient-to-b from-accent-50 via-accent-50/60 to-transparent" />
      <div className="page">
        <SectionHeader
          id="offers-title"
          eyebrow={hasOffers ? "Limited-time deals" : "Handpicked for you"}
          title={hasOffers ? "Today's offers" : "Featured products"}
          sub={hasOffers ? "Special prices on selected items, while stocks last." : undefined}
          action={
            <Link to="/shop" className="btn-secondary self-start sm:self-auto">
              <Tag className="h-4 w-4" aria-hidden /> Shop all
            </Link>
          }
        />
        <div className="mt-8">
          {loading ? (
            <ProductGridSkeleton count={4} />
          ) : (
            <ul className="no-scrollbar -mx-4 flex snap-x snap-mandatory gap-4 overflow-x-auto px-4 pb-4 sm:-mx-6 sm:px-6 lg:mx-0 lg:grid lg:grid-cols-4 lg:overflow-visible lg:px-0">
              {list.map((p) => (
                <li key={p.id} className="w-[46%] shrink-0 snap-start sm:w-[31%] lg:w-auto">
                  <ProductCard product={p} inCartQty={qtyByProduct.get(p.id) ?? 0} />
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </section>
  );
}

/* ── 5. Why choose us ─────────────────────────────────────────────────────── */

const WHY_ICONS = { leaf: Leaf, tag: Tag, zap: Zap, truck: Truck } as const;

export function WhyUs({ store }: { store?: StorefrontStore }) {
  const radius = store?.delivery_radius_km ? Number(store.delivery_radius_km) : null;
  return (
    <section aria-labelledby="why-title" className="page py-12 sm:py-16">
      <SectionHeader id="why-title" eyebrow="The Greenland promise" title="Why shop with us" />
      <ul className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {WHY_US.map((item, i) => {
          const Icon = WHY_ICONS[item.icon];
          const body =
            item.icon === "truck" && radius
              ? `We deliver to homes within ${radius} km of the store. Order from your phone.`
              : item.body;
          return (
            <li
              key={item.title}
              className="reveal card group flex gap-4 p-5 transition duration-300 hover:-translate-y-1 hover:shadow-lift sm:block sm:p-6"
              style={{ ["--reveal-delay" as string]: `${i * 80}ms` }}
            >
              <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl sm:h-14 sm:w-14 bg-gradient-to-br from-brand-600 to-brand-800 text-white shadow-soft transition group-hover:rotate-[-6deg]">
                <Icon className="h-7 w-7" strokeWidth={1.75} aria-hidden />
              </span>
              <div>
                <h3 className="font-display text-lg font-semibold sm:mt-5 sm:text-xl">{item.title}</h3>
                <p className="mt-1 text-sm leading-relaxed text-slate-600 sm:mt-2">{body}</p>
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

/* ── 6. About ─────────────────────────────────────────────────────────────── */

export function About() {
  return (
    <section id="about" aria-labelledby="about-title" className="page py-12 sm:py-16">
      <div className="grid items-center gap-8 overflow-hidden rounded-[2rem] bg-brand-900 p-6 text-white sm:p-10 lg:grid-cols-2 lg:gap-14 lg:p-14">
        <div className={`reveal relative aspect-[4/3] overflow-hidden rounded-3xl bg-gradient-to-br from-brand-600 to-brand-800 ring-1 ring-white/10 ${ABOUT.image ? "" : "hidden lg:block"}`}>
          {ABOUT.image ? (
            <img
              src={ABOUT.image}
              alt={`Inside ${BRAND.name}`}
              loading="lazy"
              decoding="async"
              className="h-full w-full object-cover"
            />
          ) : (
            <div className="flex h-full flex-col items-center justify-center gap-3 p-6 text-center">
              <Store className="h-14 w-14 text-brand-200" strokeWidth={1.5} aria-hidden />
              <p className="text-sm font-semibold text-brand-100">Store photo coming soon</p>
              {/* PLACEHOLDER – set ABOUT.image in src/content.ts to a real store photo. */}
            </div>
          )}
        </div>
        <div className="reveal">
          <p className="eyebrow text-brand-300">
            <span className="h-px w-6 bg-brand-300" aria-hidden /> About us
          </p>
          <h2 id="about-title" className="section-title mt-2 text-white">
            {ABOUT.title}
          </h2>
          {ABOUT.paragraphs.map((p) => (
            <p key={p} className="mt-4 text-base leading-relaxed text-brand-50/85">
              {p}
            </p>
          ))}
          <Link to="/shop" className="btn-accent mt-7">
            Start shopping <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </div>
    </section>
  );
}

/* ── 7. Reviews ───────────────────────────────────────────────────────────── */

export function Reviews() {
  if (REVIEWS.length === 0) return null;
  return (
    <section aria-labelledby="reviews-title" className="page py-12 sm:py-16">
      <SectionHeader id="reviews-title" eyebrow="Kind words" title="What our customers say" />
      <ul className="mt-8 grid gap-4 md:grid-cols-3">
        {REVIEWS.map((r, i) => (
          <li
            key={i}
            className="reveal card relative flex flex-col p-6"
            style={{ ["--reveal-delay" as string]: `${i * 80}ms` }}
          >
            <Quote className="absolute right-5 top-5 h-8 w-8 text-brand-100" aria-hidden />
            <div className="flex items-center gap-0.5" role="img" aria-label={`${r.rating} out of 5 stars`}>
              {Array.from({ length: 5 }).map((_, s) => (
                <Star
                  key={s}
                  className={`h-4 w-4 ${s < r.rating ? "fill-accent-400 text-accent-400" : "text-slate-200"}`}
                  aria-hidden
                />
              ))}
            </div>
            <blockquote className="mt-4 flex-1 text-base leading-relaxed text-slate-700">“{r.text}”</blockquote>
            <div className="mt-5 flex items-center gap-3">
              <span className="flex h-10 w-10 items-center justify-center rounded-full bg-brand-100 font-bold text-brand-800">
                {r.name.charAt(0)}
              </span>
              <div className="min-w-0">
                <p className="text-sm font-bold text-ink">{r.name}</p>
                <p className="text-xs text-slate-500">{r.area}</p>
              </div>
              {r.placeholder && <span className="placeholder-tag ml-auto">Sample review</span>}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

/* ── 8. Visit us ──────────────────────────────────────────────────────────── */

export function VisitUs({ store }: { store?: StorefrontStore }) {
  const tel = telHref(store);
  const wa = whatsappHref(store);
  const directions = mapsDirectionsHref(store);
  const embed = mapsEmbedSrc(store);
  const open = store ? isOpenNow(store.open_hour, store.close_hour) : null;

  return (
    <section id="visit" aria-labelledby="visit-title" className="page py-12 sm:py-16">
      <SectionHeader id="visit-title" eyebrow="Come say hello" title="Visit our store" />
      <div className="mt-8 grid gap-4 lg:grid-cols-[1fr_1.4fr]">
        <div className="reveal card flex flex-col gap-6 p-6 sm:p-8">
          <div className="flex gap-4">
            <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-brand-100 text-brand-700">
              <MapPin className="h-6 w-6" aria-hidden />
            </span>
            <div>
              <h3 className="text-sm font-bold uppercase tracking-wide text-slate-500">Address</h3>
              <p className="mt-1 text-base font-semibold text-ink">
                {store?.address || "Address coming soon"}
                {/* PLACEHOLDER – set the store address in GrocerOS store settings. */}
              </p>
            </div>
          </div>
          <div className="flex gap-4">
            <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-brand-100 text-brand-700">
              <Clock className="h-6 w-6" aria-hidden />
            </span>
            <div>
              <h3 className="text-sm font-bold uppercase tracking-wide text-slate-500">Opening hours</h3>
              {store && (
                <p className="mt-1 text-base font-semibold text-ink">
                  {formatHoursRange(store.open_hour, store.close_hour)}
                </p>
              )}
              {open !== null && (
                <p className={`mt-1 text-sm font-bold ${open ? "text-brand-600" : "text-accent-700"}`}>
                  {open ? "● Open now" : "● Closed right now"}
                </p>
              )}
            </div>
          </div>

          <div className="mt-auto grid gap-2 sm:grid-cols-2">
            {tel && (
              <a href={tel} className="btn-primary">
                <Phone className="h-4 w-4" aria-hidden /> Call the store
              </a>
            )}
            {wa && (
              <a
                href={wa}
                target="_blank"
                rel="noopener noreferrer"
                className="btn bg-[#0F7A3F] text-white hover:bg-[#0B6433]"
              >
                <MessageCircle className="h-4 w-4" aria-hidden /> WhatsApp us
              </a>
            )}
            {directions && (
              <a
                href={directions}
                target="_blank"
                rel="noopener noreferrer"
                className="btn-secondary sm:col-span-2"
              >
                <Navigation className="h-4 w-4" aria-hidden /> Get directions
              </a>
            )}
          </div>
        </div>

        <div className="reveal overflow-hidden rounded-card bg-brand-50 shadow-card ring-1 ring-brand-900/5">
          {embed ? (
            <iframe
              title={`Map showing ${BRAND.name}`}
              src={embed}
              loading="lazy"
              referrerPolicy="no-referrer-when-downgrade"
              className="h-full min-h-[320px] w-full border-0"
            />
          ) : (
            <div className="flex h-full min-h-[200px] flex-col items-center justify-center gap-2 p-6 text-center text-brand-800 lg:min-h-[320px]">
              <MapPin className="h-10 w-10" aria-hidden />
              <p className="font-semibold">Map coming soon</p>
              <p className="max-w-xs text-sm text-slate-600">
                {/* PLACEHOLDER – add latitude/longitude or address in GrocerOS to show the map. */}
                Call or WhatsApp us and we'll help you find the way.
              </p>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
