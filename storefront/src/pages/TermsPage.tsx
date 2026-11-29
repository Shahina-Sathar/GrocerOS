import { Link } from "react-router-dom";

import { Bullets, PolicyLayout, Section } from "../components/PolicyLayout";
import { BRAND, LEGAL } from "../content";
import { useStorefront } from "../hooks/useStorefront";

export function TermsPage() {
  const { data: store } = useStorefront();
  const radius = store?.delivery_radius_km ?? 7;

  return (
    <PolicyLayout
      title="Terms and conditions"
      intro={`These terms govern orders placed through this online shop, operated by ${LEGAL.name}, trading as ${BRAND.name}. Placing an order means you accept them.`}
    >
      <Section title="Who we are">
        <p>
          {BRAND.name} is a grocery shop. Orders placed here are supplied from our store at{" "}
          {store?.address || "our listed address"}, and delivered locally. We are the seller for
          every order placed on this site.
        </p>
      </Section>

      <Section title="Placing an order">
        <Bullets
          items={[
            "You do not need an account. We identify your order by your phone number and the order link given to you at checkout — keep that link if you want to check your order later.",
            "You must give a delivery address within our delivery area and a phone number we can reach you on.",
            "An order is a request to buy. It is confirmed once we accept it and, for prepaid orders, once your payment reaches us.",
          ]}
        />
      </Section>

      <Section title="Prices and availability">
        <Bullets
          items={[
            "Prices shown include all applicable taxes unless stated otherwise, and are in Indian Rupees.",
            "We sell fresh and perishable goods, so stock changes through the day. An item can sell out between you adding it to your basket and us picking your order.",
            <>
              If something you paid for is unavailable, we will contact you and refund that item.
              See our <Link className="text-brand-700 underline" to="/refunds">refund policy</Link>.
            </>,
            "Weighed items (vegetables, fruit, grains) may vary slightly from the quantity ordered. We charge the price for the quantity ordered.",
            "We may correct an obvious pricing error before accepting your order. If we do, we will tell you and you may cancel.",
          ]}
        />
      </Section>

      <Section title="Payment">
        <Bullets
          items={[
            "You can pay online by UPI, card or net banking, or choose to pay on delivery.",
            "Online payments are processed by our payment partner. We never see or store your card details, UPI PIN or banking credentials.",
            "An order stays unpaid until the payment is confirmed to us. If an online payment is not completed within two hours, we release the stock held for it and the order lapses.",
          ]}
        />
      </Section>

      <Section title="Delivery">
        <p>
          We deliver within approximately {String(radius)} km of the shop, during our opening hours.
          Full details, including timings and what happens if you are not home, are in our{" "}
          <Link className="text-brand-700 underline" to="/shipping">
            delivery policy
          </Link>
          .
        </p>
      </Section>

      <Section title="Cancelling and returns">
        <p>
          Groceries are perishable, so our cancellation and return rules are specific. They are set
          out in full in our{" "}
          <Link className="text-brand-700 underline" to="/refunds">
            cancellation and refund policy
          </Link>
          , which forms part of these terms.
        </p>
      </Section>

      <Section title="Using this site">
        <Bullets
          items={[
            "Please do not place orders you do not intend to accept, use another person's phone number or payment details, or attempt to disrupt the site.",
            "We may refuse or cancel an order if we reasonably believe it is fraudulent, mistaken, or outside our delivery area.",
          ]}
        />
      </Section>

      <Section title="Our responsibility to you">
        <Bullets
          items={[
            "We take care to describe, store and handle goods properly, and to deliver them in good condition.",
            "If we get something wrong — a wrong, missing, damaged or spoiled item — tell us and we will put it right by replacing it or refunding it.",
            "We are not responsible for delays caused by circumstances outside our control, such as weather, road closures or a failure at your bank or payment provider.",
            "Nothing in these terms limits your rights under Indian consumer law.",
          ]}
        />
      </Section>

      <Section title="Changes and contact">
        <p>
          We may update these terms. The version published here when you place an order is the one
          that applies to it. Questions, complaints or anything that has gone wrong: email{" "}
          <a className="text-brand-700 underline" href={`mailto:${LEGAL.email}`}>
            {LEGAL.email}
          </a>{" "}
          or call{" "}
          <a className="text-brand-700 underline" href={`tel:+91${LEGAL.phone}`}>
            +91 {LEGAL.phone}
          </a>
          . These terms are governed by the laws of India.
        </p>
      </Section>
    </PolicyLayout>
  );
}
