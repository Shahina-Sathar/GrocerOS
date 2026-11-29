import { Bullets, PolicyLayout, Section } from "../components/PolicyLayout";
import { BRAND, LEGAL } from "../content";

export function RefundPage() {
  return (
    <PolicyLayout
      title="Cancellation and refund policy"
      intro={`How to cancel an order with ${BRAND.name}, and how refunds work. Groceries are perishable, so some of this differs from a general online shop.`}
    >
      <Section title="Cancelling an order">
        <Bullets
          items={[
            "Before we have picked and dispatched your order, you can cancel it in full by calling or messaging us. We will refund anything you have already paid.",
            "Once an order is out for delivery we cannot cancel it, because fresh goods have already left the shop. You can still refuse items at the door — see below.",
            "An order you never paid for simply lapses. We release the stock after two hours and nothing is charged.",
          ]}
        />
      </Section>

      <Section title="If something is wrong with your order">
        <p>
          Check your order at the door, or as soon as it arrives. Tell us the same day if anything
          is wrong, and for fresh items as soon as you notice. We will replace or refund:
        </p>
        <Bullets
          items={[
            "Items that are missing from the order you paid for.",
            "Items that arrive damaged, spoiled, leaking, or past their date.",
            "Items that are not what you ordered.",
            "Fresh produce that is not of reasonable quality.",
          ]}
        />
        <p>
          Photographs help us sort it out quickly, but they are not required. We will not ask you to
          return a spoiled perishable item.
        </p>
      </Section>

      <Section title="If something you paid for is out of stock">
        <p>
          Stock moves through the day, so an item can sell out after you have paid. If that happens
          we will contact you, and you choose: a replacement of similar value, or a refund of that
          item. If we cannot reach you we refund the item and deliver the rest.
        </p>
      </Section>

      <Section title="What we cannot refund">
        <Bullets
          items={[
            "Perishable items that were fine on delivery but have since spoiled because they were not stored properly.",
            "Items reported several days after delivery, where we can no longer tell what went wrong.",
            "A change of mind on fresh or perishable goods after delivery — we cannot resell them.",
          ]}
        />
        <p>
          If you think something has been refused unfairly, contact us and we will look at it again.
          We would rather settle it than lose a neighbour as a customer.
        </p>
      </Section>

      <Section title="How refunds are paid">
        <Bullets
          items={[
            "Refunds go back to the original payment method. A UPI, card or net banking payment is refunded to the same account — we cannot send it somewhere else.",
            "We start the refund as soon as we have agreed it with you. Your bank then takes its own time: typically 5 to 7 working days for it to appear, sometimes longer for cards.",
            "For an order paid on delivery, we refund by UPI to a number you confirm with us.",
            "We do not charge a fee for a refund.",
          ]}
        />
      </Section>

      <Section title="How to reach us">
        <p>
          Email{" "}
          <a className="text-brand-700 underline" href={`mailto:${LEGAL.email}`}>
            {LEGAL.email}
          </a>{" "}
          or call{" "}
          <a className="text-brand-700 underline" href={`tel:+91${LEGAL.phone}`}>
            +91 {LEGAL.phone}
          </a>
          . Please have your order number ready — it is in the link we gave you at checkout.
        </p>
      </Section>
    </PolicyLayout>
  );
}
