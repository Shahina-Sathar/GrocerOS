import { Bullets, PolicyLayout, Section } from "../components/PolicyLayout";
import { BRAND, LEGAL } from "../content";
import { useStorefront } from "../hooks/useStorefront";
import { formatHoursRange } from "../utils/hours";

export function ShippingPage() {
  const { data: store } = useStorefront();
  const radius = store?.delivery_radius_km ?? 7;

  return (
    <PolicyLayout
      title="Delivery policy"
      intro={`Where ${BRAND.name} delivers, how long it takes, and what it costs.`}
    >
      <Section title="Where we deliver">
        <p>
          We deliver within approximately <strong>{String(radius)} km</strong> of the shop
          {store?.address ? `, at ${store.address}` : ""}. We do not ship by post or courier, and we
          do not deliver outside that area.
        </p>
        <p>
          If your address turns out to be beyond our range, we will call you and refund the order in
          full.
        </p>
      </Section>

      <Section title="When we deliver">
        <Bullets
          items={[
            <>
              We deliver during shop hours
              {store ? <>, currently {formatHoursRange(store.open_hour, store.close_hour)}</> : null}
              . Orders placed outside those hours are picked when we next open.
            </>,
            "Most local deliveries arrive in about 30 minutes from the order being confirmed.",
            "That is an estimate, not a guarantee. Weather, traffic and busy periods can make it longer. If your order is going to be significantly delayed, we will call you.",
          ]}
        />
      </Section>

      <Section title="What delivery costs">
        <p>
          Delivery within our area is <strong>free</strong>. There is no minimum order value. If
          that ever changes, the charge will be shown clearly at checkout before you pay, and never
          added afterwards.
        </p>
      </Section>

      <Section title="Receiving your order">
        <Bullets
          items={[
            "Please be reachable on the phone number you gave us — our delivery person will call if they cannot find the address.",
            "Check the order at the door if you can. It is much easier to sort out a missing or damaged item there and then.",
            "If nobody is available and we cannot reach you, we will bring the order back to the shop and contact you to arrange redelivery. For fresh items that cannot be held, we may have to cancel and refund.",
            "For a pay-on-delivery order, you pay our delivery person in cash or by UPI when the order arrives.",
          ]}
        />
      </Section>

      <Section title="Fresh and perishable items">
        <p>
          We pick chilled and frozen items last and move them quickly, but they still need to go
          into your fridge or freezer promptly. Weighed goods such as vegetables, fruit and grains
          may vary slightly in weight from what was ordered.
        </p>
      </Section>

      <Section title="Problems with a delivery">
        <p>
          Anything wrong, late or missing: email{" "}
          <a className="text-brand-700 underline" href={`mailto:${LEGAL.email}`}>
            {LEGAL.email}
          </a>{" "}
          or call{" "}
          <a className="text-brand-700 underline" href={`tel:+91${LEGAL.phone}`}>
            +91 {LEGAL.phone}
          </a>
          . Refunds and replacements are covered in our cancellation and refund policy.
        </p>
      </Section>
    </PolicyLayout>
  );
}
