/**
 * Marketing copy for the storefront landing page.
 *
 * Everything flagged `placeholder: true` (or marked PLACEHOLDER) is sample
 * content written for the redesign. Replace it with Greenland's real details
 * before relying on it. Prices, products, categories, hours and contact
 * details are NOT here; those come live from GrocerOS.
 */

export const BRAND = {
  name: "Greenland Supermarket",
  tagline: "Your trusted neighbourhood supermarket",
  logo: "/brand/logo.webp",
  logoFallback: "/brand/logo.png",
  logoLight: "/brand/logo-white.png",
};

/** Fallback contact number used only when the store has no phone set in GrocerOS. */
// PLACEHOLDER – set the real number in GrocerOS store settings instead.
export const FALLBACK_PHONE = "";

// PLACEHOLDER – replace with real, current announcements.
export const ANNOUNCEMENTS = [
  "Fresh stock arrives every morning",
  "Order online, pay easily with UPI",
];

export const HERO = {
  eyebrow: "Fresh · Local · Trusted",
  title: "Everything your kitchen needs,",
  highlight: "fresh from Greenland",
  // PLACEHOLDER – short supporting line; edit freely.
  body: "Fruits, vegetables, dairy, staples and daily essentials, picked with care and brought to your door.",
};

export const WHY_US = [
  {
    icon: "leaf",
    title: "Fresh every day",
    body: "Fruits, vegetables and dairy restocked daily so you always get the best.",
  },
  {
    icon: "tag",
    title: "Fair prices",
    body: "Honest, everyday pricing with no surprises at checkout.",
  },
  {
    icon: "zap",
    title: "Quick service",
    body: "Friendly staff and a quick checkout, in store or online.",
  },
  {
    icon: "truck",
    title: "Home delivery",
    body: "Order from your phone and we'll deliver to your doorstep.",
  },
] as const;

export const ABOUT = {
  placeholder: true,
  // PLACEHOLDER – replace with Greenland's real story.
  title: "Your neighbourhood store, now online",
  paragraphs: [
    "Greenland Supermarket has been serving families in our neighbourhood with fresh produce, quality groceries and everyday essentials.",
    "Our online store brings the same shelves to your phone. Browse, add to cart and pay with UPI, and we'll take care of the rest.",
  ],
  // PLACEHOLDER – add a real store photo at /public/brand/store.jpg and set it here.
  image: null as string | null,
};

export interface Review {
  name: string;
  area: string;
  rating: number;
  text: string;
  placeholder: boolean;
}

// PLACEHOLDER – these are SAMPLE reviews for layout only. They render with a visible
// "Sample review" tag. Replace them with genuine customer reviews (with permission)
// or set this to an empty array to hide the section.
export const REVIEWS: Review[] = [
  {
    name: "Sample customer",
    area: "Nearby area",
    rating: 5,
    text: "Sample review text. Replace with a real customer's words about freshness or service.",
    placeholder: true,
  },
  {
    name: "Sample customer",
    area: "Nearby area",
    rating: 5,
    text: "Sample review text. Replace with a real customer's experience of ordering online.",
    placeholder: true,
  },
  {
    name: "Sample customer",
    area: "Nearby area",
    rating: 5,
    text: "Sample review text. Replace with a real customer's comment about prices or delivery.",
    placeholder: true,
  },
];
