import { useState, useEffect, useRef, FormEvent } from "react";
import { Card, Button, Input, Select } from "../components/ui";
import { Badge } from "../components/ui/Badge";
import { productService } from "../services/productService";
import { saleService, Sale, SaleCreate } from "../services/saleService";
import { getApiError } from "../services/api";
import { useAuth } from "../contexts/AuthContext";
import { formatMoney } from "../utils/formatters";
import { categoryService } from "../services/categoryService";
import { unitService } from "../services/unitService";
import { Product, ApiProduct } from "../types/product";
import { Category } from "../types/category";
import { Unit } from "../types/unit";
import { whatsappOrderService } from "../services/whatsappOrderService";
import { useWebOrderAlerts } from "../hooks/useWebOrderAlerts";
import {
  DELIVERY_STATUS_COLOR,
  NEXT_DELIVERY_STATUSES,
  deliveryActionLabel,
  deliveryStatusLabel,
  notifiesCustomer,
} from "../utils/orderStatus";

interface CartItem {
  product: Product;
  quantity: number;
  unitPrice: number;
  lineTotal: number;
}

type ViewMode = "pos" | "history" | "invoice" | "whatsapp" | "web";

export function BillingPage() {
  const { user } = useAuth();
  const [viewMode, setViewMode] = useState<ViewMode>("pos");

  // Product search
  const [query, setQuery] = useState("");
  const [products, setProducts] = useState<Product[]>([]);
  const [searchResults, setSearchResults] = useState<Product[]>([]);
  const [showResults, setShowResults] = useState(false);
  const searchRef = useRef<HTMLInputElement>(null);

  // Cart
  const [cart, setCart] = useState<CartItem[]>([]);

  // Checkout
  const [customerName, setCustomerName] = useState("");
  const [customerPhone, setCustomerPhone] = useState("");
  const [paymentMethod, setPaymentMethod] = useState("cash");
  const [discount, setDiscount] = useState("0");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // Sales history
  const [sales, setSales] = useState<Sale[]>([]);
  const [isLoadingSales, setIsLoadingSales] = useState(false);

  // WhatsApp orders
  const [whatsappOrders, setWhatsappOrders] = useState<Sale[]>([]);
  const [isLoadingWhatsapp, setIsLoadingWhatsapp] = useState(false);

  // Web storefront orders
  // Web orders come from the polling hook, not local state, so the list and
  // the badge can never disagree.
  const webAlerts = useWebOrderAlerts();
  const webOrders = webAlerts.orders;
  const isLoadingWeb = webAlerts.isLoading;

  // Invoice view
  const [lastSale, setLastSale] = useState<Sale | null>(null);

  // Load products on mount
  useEffect(() => {
    const load = async () => {
      try {
        const [apiProducts, cats, us] = await Promise.all([
          productService.getAll({ include_inactive: false }),
          categoryService.getAll(),
          unitService.getAll(),
        ]);
        const catsById = new Map(cats.map((c) => [c.id, c]));
        const usById = new Map(us.map((u) => [u.id, u]));
        setProducts(
          apiProducts.map((p) => ({
            id: p.id,
            name: p.name,
            sku: p.sku,
            barcode: p.barcode,
            category: catsById.get(p.category_id)?.name ?? "",
            categoryId: p.category_id,
            unit: usById.get(p.unit_id)?.symbol ?? "",
            unitId: p.unit_id,
            productType: p.product_type,
            stock: Number(p.inventory?.current_stock ?? 0),
            lowStockThreshold: Number(p.low_stock_threshold),
            purchasePrice: Number(p.purchase_price),
            sellingPrice: Number(p.selling_price),
          }))
        );
      } catch (err) {
        setError(getApiError(err));
      }
    };
    load();
  }, []);

  // Search products
  useEffect(() => {
    if (!query.trim()) {
      setSearchResults([]);
      setShowResults(false);
      return;
    }
    const q = query.toLowerCase();
    const results = products.filter(
      (p) =>
        p.name.toLowerCase().includes(q) ||
        (p.sku && p.sku.toLowerCase().includes(q)) ||
        (p.barcode && p.barcode.toLowerCase().includes(q))
    );
    setSearchResults(results);
    setShowResults(true);
  }, [query, products]);

  const addToCart = (product: Product) => {
    const existing = cart.find((item) => item.product.id === product.id);
    if (existing) {
      setCart(
        cart.map((item) =>
          item.product.id === product.id
            ? {
                ...item,
                quantity: item.quantity + 1,
                lineTotal: (item.quantity + 1) * item.unitPrice,
              }
            : item
        )
      );
    } else {
      setCart([
        ...cart,
        {
          product,
          quantity: 1,
          unitPrice: product.sellingPrice,
          lineTotal: product.sellingPrice,
        },
      ]);
    }
    setQuery("");
    setShowResults(false);
    searchRef.current?.focus();
  };

  const updateCartQuantity = (productId: number, quantity: number) => {
    if (quantity <= 0) {
      setCart(cart.filter((item) => item.product.id !== productId));
      return;
    }
    setCart(
      cart.map((item) =>
        item.product.id === productId
          ? { ...item, quantity, lineTotal: quantity * item.unitPrice }
          : item
      )
    );
  };

  const removeFromCart = (productId: number) => {
    setCart(cart.filter((item) => item.product.id !== productId));
  };

  const subtotal = cart.reduce((sum, item) => sum + item.lineTotal, 0);
  const discountValue = Number(discount) || 0;
  const total = Math.max(0, subtotal - discountValue);

  const handleCheckout = async (e: FormEvent) => {
    e.preventDefault();
    if (cart.length === 0) return;

    setIsSubmitting(true);
    setError("");
    setSuccess("");

    try {
      const payload: SaleCreate = {
        customer_name: customerName.trim() || null,
        customer_phone: customerPhone.trim() || null,
        sale_date: new Date().toISOString().slice(0, 10),
        payment_method: paymentMethod,
        discount: discountValue,
        items: cart.map((item) => ({
          product_id: item.product.id,
          quantity: item.quantity,
          unit_price: item.unitPrice,
        })),
      };

      const sale = await saleService.create(payload);
      setLastSale(sale);
      setSuccess(`Sale #${sale.id} completed! Rs ${formatMoney(sale.total_amount)}`);
      setCart([]);
      setCustomerName("");
      setCustomerPhone("");
      setDiscount("0");
      setViewMode("invoice");
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setIsSubmitting(false);
    }
  };

  const loadSales = async () => {
    setIsLoadingSales(true);
    setError("");
    try {
      const list = await saleService.getAll();
      setSales(list);
      setViewMode("history");
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setIsLoadingSales(false);
    }
  };

  const loadWhatsappOrders = async () => {
    setIsLoadingWhatsapp(true);
    setError("");
    try {
      const orders = await whatsappOrderService.getWhatsAppOrders(50);
      setWhatsappOrders(orders);
      setViewMode("whatsapp");
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setIsLoadingWhatsapp(false);
    }
  };

  const loadWebOrders = async () => {
    // The hook already polls, so opening the tab just refreshes immediately
    // and clears the badge rather than fetching the world again.
    setViewMode("web");
    webAlerts.markSeen();
    await webAlerts.refresh();
  };

  const updateWebPayment = async (saleId: number, paymentStatus: string) => {
    setError("");
    setSuccess("");
    try {
      await saleService.updatePaymentStatus(saleId, paymentStatus);
      // Re-read rather than patch locally: the poll is the authority and
      // would overwrite an optimistic edit within the half minute anyway.
      await webAlerts.refresh();
      setSuccess(`Order #${saleId} payment marked as "${paymentStatus}"`);
    } catch (err) {
      setError(getApiError(err));
    }
  };

  const updateWebDelivery = async (saleId: number, status: string) => {
    setError("");
    setSuccess("");
    try {
      await whatsappOrderService.updateDeliveryStatus(saleId, status);
      // Re-read rather than patch locally: the poll is the authority and
      // would overwrite an optimistic edit within the half minute anyway.
      await webAlerts.refresh();
      setSuccess(`Order #${saleId} marked as "${status}"`);
    } catch (err) {
      setError(getApiError(err));
    }
  };

  const updateWhatsappStatus = async (saleId: number, status: string) => {
    setError("");
    setSuccess("");
    try {
      await whatsappOrderService.updateDeliveryStatus(saleId, status);
      setWhatsappOrders((prev) =>
        prev.map((o) => (o.id === saleId ? { ...o, delivery_status: status } : o))
      );
      setSuccess(`Order #${saleId} marked as "${status}"`);
    } catch (err) {
      setError(getApiError(err));
    }
  };

  // Keyboard shortcut: F8 for focus search
  useEffect(() => {
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "F8") {
        e.preventDefault();
        searchRef.current?.focus();
      }
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, []);

  const cartRef = useRef<HTMLDivElement>(null);
  const scrollToCart = () => {
    cartRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>
      )}
      {success && (
        <div className="rounded-md border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-800">{success}</div>
      )}

      {/* Mode switcher */}
      <div className="flex gap-2">
        <Button
          variant={viewMode === "pos" ? "primary" : "secondary"}
          size="sm"
          onClick={() => setViewMode("pos")}
        >
          POS
        </Button>
        <Button
          variant={viewMode === "history" ? "primary" : "secondary"}
          size="sm"
          onClick={loadSales}
        >
          Sales History
        </Button>
        <Button
          variant={viewMode === "whatsapp" ? "primary" : "secondary"}
          size="sm"
          onClick={loadWhatsappOrders}
        >
          WhatsApp Orders
        </Button>
        <Button
          variant={viewMode === "web" ? "primary" : "secondary"}
          size="sm"
          onClick={loadWebOrders}
        >
          Web Orders
          {webAlerts.needsAttention > 0 && (
            <span className="ml-2 inline-flex min-w-[1.25rem] items-center justify-center rounded-full bg-red-600 px-1.5 py-0.5 text-xs font-bold text-white">
              {webAlerts.needsAttention}
            </span>
          )}
        </Button>
        {/* Silenceable on purpose: an alert nobody can turn off gets the whole
            tab closed, which loses the badge too. */}
        <button
          type="button"
          onClick={webAlerts.toggleMuted}
          title={webAlerts.muted ? "Order sound is off" : "Order sound is on"}
          aria-label={webAlerts.muted ? "Turn order sound on" : "Turn order sound off"}
          className="rounded-lg border border-slate-300 px-2 py-1 text-sm text-slate-600 hover:bg-slate-50"
        >
          {webAlerts.muted ? "🔇" : "🔔"}
        </button>
      </div>

      {/* Mobile cart sticky bar (visible only when cart has items) */}
      {viewMode === "pos" && cart.length > 0 && (
        <button
          onClick={scrollToCart}
          className="fixed bottom-20 left-3 right-3 z-30 flex items-center justify-between rounded-lg bg-teal-700 px-4 py-3 text-white shadow-lg lg:hidden"
          type="button"
        >
          <span className="text-sm font-medium">
            Cart ({cart.length} {cart.length === 1 ? "item" : "items"})
          </span>
          <span className="text-base font-bold">₹ {formatMoney(total)}</span>
        </button>
      )}

      {viewMode === "pos" && (
        <div className="grid gap-6 xl:grid-cols-[1fr_380px]">
          {/* Left: Product Search + Cart */}
          <div className="space-y-4">
            {/* Search */}
            <Card padding="none">
              <div className="relative p-4">
                <label className="flex h-12 items-center gap-3 rounded-lg border-2 border-teal-500 bg-white px-4 text-sm shadow-sm">
                  <svg className="h-5 w-5 shrink-0 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                  </svg>
                  <input
                    ref={searchRef}
                    className="w-full bg-transparent text-base outline-none placeholder:text-slate-400"
                    placeholder="Search products by name, SKU, or barcode... (F8)"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    onFocus={() => query.trim() && setShowResults(true)}
                    onBlur={() => setTimeout(() => setShowResults(false), 200)}
                    autoFocus
                  />
                </label>

                {showResults && searchResults.length > 0 && (
                  <div className="absolute left-4 right-4 top-full z-10 mt-1 max-h-64 overflow-y-auto rounded-md border border-slate-200 bg-white shadow-lg">
                    {searchResults.map((product) => (
                      <button
                        key={product.id}
                        className="flex w-full items-center justify-between px-4 py-3 text-left hover:bg-teal-50 border-b border-slate-100 last:border-0"
                        onMouseDown={() => addToCart(product)}
                        type="button"
                      >
                        <div className="min-w-0">
                          <p className="truncate font-medium">{product.name}</p>
                          <p className="text-xs text-slate-500">
                            {product.category} · Stock: {product.stock} {product.unit}
                          </p>
                        </div>
                        <span className="shrink-0 font-medium">Rs {formatMoney(product.sellingPrice)}</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </Card>

            {/* Quick Product Grid */}
            <Card>
              <h2 className="mb-3 text-sm font-semibold text-slate-600">QUICK PRODUCTS</h2>
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-4">
                {products.slice(0, 12).map((product) => (
                  <button
                    key={product.id}
                    className="min-h-[72px] rounded-md border border-slate-200 p-3 text-left hover:border-teal-300 hover:bg-teal-50"
                    onClick={() => addToCart(product)}
                    type="button"
                  >
                    <p className="truncate text-sm font-medium">{product.name}</p>
                    <p className="text-xs text-slate-500">Rs {formatMoney(product.sellingPrice)}</p>
                    <p className="text-xs text-slate-400">
                      {product.stock} {product.unit}
                    </p>
                  </button>
                ))}
              </div>
            </Card>
          </div>

          {/* Right: Cart + Checkout */}
          <div ref={cartRef}>
          <Card padding="none">
            <div className="border-b border-slate-200 px-4 py-3">
              <h2 className="text-base font-semibold">
                Cart
                {cart.length > 0 && (
                  <span className="ml-2 text-sm font-normal text-slate-500">({cart.length} items)</span>
                )}
              </h2>
            </div>

            {cart.length === 0 ? (
              <div className="px-4 py-12 text-center text-sm text-slate-500">
                Search and add products to start billing
              </div>
            ) : (
              <div className="divide-y divide-slate-100">
                {cart.map((item) => (
                  <div key={item.product.id} className="px-4 py-3">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-medium">{item.product.name}</p>
                        <p className="text-xs text-slate-500">Rs {formatMoney(item.unitPrice)} each</p>
                      </div>
                      <p className="shrink-0 font-medium">Rs {formatMoney(item.lineTotal)}</p>
                    </div>
                    <div className="mt-2 flex items-center gap-2">
                      <button
                        className="flex h-9 w-9 items-center justify-center rounded-md border border-slate-300 text-base hover:bg-slate-100 sm:h-7 sm:w-7 sm:text-sm"
                        onClick={() => updateCartQuantity(item.product.id, item.quantity - 1)}
                        type="button"
                      >
                        −
                      </button>
                      <input
                        className="h-9 w-16 rounded-md border border-slate-300 px-2 text-center text-base sm:h-7 sm:text-sm"
                        type="number"
                        min="0"
                        step="0.5"
                        value={item.quantity}
                        onChange={(e) => {
                          const q = Number(e.target.value);
                          if (!isNaN(q)) updateCartQuantity(item.product.id, q);
                        }}
                      />
                      <button
                        className="flex h-9 w-9 items-center justify-center rounded-md border border-slate-300 text-base hover:bg-slate-100 sm:h-7 sm:w-7 sm:text-sm"
                        onClick={() => updateCartQuantity(item.product.id, item.quantity + 1)}
                        type="button"
                      >
                        +
                      </button>
                      <button
                        className="ml-auto rounded-md p-1 text-red-500 hover:bg-red-50"
                        onClick={() => removeFromCart(item.product.id)}
                        type="button"
                        title="Remove"
                      >
                        <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                          <path strokeLinecap="round" strokeLinejoin="round" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                        </svg>
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}

            {cart.length > 0 && (
              <form onSubmit={handleCheckout} className="border-t border-slate-200">
                <div className="space-y-3 px-4 py-4">
                  <div className="grid grid-cols-2 gap-3">
                    <Input
                      label="Customer name"
                      value={customerName}
                      onChange={(e) => setCustomerName(e.target.value)}
                      placeholder="Walk-in"
                    />
                    <Input
                      label="Phone"
                      value={customerPhone}
                      onChange={(e) => setCustomerPhone(e.target.value)}
                      placeholder="Optional"
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <Select label="Payment" value={paymentMethod} onChange={setPaymentMethod}>
                      <option value="cash">Cash</option>
                      <option value="card">Card</option>
                      <option value="upi">UPI</option>
                      <option value="credit">Credit</option>
                    </Select>
                    <Input
                      label="Discount (Rs)"
                      type="number"
                      min="0"
                      step="1"
                      value={discount}
                      onChange={(e) => setDiscount(e.target.value)}
                    />
                  </div>
                </div>

                <div className="border-t border-slate-200 px-4 py-3">
                  <div className="flex justify-between text-sm text-slate-600">
                    <span>Subtotal</span>
                    <span>Rs {formatMoney(subtotal)}</span>
                  </div>
                  {discountValue > 0 && (
                    <div className="mt-1 flex justify-between text-sm text-green-700">
                      <span>Discount</span>
                      <span>− Rs {formatMoney(discountValue)}</span>
                    </div>
                  )}
                  <div className="mt-2 flex justify-between text-lg font-bold">
                    <span>Total</span>
                    <span>Rs {formatMoney(total)}</span>
                  </div>
                </div>

                <div className="px-4 pb-4">
                  <Button
                    type="submit"
                    loading={isSubmitting}
                    disabled={cart.length === 0}
                    className="w-full"
                    size="lg"
                  >
                    Complete Sale · Rs {formatMoney(total)}
                  </Button>
                </div>
              </form>
            )}
          </Card>
        </div>
          </div>
      )}

      {/* Invoice View */}
      {viewMode === "invoice" && lastSale && (
        <Card>
          <div className="border-b border-slate-200 px-4 py-3 text-center">
            <div className="mx-auto mb-2 flex h-12 w-12 items-center justify-center rounded-full bg-green-100">
              <svg className="h-6 w-6 text-green-600" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
              </svg>
            </div>
            <h2 className="text-lg font-bold">Sale Complete</h2>
            <p className="text-sm text-slate-500">Invoice #{lastSale.id}</p>
          </div>
          <div className="space-y-2 px-4 py-4 text-sm">
            <div className="flex justify-between">
              <span className="text-slate-600">Date</span>
              <span>{lastSale.sale_date}</span>
            </div>
            {lastSale.customer_name && (
              <div className="flex justify-between">
                <span className="text-slate-600">Customer</span>
                <span>{lastSale.customer_name}</span>
              </div>
            )}
            <div className="flex justify-between">
              <span className="text-slate-600">Payment</span>
              <span className="capitalize">{lastSale.payment_method || "—"}</span>
            </div>
            <hr className="my-2" />
            {lastSale.items.map((item) => (
              <div key={item.id} className="flex justify-between">
                <span>
                  {item.product_id} × {item.quantity}
                </span>
                <span>Rs {formatMoney(Number(item.line_total))}</span>
              </div>
            ))}
            <hr className="my-2" />
            {Number(lastSale.discount) > 0 && (
              <div className="flex justify-between text-green-700">
                <span>Discount</span>
                <span>− Rs {formatMoney(Number(lastSale.discount))}</span>
              </div>
            )}
            <div className="flex justify-between text-lg font-bold">
              <span>Total</span>
              <span>Rs {formatMoney(Number(lastSale.total_amount))}</span>
            </div>
          </div>
          <div className="flex gap-2 border-t border-slate-200 px-4 py-3">
            <Button variant="primary" onClick={() => { setViewMode("pos"); setLastSale(null); setSuccess(""); }}>
              New Sale
            </Button>
            <Button variant="secondary" onClick={() => { setLastSale(null); setSuccess(""); loadSales(); }}>
              View History
            </Button>
          </div>
        </Card>
      )}

      {/* WhatsApp Orders */}
      {viewMode === "whatsapp" && (
        <Card padding="none">
          <div className="border-b border-slate-200 px-4 py-3">
            <h2 className="text-base font-semibold">WhatsApp Orders</h2>
          </div>
          {isLoadingWhatsapp ? (
            <div className="px-4 py-8 text-center text-sm text-slate-600">Loading...</div>
          ) : whatsappOrders.length === 0 ? (
            <div className="px-4 py-8 text-center text-sm text-slate-600">No WhatsApp orders yet.</div>
          ) : (
            <div className="divide-y divide-slate-100">
              {whatsappOrders.map((order) => {
                return (
                  <div key={order.id} className="px-4 py-3">
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <p className="font-medium">
                          Order #{order.id}
                          {order.customer_name && ` · ${order.customer_name}`}
                        </p>
                        <p className="text-sm text-slate-500">
                          {order.sale_date}
                          {order.customer_phone && ` · ${order.customer_phone}`}
                          {order.delivery_distance_km && ` · ${Number(order.delivery_distance_km).toFixed(1)} km`}
                        </p>
                        {order.delivery_address && (
                          <p className="mt-1 text-xs text-slate-500">
                            📍 {order.delivery_address}
                          </p>
                        )}
                        {order.items && (
                          <div className="mt-1 text-xs text-slate-500">
                            {order.items.map((item) => (
                              <span key={item.product_id} className="mr-2">
                                • {item.product_id} × {Number(item.quantity).toFixed(1)}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                      <div className="shrink-0 text-right">
                        <Badge variant={DELIVERY_STATUS_COLOR[order.delivery_status] ?? "default"}>
                          {deliveryStatusLabel(order.delivery_status)}
                        </Badge>
                      </div>
                    </div>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {(NEXT_DELIVERY_STATUSES[order.delivery_status] ?? []).map((action) => (
                        <button
                          key={action}
                          type="button"
                          className="rounded-md bg-teal-700 px-2.5 py-1 text-xs font-medium text-white hover:bg-teal-800"
                          onClick={() => updateWhatsappStatus(order.id, action)}
                        >
                          {deliveryActionLabel(action)}
                        </button>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </Card>
      )}

      {/* Web Storefront Orders */}
      {viewMode === "web" && (
        <Card padding="none">
          <div className="border-b border-slate-200 px-4 py-3">
            <h2 className="text-base font-semibold">Web Storefront Orders</h2>
            <p className="text-xs text-slate-500">
              UPI orders placed from the online storefront. Verify payment in your UPI app, then mark
              the order as paid. Orders where the customer has told us they paid show their UPI
              reference — match it against your app before confirming.
            </p>
          </div>
          {isLoadingWeb ? (
            <div className="px-4 py-8 text-center text-sm text-slate-600">Loading...</div>
          ) : webOrders.length === 0 ? (
            <div className="px-4 py-8 text-center text-sm text-slate-600">No web orders yet.</div>
          ) : (
            <div className="divide-y divide-slate-100">
              {webOrders.map((order) => {
                const paymentColor: Record<string, "danger" | "warn" | "default" | "success"> = {
                  pending: "warn",
                  claimed: "warn",
                  paid: "success",
                  failed: "danger",
                  refunded: "default",
                };
                return (
                  <div key={order.id} className="px-4 py-3">
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <p className="font-medium">
                          Order #{order.id}
                          {/* The code the customer sees. They are never shown
                              order.id, so this is the only number both sides of
                              a phone call have. */}
                          {order.public_reference && (
                            <span className="ml-1.5 rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs font-semibold text-slate-600">
                              {order.public_reference}
                            </span>
                          )}
                          {order.customer_name && ` · ${order.customer_name}`}
                        </p>
                        <p className="text-sm text-slate-500">
                          {order.sale_date}
                          {order.customer_phone && ` · ${order.customer_phone}`}
                          {order.payment_method &&
                            ` · ${
                              order.payment_method === "cod"
                                ? "Pay on delivery"
                                : order.payment_method.toUpperCase()
                            }`}
                        </p>
                        {order.delivery_address && (
                          <p className="mt-1 text-xs text-slate-500">📍 {order.delivery_address}</p>
                        )}
                        {order.notes && (
                          <p className="mt-1 text-xs text-slate-400">📝 {order.notes}</p>
                        )}
                        {order.payment_method === "cod" && order.payment_status !== "paid" && (
                          <p className="mt-1 text-xs font-medium text-amber-700">
                            💵 Collect Rs {formatMoney(Number(order.total_amount))} on delivery, then
                            mark this order paid
                          </p>
                        )}
                        {/* A gateway-confirmed payment was verified by a signed
                            webhook with the amount checked, so asking the
                            shopkeeper to go and look would waste their time.
                            A customer-typed reference still needs checking.

                            The payment_status check is not redundant: the
                            failure branch of handle_payment_event also sets
                            gateway_payment_id, so testing it alone showed
                            "confirmed, nothing to check" beside a red Failed
                            badge on exactly the orders that needed looking at. */}
                        {order.payment_status === "paid" && order.gateway_payment_id ? (
                          <p className="mt-1 text-xs font-medium text-emerald-700">
                            ✅ Payment confirmed by the gateway — nothing to check
                            {order.payment_utr && (
                              <>
                                {" "}· ref <span className="font-mono">{order.payment_utr}</span>
                              </>
                            )}
                          </p>
                        ) : (
                          order.payment_utr && (
                            <p className="mt-1 text-xs font-medium text-amber-700">
                              💰 Customer says they paid · UPI ref{" "}
                              <span className="font-mono">{order.payment_utr}</span> — check this in
                              your UPI app before marking paid
                            </p>
                          )
                        )}
                        {/* The WhatsApp alert for this order never got out, so
                            nobody was told unless they happened to look here. */}
                        {order.alert_error && (
                          <p className="mt-1 text-xs font-medium text-red-700">
                            ⚠️ Alert not delivered ({order.alert_error}) — nobody was messaged
                            about this order
                          </p>
                        )}
                      </div>
                      <div className="shrink-0 text-right">
                        <p className="font-semibold">Rs {formatMoney(Number(order.total_amount))}</p>
                        <div className="mt-1 flex flex-col items-end gap-1">
                          <Badge variant={paymentColor[order.payment_status] ?? "default"}>
                            {order.payment_status === "paid" ? "Paid" : order.payment_status}
                          </Badge>
                          <Badge variant={DELIVERY_STATUS_COLOR[order.delivery_status] ?? "default"}>
                            {deliveryStatusLabel(order.delivery_status)}
                          </Badge>
                        </div>
                      </div>
                    </div>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {order.payment_status !== "paid" && (
                        <button
                          type="button"
                          className="rounded-md bg-green-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-green-700"
                          onClick={() => updateWebPayment(order.id, "paid")}
                        >
                          Mark paid
                        </button>
                      )}
                      {order.payment_status === "pending" && (
                        <button
                          type="button"
                          className="rounded-md bg-red-500 px-2.5 py-1 text-xs font-medium text-white hover:bg-red-600"
                          onClick={() => updateWebPayment(order.id, "failed")}
                        >
                          Mark failed
                        </button>
                      )}
                      {/* Each of these messages the customer on WhatsApp, which is
                          why the button says so: the shopkeeper should know that
                          tapping it is visible to the person waiting, not just an
                          internal note. */}
                      {(NEXT_DELIVERY_STATUSES[order.delivery_status] ?? []).map((action) => (
                        <button
                          key={action}
                          type="button"
                          title={
                            notifiesCustomer(action)
                              ? "The customer is told on WhatsApp"
                              : undefined
                          }
                          className="rounded-md bg-teal-700 px-2.5 py-1 text-xs font-medium text-white hover:bg-teal-800"
                          onClick={() => updateWebDelivery(order.id, action)}
                        >
                          {deliveryActionLabel(action)}
                        </button>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </Card>
      )}

      {/* Sales History */}
      {viewMode === "history" && (
        <Card padding="none">
          <div className="border-b border-slate-200 px-4 py-3">
            <h2 className="text-base font-semibold">Sales History</h2>
          </div>
          {isLoadingSales ? (
            <div className="px-4 py-8 text-center text-sm text-slate-600">Loading...</div>
          ) : sales.length === 0 ? (
            <div className="px-4 py-8 text-center text-sm text-slate-600">No sales yet.</div>
          ) : (
            <div className="divide-y divide-slate-100">
              {sales.map((sale) => (
                <div key={sale.id} className="px-4 py-3">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="font-medium">
                        Sale #{sale.id}
                        {sale.customer_name && ` · ${sale.customer_name}`}
                      </p>
                      <p className="text-sm text-slate-600">
                        {sale.sale_date}
                        {sale.payment_method && ` · ${sale.payment_method}`}
                        {sale.items && ` · ${sale.items.length} item${sale.items.length !== 1 ? "s" : ""}`}
                      </p>
                    </div>
                    <span className="shrink-0 font-medium">Rs {formatMoney(Number(sale.total_amount))}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
