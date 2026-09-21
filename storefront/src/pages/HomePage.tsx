import { useQuery } from "@tanstack/react-query";

import { Hero } from "../components/home/Hero";
import { About, CategoryGrid, OffersSection, Reviews, VisitUs, WhyUs } from "../components/home/HomeSections";
import { useReveal } from "../hooks/useReveal";
import { useStorefront } from "../hooks/useStorefront";
import { storefrontApi } from "../services/storefrontApi";
import { useCartStore } from "../stores/cartStore";
import { hasOwnPhoto } from "../utils/format";

export function HomePage() {
  const { data: store } = useStorefront();
  const items = useCartStore((s) => s.items);
  const revealRef = useReveal<HTMLDivElement>();

  const categoriesQuery = useQuery({ queryKey: ["categories"], queryFn: storefrontApi.getCategories });
  // Same key as the unfiltered /shop listing, so the catalogue is fetched once.
  const productsQuery = useQuery({
    queryKey: ["products", null, ""],
    queryFn: () => storefrontApi.getProducts({}),
  });

  const products = productsQuery.data ?? [];
  const inStock = products.filter((p) => Number(p.current_stock) > 0);
  // Products with the store's own photos lead the hero and featured list.
  const showcase = inStock.filter((p) => hasOwnPhoto(p.image_url));
  const qtyByProduct = new Map(items.map((i) => [i.product_id, Number(i.quantity)]));

  return (
    <div ref={revealRef}>
      <Hero store={store} showcase={showcase} />
      <OffersSection products={products} loading={productsQuery.isLoading} qtyByProduct={qtyByProduct} />
      <CategoryGrid categories={categoriesQuery.data ?? []} loading={categoriesQuery.isLoading} />
      <WhyUs store={store} />
      <About />
      <Reviews />
      <VisitUs store={store} />
    </div>
  );
}
