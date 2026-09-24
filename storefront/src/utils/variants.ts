/**
 * Collapses the sizes of one product into a single card.
 *
 * A shop sells "Milmaghee 100g", "Milmaghee 200g" and "Milmaghee 500g" as three
 * SKUs, which is right for stock and billing but wrong for a shopper, who wants
 * to see Milma Ghee once and pick a size. The grouping is whatever the shop set
 * in admin (`variant_group` + `variant_label`) — never guessed from the name,
 * because real catalogue names are far too inconsistent to parse.
 *
 * Products with no group pass through as groups of one, so callers have a single
 * shape to render and there is no second code path to keep in step.
 */
import type { Product } from "../types";

export interface ProductGroup {
  /** Stable React key: the group name, or the lone product's id. */
  key: string;
  /** What the card is called — the group name, or the product's own name. */
  title: string;
  /** At least one. Sorted cheapest first when there are several. */
  variants: Product[];
  /** True when the shopper has a size to choose. */
  isGrouped: boolean;
}

function price(product: Product): number {
  return Number(
    product.is_clearance && product.clearance_price != null
      ? product.clearance_price
      : product.selling_price
  );
}

function inStock(product: Product): boolean {
  return Number(product.current_stock) > 0;
}

/**
 * Groups `products`, **keeping the incoming order**: the catalogue deliberately
 * sorts products with the shop's own photographs first, and a group takes the
 * position of whichever of its sizes came first.
 */
export function groupVariants(products: Product[]): ProductGroup[] {
  const groups: ProductGroup[] = [];
  const byName = new Map<string, ProductGroup>();

  for (const product of products) {
    const name = product.variant_group;
    // Both halves are required; the API already blanks a half-filled pair.
    if (!name || !product.variant_label) {
      groups.push({
        key: `p${product.id}`,
        title: product.name,
        variants: [product],
        isGrouped: false,
      });
      continue;
    }

    const existing = byName.get(name);
    if (existing) {
      existing.variants.push(product);
      continue;
    }
    const group: ProductGroup = {
      key: `g${name}`,
      title: name,
      variants: [product],
      isGrouped: true,
    };
    byName.set(name, group);
    groups.push(group);
  }

  for (const group of byName.values()) {
    group.variants.sort((a, b) => price(a) - price(b));
    // A group that ended up with one size is just a product; drop the selector
    // rather than showing a single button the shopper cannot act on.
    if (group.variants.length === 1) group.isGrouped = false;
  }

  return groups;
}

/**
 * The size to show first: the cheapest one actually on the shelf.
 *
 * Falling back to the cheapest overall matters — a group whose sizes are all out
 * of stock must still show a price and an "Out of stock" card, not an empty one.
 */
export function defaultVariant(group: ProductGroup): Product {
  return group.variants.find(inStock) ?? group.variants[0];
}

/**
 * The image to show for `variant`, borrowing a sibling's when it has none.
 *
 * Shops photograph one size and leave the rest bare; showing the family photo
 * beats showing a placeholder when the shopper switches to the 500g.
 */
export function variantImage(group: ProductGroup, variant: Product): string | null {
  if (variant.image_url) return variant.image_url;
  return group.variants.find((v) => v.image_url)?.image_url ?? null;
}
