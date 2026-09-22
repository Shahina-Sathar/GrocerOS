import { useEffect } from "react";
import { Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";

import { CartPage } from "./pages/CartPage";
import { CatalogPage } from "./pages/CatalogPage";
import { CheckoutPage } from "./pages/CheckoutPage";
import { HomePage } from "./pages/HomePage";
import { OrderPage } from "./pages/OrderPage";
import { ProductPage } from "./pages/ProductPage";
import { CartDrawer } from "./components/CartDrawer";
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

export default function App() {
  const phone = useCartStore((s) => s.phone);
  const init = useCartStore((s) => s.init);
  const navigate = useNavigate();

  // Shoppers arriving from the WhatsApp bot's "Open our store" button come to
  // shop, so send them straight to the catalogue instead of the landing page.
  // Replacing the URL also drops ?phone= so it isn't shared if they copy it.
  useEffect(() => {
    if (URL_PHONE && window.location.pathname === "/") {
      navigate("/shop", { replace: true });
    }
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
      <main id="main" className="flex-1">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/shop" element={<CatalogPage />} />
          <Route path="/products/:id" element={<ProductPage />} />
          <Route path="/cart" element={<CartPage />} />
          <Route path="/checkout" element={<CheckoutPage />} />
          <Route path="/order/:id" element={<OrderPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <Footer />
      <MobileActionBar />
      <CartDrawer />
      <PhoneSheet />
    </div>
  );
}
