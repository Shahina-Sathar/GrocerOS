/**
 * Brand copy for the shopping app (cart.greenland.millx.in).
 *
 * The brand website (about, reviews, location) is greenland.millx.in; this app
 * is for shopping. Products, prices, hours and contact details come live from
 * GrocerOS. Items marked PLACEHOLDER should be replaced with real text.
 */

export const BRAND = {
  name: "Greenland Supermarket",
  tagline: "Your trusted neighbourhood supermarket",
  logo: "/brand/logo.webp",
  logoFallback: "/brand/logo.png",
  logoLight: "/brand/logo-white.png",
};

/**
 * Who legally operates this shop.
 *
 * Required on the site by the payment aggregator, and behind that by the RBI:
 * a customer handing over money has to be able to see who is receiving it, and
 * the aggregator verifies that the name here matches the one on the merchant's
 * PAN before activating a gateway account. Cashfree rejected activation twice
 * for its absence, so do not remove it or quietly reword the name.
 *
 * `name` must match the PAN exactly — not the trading name, which is the
 * separate BRAND.name above.
 */
export const LEGAL = {
  name: "ABDUL SATHAR",
  email: "shahinasathar5@gmail.com",
  phone: "9947329927",
};

/** Fallback contact number used only when the store has no phone set in GrocerOS. */
// PLACEHOLDER – set the real number in GrocerOS store settings instead.
export const FALLBACK_PHONE = "";

// PLACEHOLDER – replace with real, current announcements.
export const ANNOUNCEMENTS = [
  "Fresh stock arrives every morning",
  "Order online, pay easily with UPI",
];
