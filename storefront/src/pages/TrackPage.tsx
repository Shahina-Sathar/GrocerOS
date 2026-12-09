import { useEffect } from "react";
import { Navigate, useParams } from "react-router-dom";

import { useCartStore } from "../stores/cartStore";

/**
 * The target of the tracking link in a customer's WhatsApp message.
 *
 * The order page authenticates on the cart token, which normally comes from
 * this browser's own storage — fine for the tab the order was placed in,
 * useless for a link tapped out of WhatsApp, which may well open a different
 * browser, or the same one on a different phone. So the link carries the token
 * and this page puts it where the order page looks for it.
 *
 * The token arrives as a path segment, `/t/<order id>-<token>`, rather than a
 * query string, because the link is built by a Meta template's dynamic URL
 * button and a `?` surviving that round-trip unencoded is not something to
 * depend on. Split on the *first* hyphen only: the order id has none, and the
 * token is url-safe base64, which does.
 */
export function TrackPage() {
  const { ref } = useParams<{ ref: string }>();
  const [orderId, token] = splitRef(ref);

  // Written in an effect rather than during render: this is a store mutation,
  // and React may render a component twice before committing it.
  useEffect(() => {
    // Also adds it to the remembered list, so a link tapped on a phone that
    // has never visited the shop leaves a way back that outlives the message.
    if (orderId && token) useCartStore.getState().trackOrder(Number(orderId), token);
  }, [orderId, token]);

  if (!orderId || !token) return <Navigate to="/" replace />;
  return <Navigate to={`/order/${orderId}`} replace />;
}

function splitRef(ref: string | undefined): [string | null, string | null] {
  const at = ref?.indexOf("-") ?? -1;
  if (!ref || at < 1) return [null, null];
  const orderId = ref.slice(0, at);
  const token = ref.slice(at + 1);
  // The id segment must be digits: anything else is a mangled or guessed link,
  // and sending it on would just render a 404 under a tracking heading.
  if (!/^\d+$/.test(orderId) || !token) return [null, null];
  return [orderId, token];
}
