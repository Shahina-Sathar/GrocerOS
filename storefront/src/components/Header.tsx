import { useEffect, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { Clock, Leaf, Menu, MessageCircle, Phone, Search, ShoppingBag, X } from "lucide-react";

import { ANNOUNCEMENTS, BRAND } from "../content";
import { useStorefront } from "../hooks/useStorefront";
import { useTrackedOrders } from "../hooks/useTrackedOrders";
import { useCartStore } from "../stores/cartStore";
import { telHref, whatsappHref } from "../utils/contact";
import { formatHour, isOpenNow } from "../utils/hours";
import { StoreLogo } from "./StoreLogo";

const NAV = [
  { to: "/", label: "All products" },
  { to: "/cart", label: "My cart" },
  { to: "/orders", label: "My orders" },
];

function AnnouncementBar() {
  const { data: store } = useStorefront();
  const [index, setIndex] = useState(0);

  useEffect(() => {
    if (ANNOUNCEMENTS.length < 2) return;
    const t = setInterval(() => setIndex((i) => (i + 1) % ANNOUNCEMENTS.length), 5000);
    return () => clearInterval(t);
  }, []);

  const open = store ? isOpenNow(store.open_hour, store.close_hour) : null;

  return (
    <div className="bg-brand-900 text-brand-50">
      <div className="page flex min-h-[36px] items-center justify-center gap-3 py-1.5 text-center text-xs font-semibold sm:justify-between">
        <p aria-live="polite" className="truncate">
          <Leaf className="mr-1.5 inline h-3.5 w-3.5 -translate-y-px text-brand-300" aria-hidden />
          {ANNOUNCEMENTS[index]}
        </p>
        {store && (
          <p className="hidden items-center gap-1.5 sm:inline-flex">
            <Clock className="h-3.5 w-3.5" aria-hidden />
            {open
              ? `Open now · until ${formatHour(store.close_hour)}`
              : `Closed now · opens ${formatHour(store.open_hour)}`}
          </p>
        )}
      </div>
    </div>
  );
}

function SearchBox({ className = "", onDone }: { className?: string; onDone?: () => void }) {
  const navigate = useNavigate();
  const [q, setQ] = useState("");
  return (
    <form
      role="search"
      className={`relative ${className}`}
      onSubmit={(e) => {
        e.preventDefault();
        navigate(q.trim() ? `/?q=${encodeURIComponent(q.trim())}` : "/");
        onDone?.();
      }}
    >
      <label htmlFor={onDone ? "search-menu" : "search-header"} className="sr-only">
        Search products
      </label>
      <Search className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
      <input
        id={onDone ? "search-menu" : "search-header"}
        type="search"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        placeholder="Search products…"
        className="h-11 w-full rounded-pill border border-brand-900/10 bg-brand-50/60 pl-11 pr-4 text-sm text-ink outline-none transition placeholder:text-slate-500 focus:border-brand-500 focus:bg-white focus:ring-4 focus:ring-brand-100"
      />
    </form>
  );
}

export function Header() {
  const itemCount = useCartStore((s) => s.itemCount);
  const setDrawerOpen = useCartStore((s) => s.setDrawerOpen);
  const { active: activeOrders } = useTrackedOrders();
  const { data: store } = useStorefront();
  const [menuOpen, setMenuOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const location = useLocation();

  useEffect(() => setMenuOpen(false), [location.pathname, location.hash]);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const tel = telHref(store);
  const wa = whatsappHref(store);

  return (
    <>
      <AnnouncementBar />
      <header
        className={`sticky top-0 z-40 border-b bg-white/90 backdrop-blur-lg transition-shadow ${
          scrolled ? "border-brand-900/10 shadow-soft" : "border-transparent"
        }`}
      >
        <div className="page flex h-[var(--header-h)] items-center gap-3 lg:gap-6">
          <Link
            to="/"
            aria-label={`${BRAND.name} – home`}
            className="flex shrink-0 flex-col justify-center rounded-lg"
          >
            <StoreLogo className="h-9 sm:h-10" alt={BRAND.name} />
            <span className="mt-1 block max-w-[10.5rem] text-[10.5px] font-semibold leading-[1.2] text-brand-700 min-[400px]:max-w-none sm:text-xs">
              {store?.tagline || BRAND.tagline}
            </span>
          </Link>

          <nav aria-label="Main" className="ml-2 hidden items-center gap-1 xl:flex">
            {NAV.map((item) => (
              <NavLink
                key={item.label}
                to={item.to}
                end
                className={({ isActive }) =>
                  `whitespace-nowrap rounded-pill px-3 py-2 text-sm font-semibold transition ${
                    isActive && !item.to.includes("#") && location.hash === ""
                      ? "bg-brand-50 text-brand-800"
                      : "text-slate-600 hover:bg-brand-50 hover:text-brand-800"
                  }`
                }
              >
                {item.label}
                {item.to === "/orders" && activeOrders.length > 0 && (
                  <span className="ml-1.5 inline-flex h-4 min-w-[1rem] items-center justify-center rounded-full bg-accent-400 px-1 text-[10px] font-extrabold text-brand-950">
                    {activeOrders.length}
                  </span>
                )}
              </NavLink>
            ))}
          </nav>

          <SearchBox className="ml-auto hidden w-full max-w-sm md:block" />

          <div className="ml-auto flex items-center gap-2 md:ml-0">
            {wa && (
              <a
                href={wa}
                target="_blank"
                rel="noopener noreferrer"
                className="btn hidden bg-[#0F7A3F] px-4 text-white shadow-soft hover:bg-[#0B6433] xl:inline-flex"
              >
                <MessageCircle className="h-4 w-4" aria-hidden /> WhatsApp
              </a>
            )}
            {tel && (
              <a
                href={tel}
                aria-label="Call the store"
                className="hidden h-11 w-11 items-center justify-center rounded-full bg-brand-50 text-brand-800 ring-1 ring-brand-100 transition hover:bg-brand-100 lg:flex"
              >
                <Phone className="h-[18px] w-[18px]" />
              </a>
            )}

            <button
              type="button"
              onClick={() => setDrawerOpen(true)}
              aria-label={`Open cart, ${itemCount} item${itemCount === 1 ? "" : "s"}`}
              className="relative flex h-11 items-center gap-2 rounded-pill bg-brand-700 px-3.5 text-white shadow-soft transition hover:bg-brand-800 active:scale-95 sm:px-4"
            >
              <ShoppingBag className="h-5 w-5" />
              <span className="hidden text-sm font-bold sm:inline">Cart</span>
              {itemCount > 0 && (
                <span
                  key={itemCount}
                  className="flex h-5 min-w-[1.25rem] animate-pop items-center justify-center rounded-full bg-accent-400 px-1 text-[11px] font-extrabold text-brand-950"
                >
                  {itemCount}
                </span>
              )}
            </button>

            <button
              type="button"
              onClick={() => setMenuOpen((o) => !o)}
              aria-expanded={menuOpen}
              aria-controls="mobile-menu"
              aria-label={menuOpen ? "Close menu" : "Open menu"}
              className="flex h-11 w-11 items-center justify-center rounded-full text-brand-900 ring-1 ring-brand-900/10 transition hover:bg-brand-50 xl:hidden"
            >
              {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        {/* Mobile / tablet menu */}
        <div
          id="mobile-menu"
          hidden={!menuOpen}
          className="border-t border-brand-900/10 bg-white xl:hidden"
        >
          <div className="page animate-fade-in space-y-4 py-4">
            <SearchBox className="md:hidden" onDone={() => setMenuOpen(false)} />
            <nav aria-label="Mobile" className="grid gap-1">
              {NAV.map((item) => (
                <Link
                  key={item.label}
                  to={item.to}
                  className="flex min-h-[48px] items-center gap-2 rounded-2xl px-4 text-base font-semibold text-slate-700 transition hover:bg-brand-50 hover:text-brand-800"
                >
                  {item.label}
                  {item.to === "/orders" && activeOrders.length > 0 && (
                    <span className="inline-flex h-5 min-w-[1.25rem] items-center justify-center rounded-full bg-accent-400 px-1 text-[11px] font-extrabold text-brand-950">
                      {activeOrders.length}
                    </span>
                  )}
                </Link>
              ))}
            </nav>
            {(tel || wa) && (
              <div className="grid grid-cols-2 gap-2">
                {tel && (
                  <a href={tel} className="btn-secondary">
                    <Phone className="h-4 w-4" aria-hidden /> Call
                  </a>
                )}
                {wa && (
                  <a
                    href={wa}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="btn bg-[#0F7A3F] text-white hover:bg-[#0B6433]"
                  >
                    <MessageCircle className="h-4 w-4" aria-hidden /> WhatsApp
                  </a>
                )}
              </div>
            )}
          </div>
        </div>
      </header>
    </>
  );
}
