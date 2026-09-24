import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { ArrowLeft, Leaf, ShieldCheck, ShoppingBag, Truck } from "lucide-react";

import { ProductImage } from "../components/ProductImage";
import { QuantityStepper } from "../components/QuantityStepper";
import { StockBadge } from "../components/StockBadge";
import { VariantSelector } from "../components/VariantSelector";
import { getApiError } from "../services/api";
import { storefrontApi } from "../services/storefrontApi";
import { useCartStore } from "../stores/cartStore";
import { formatINR } from "../utils/format";
import { groupVariants } from "../utils/variants";

export function ProductPage() {
  const { id } = useParams<{ id: string }>();
  const productId = Number(id);
  const addItem = useCartStore((s) => s.addItem);
  const items = useCartStore((s) => s.items);
  const navigate = useNavigate();

  const { data: product, isLoading, isError } = useQuery({
    queryKey: ["product", productId],
    queryFn: () => storefrontApi.getProduct(productId),
    enabled: Number.isFinite(productId),
  });

  // The other sizes of this product, so a shopper who arrived on a deep link
  // can switch without going back to the shop.
  const groupName = product?.variant_group ?? null;
  const { data: siblings } = useQuery({
    queryKey: ["variant-group", groupName],
    queryFn: () => storefrontApi.getProducts({ variant_group: groupName! }),
    enabled: !!groupName,
  });
  const group = groupVariants(siblings ?? [])[0];

  const inCart = items.find((i) => i.product_id === productId);
  const step = product?.allows_decimal ? 0.5 : 1;
  const [qty, setQty] = useState(step);

  const handleAdd = async () => {
    if (!product) return;
    try {
      const added = await addItem(product.id, qty, product.name);
      if (added) toast.success(`Added ${product.name} to cart`);
    } catch (err) {
      toast.error(getApiError(err));
    }
  };

  if (isLoading) {
    return (
      <div className="page max-w-6xl animate-pulse py-8">
        <div className="aspect-square max-w-xl rounded-3xl bg-slate-100" />
        <div className="mt-6 h-6 w-2/3 rounded bg-slate-100" />
        <div className="mt-3 h-4 w-1/3 rounded bg-slate-100" />
      </div>
    );
  }

  if (isError || !product) {
    return (
      <div className="page max-w-xl py-16 text-center">
        <p className="font-semibold text-slate-700">Product not found</p>
        <Link to="/" className="btn-primary mt-4">
          Back to store
        </Link>
      </div>
    );
  }

  const outOfStock = product.current_stock <= 0;
  const onSale = product.is_clearance && product.clearance_price != null;
  const price = onSale ? product.clearance_price! : product.selling_price;

  return (
    <div className="page max-w-6xl pb-12 pt-6">
      <Link
        to="/"
        className="inline-flex min-h-[44px] items-center gap-1.5 text-sm font-semibold text-slate-600 transition hover:text-brand-700"
      >
        <ArrowLeft className="h-4 w-4" /> Back to shop
      </Link>

      <div className="mt-2 grid gap-8 md:grid-cols-2 lg:gap-12">
        <div className="overflow-hidden rounded-[2rem] bg-gradient-to-b from-brand-50 to-white shadow-card ring-1 ring-brand-900/5">
          <ProductImage src={product.image_url} alt={product.name} fit="contain" eager className="aspect-square w-full p-6" />
        </div>

        <div className="flex flex-col animate-fade-in">
          <div className="eyebrow">
            {product.category_name}
          </div>
          <h1 className="mt-2 font-display text-3xl font-semibold leading-tight sm:text-4xl">
            {groupName ?? product.name}
          </h1>

          {group?.isGrouped && (
            <div className="mt-4">
              <p className="mb-1.5 text-xs font-bold uppercase tracking-wide text-slate-500">Size</p>
              {/* Each size is its own product page, so switching navigates.
                  Replacing the entry keeps Back going to the shop rather than
                  walking through every size the shopper tried. */}
              <VariantSelector
                variants={group.variants}
                selected={product}
                onSelect={(v) => navigate(`/products/${v.id}`, { replace: true })}
                label={groupName ?? product.name}
              />
            </div>
          )}

          <div className="mt-3 flex items-center gap-2">
            <StockBadge stock={product.current_stock} />
            <span className="text-sm text-slate-500">{product.unit_name || "unit"}</span>
          </div>

          <div className="mt-5 flex items-baseline gap-3">
            <span className="text-4xl font-extrabold tabular-nums text-ink">
              {formatINR(price)}
            </span>
            {onSale && (
              <>
                <span className="text-base text-slate-500 line-through">
                  {formatINR(product.selling_price)}
                </span>
                <span className="rounded-pill bg-accent-400 px-2.5 py-1 text-xs font-extrabold text-brand-950">
                  {Math.round(Number(product.clearance_discount_percent || 0))}% off
                </span>
              </>
            )}
          </div>
          <span className="text-xs text-slate-500">per {product.unit_name || "unit"}</span>

          {product.clearance_description && (
            <p className="mt-4 rounded-2xl bg-amber-50 p-3 text-sm text-amber-900 ring-1 ring-amber-100">
              {product.clearance_description}
            </p>
          )}

          <div className="mt-6 flex items-center gap-3">
            <QuantityStepper quantity={qty} step={step} onChange={setQty} />
            <button
              type="button"
              onClick={handleAdd}
              disabled={outOfStock}
              className="btn-accent flex-1 text-base"
            >
              <ShoppingBag className="h-4 w-4" />
              {outOfStock ? "Out of stock" : inCart ? "Add more" : "Add to cart"}
            </button>
          </div>

          <ul className="mt-8 grid gap-3 border-t border-brand-900/10 pt-6 text-sm text-slate-600">
            <li className="flex items-center gap-3">
              <Leaf className="h-5 w-5 text-brand-600" aria-hidden /> Carefully picked from our shelves
            </li>
            <li className="flex items-center gap-3">
              <Truck className="h-5 w-5 text-brand-600" aria-hidden /> Home delivery available
            </li>
            <li className="flex items-center gap-3">
              <ShieldCheck className="h-5 w-5 text-brand-600" aria-hidden /> Secure UPI payment at checkout
            </li>
          </ul>
        </div>
      </div>
    </div>
  );
}