import { useEffect } from "react";
import { Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";

import { CartPage } from "./pages/CartPage";
import { CatalogPage } from "./pages/CatalogPage";
import { CheckoutPage } from "./pages/CheckoutPage";
import { OrderPage } from "./pages/OrderPage";
import { OrdersPage } from "./pages/OrdersPage";
import { PayTestPage } from "./pages/PayTestPage";
import { PrivacyPage } from "./pages/PrivacyPage";
import { RefundPage } from "./pages/RefundPage";
import { ShippingPage } from "./pages/ShippingPage";
import { TermsPage } from "./pages/TermsPage";
import { TrackPage } from "./pages/TrackPage";
import { ProductPage } from "./pages/ProductPage";
import { ActiveOrderBanner } from "./components/ActiveOrderBanner";
import { CartDrawer } from "./components/CartDrawer";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { Footer } from "./components/Footer";
import { Header } from "./components/Header";
import { MobileActionBar } from "./components/MobileActionBar";
import { PhoneSheet } from "./components/PhoneSheet";
import { useCartStore } from "./stores/cartStore";

// Phone from the WhatsApp deep link (?phone=...). Read once — it's stable for
// the lifetime of the page.
const URL_PHONE = new URLSearchParams(window.location.search).get("phone");

/** Scroll to top on page change, or to the #section when the URL has a hash. */
function ScrollManager() {
  const { pathname, hash } = useLocation();
  useEffect(() => {
    if (!hash) {
      window.scrollTo({ top: 0 });
      return;
    }
    // Wait a frame so the target section has rendered.
    const id = requestAnimationFrame(() => {
      document.getElementById(hash.slice(1))?.scrollIntoView({ behavior: "smooth", block: "start" });
    });
    return () => cancelAnimationFrame(id);
  }, [pathname, hash]);
  return null;
}

/** Old /shop links (website, sent WhatsApp messages) now open the shop at "/". */
function ShopRedirect() {
  const { search } = useLocation();
  return <Navigate to={`/${search}`} replace />;
}

export default function App() {
  const phone = useCartStore((s) => s.phone);
  const init = useCartStore((s) => s.init);
  const navigate = useNavigate();

  // Drop ?phone= from the address bar once it's been read, so it isn't shared
  // if the shopper copies the link. Other params (category, q) are kept.
  useEffect(() => {
    if (!URL_PHONE) return;
    const params = new URLSearchParams(window.location.search);
    params.delete("phone");
    const qs = params.toString();
    navigate(`${window.location.pathname}${qs ? `?${qs}` : ""}${window.location.hash}`, { replace: true });
  }, [navigate]);

  // Browsing is open to everyone. When we already know the shopper's phone
  // (WhatsApp deep link or a previous visit) the cart is restored in the
  // background; otherwise the phone is asked on the first "Add".
  useEffect(() => {
    const target = URL_PHONE || phone;
    if (target) {
      init(target).catch(() => {
        useCartStore.getState().reset();
      });
    }
  }, [init, phone]);

  return (
    <div className="pb-mobile-bar flex min-h-screen flex-col">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded-pill focus:bg-white focus:px-4 focus:py-2 focus:font-bold focus:shadow-lift"
      >
        Skip to content
      </a>
      <ScrollManager />
      <Header />
      {/* Under the header on every page: a shopper who closed the order tab has
          no reason to go looking for it again, so the shop carries the
          reminder. */}
      <ActiveOrderBanner />
      <main id="main" className="flex-1">
        {/* Wraps the pages, not the chrome: a crash inside a page still leaves
            the header, footer and phone buttons usable. */}
        <ErrorBoundary>
          <Routes>
            <Route path="/" element={<CatalogPage />} />
            <Route path="/shop" element={<ShopRedirect />} />
            <Route path="/products/:id" element={<ProductPage />} />
            <Route path="/cart" element={<CartPage />} />
            <Route path="/checkout" element={<CheckoutPage />} />
            <Route path="/order/:id" element={<OrderPage />} />
            <Route path="/orders" element={<OrdersPage />} />
            {/* Where the tracking link in a customer's WhatsApp message lands.
                It carries the order token, because a link tapped out of
                WhatsApp may open a browser that has never seen this shop. */}
            <Route path="/t/:ref" element={<TrackPage />} />
            {/* Required by the payment aggregator, and linked from the footer
                of every page so a shopper can read them before paying. */}
            <Route path="/terms" element={<TermsPage />} />
            <Route path="/privacy" element={<PrivacyPage />} />
            <Route path="/refunds" element={<RefundPage />} />
            <Route path="/shipping" element={<ShippingPage />} />
            {/* Temporary UPI deep-link diagnostics; not linked from anywhere. */}
            <Route path="/pay-test" element={<PayTestPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </ErrorBoundary>
      </main>
      <Footer />
      <MobileActionBar />
      <CartDrawer />
      <PhoneSheet />
    </div>
  );
}
