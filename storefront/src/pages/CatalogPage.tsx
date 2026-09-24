import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { PackageSearch, Search, Tag, X } from "lucide-react";

import { CategoryChips } from "../components/CategoryChips";
import { EmptyState } from "../components/EmptyState";
import { ProductCard } from "../components/ProductCard";
import { ProductGridSkeleton } from "../components/ProductGridSkeleton";
import { storefrontApi } from "../services/storefrontApi";
import { useCartStore } from "../stores/cartStore";
import { hasOwnPhoto } from "../utils/format";
import { groupVariants } from "../utils/variants";

export function CatalogPage() {
  const items = useCartStore((s) => s.items);
  const [params, setParams] = useSearchParams();

  const categoryParam = params.get("category");
  const categoryId = categoryParam ? Number(categoryParam) : null;
  const urlQuery = params.get("q") ?? "";

  const [search, setSearch] = useState(urlQuery);
  const [debounced, setDebounced] = useState(urlQuery.trim());

  // Keep the box in sync when the header search navigates here with a new ?q=.
  useEffect(() => {
    setSearch(urlQuery);
    setDebounced(urlQuery.trim());
  }, [urlQuery]);

  useEffect(() => {
    const t = setTimeout(() => setDebounced(search.trim()), 300);
    return () => clearTimeout(t);
  }, [search]);

  const updateParams = (next: { category?: number | null; q?: string }) => {
    const p = new URLSearchParams(params);
    if (next.category !== undefined) {
      if (next.category === null) p.delete("category");
      else p.set("category", String(next.category));
    }
    if (next.q !== undefined) {
      if (next.q) p.set("q", next.q);
      else p.delete("q");
    }
    setParams(p, { replace: true });
  };

  const categoriesQuery = useQuery({
    queryKey: ["categories"],
    queryFn: storefrontApi.getCategories,
  });

  const productsQuery = useQuery({
    queryKey: ["products", categoryId, debounced],
    queryFn: () =>
      storefrontApi.getProducts({ category_id: categoryId ?? undefined, search: debounced || undefined }),
  });

  const qtyByProduct = new Map(items.map((i) => [i.product_id, Number(i.quantity)]));
  const activeCategory = categoriesQuery.data?.find((c) => c.id === categoryId);
  const unfiltered = !categoryId && !debounced;
  // On the first view, lead with products that have the store's own photos
  // (stable sort, so the rest keeps its order).
  const products = unfiltered
    ? [...(productsQuery.data ?? [])].sort(
        (a, b) => Number(hasOwnPhoto(b.image_url)) - Number(hasOwnPhoto(a.image_url))
      )
    : productsQuery.data ?? [];
  // One card per shopper-facing product: sizes of the same thing collapse into
  // a single card with a size to pick. Grouping happens after the photo sort so
  // a group keeps the position of whichever size came first.
  const groups = groupVariants(products);
  const count = groups.length;
  // Clearance items get their own strip on the unfiltered shop view.
  const offers =
    unfiltered
      ? products.filter(
          (p) => p.is_clearance && p.clearance_price != null && Number(p.current_stock) > 0
        )
      : [];

  return (
    <div className="pb-12">
      <section className="bg-gradient-to-b from-brand-50 to-cream">
        <div className="page pb-4 pt-8 sm:pt-10">
          <p className="eyebrow">
            <span className="h-px w-6 bg-brand-400" aria-hidden /> Greenland online store
          </p>
          <h1 className="section-title mt-2">{activeCategory ? activeCategory.name : "Shop all products"}</h1>
          <p className="mt-2 text-sm text-slate-600">
            Fresh stock, fair prices. Add items to your cart and pay easily with UPI.
          </p>
        </div>
      </section>

      {/* Sticky search + filters, just below the site header */}
      <div className="sticky top-[var(--header-h)] z-30 border-b border-brand-900/5 bg-cream/95 backdrop-blur-lg">
        <div className="page space-y-3 py-3">
          <form
            role="search"
            onSubmit={(e) => {
              e.preventDefault();
              updateParams({ q: search.trim() });
            }}
            className="relative"
          >
            <label htmlFor="shop-search" className="sr-only">Search products</label>
            <Search className="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-400" />
            <input
              id="shop-search"
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onBlur={() => updateParams({ q: search.trim() })}
              placeholder="Search for rice, milk, spices…"
              className="h-12 w-full rounded-pill border border-brand-900/10 bg-white pl-12 pr-12 text-base text-ink shadow-card outline-none transition placeholder:text-slate-400 focus:border-brand-500 focus:ring-4 focus:ring-brand-100"
            />
            {search && (
              <button
                type="button"
                aria-label="Clear search"
                onClick={() => {
                  setSearch("");
                  updateParams({ q: "" });
                }}
                className="absolute right-1 top-1/2 flex h-11 w-11 -translate-y-1/2 items-center justify-center rounded-full text-slate-400 hover:text-slate-700"
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </form>
          {(categoriesQuery.data?.length ?? 0) > 0 && (
            <CategoryChips
              categories={categoriesQuery.data ?? []}
              active={categoryId}
              onSelect={(id) => updateParams({ category: id })}
            />
          )}
        </div>
      </div>

      {offers.length > 0 && (
        <section id="offers" aria-labelledby="offers-title" className="page pt-6">
          <div className="rounded-card bg-gradient-to-br from-accent-50 to-accent-100/60 p-4 ring-1 ring-accent-200/60 sm:p-5">
            <h2 id="offers-title" className="flex items-center gap-2 font-display text-2xl font-semibold">
              <Tag className="h-5 w-5 text-accent-600" aria-hidden /> Today's offers
            </h2>
            <ul className="no-scrollbar -mx-4 mt-4 flex snap-x snap-mandatory gap-3 overflow-x-auto px-4 pb-1 sm:-mx-5 sm:gap-4 sm:px-5">
              {offers.map((p) => (
                <li key={p.id} className="w-[46%] shrink-0 snap-start sm:w-[31%] lg:w-[23%] xl:w-[19%]">
                  <ProductCard
                    group={{ key: `p${p.id}`, title: p.name, variants: [p], isGrouped: false }}
                    qtyByProduct={qtyByProduct}
                  />
                </li>
              ))}
            </ul>
          </div>
        </section>
      )}

      <section className="page pt-6" aria-labelledby="results-title">
        <h2 id="results-title" className="sr-only">Products</h2>
        {!productsQuery.isLoading && (
          <p className="mb-4 text-sm font-medium text-slate-500" aria-live="polite">
            {count} product{count === 1 ? "" : "s"}
            {debounced && <> for “<span className="font-semibold text-ink">{debounced}</span>”</>}
          </p>
        )}
        {productsQuery.isLoading ? (
          <ProductGridSkeleton />
        ) : count > 0 ? (
          <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 lg:grid-cols-4 xl:grid-cols-5">
            {groups.map((group) => (
              <li key={group.key}>
                <ProductCard group={group} qtyByProduct={qtyByProduct} />
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState
            icon={<PackageSearch className="h-8 w-8" />}
            title="No products found"
            subtitle="Try a different search or category."
            action={
              <button
                type="button"
                onClick={() => {
                  setSearch("");
                  setParams({}, { replace: true });
                }}
                className="btn-secondary mt-2"
              >
                Clear filters
              </button>
            }
          />
        )}
      </section>
    </div>
  );
}
