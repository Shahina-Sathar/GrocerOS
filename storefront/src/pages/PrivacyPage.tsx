import { Bullets, PolicyLayout, Section } from "../components/PolicyLayout";
import { BRAND, LEGAL } from "../content";

export function PrivacyPage() {
  return (
    <PolicyLayout
      title="Privacy policy"
      intro={`What ${BRAND.name} collects when you order, why, and who else sees it. We collect what an order needs and nothing more.`}
    >
      <Section title="What we collect">
        <Bullets
          items={[
            "Your name, phone number and delivery address — we cannot deliver without them.",
            "Any note you add to an order, such as directions to your house.",
            "What you ordered, when, and what it cost.",
            "A payment reference for an online payment, so we can match it to your order. We never receive your card number, UPI PIN or banking login.",
            "If you came here from a link we sent on WhatsApp, the phone number in that link, so your basket is already linked to you.",
          ]}
        />
        <p>
          There is no account and no password. We do not ask for your date of birth, your email, or
          anything else an order does not need.
        </p>
      </Section>

      <Section title="Why we keep it">
        <Bullets
          items={[
            "To pick, deliver and support your order.",
            "To match your payment to your order, and to handle a refund if one is needed.",
            "To keep the sales and tax records a shop is required to keep.",
          ]}
        />
        <p>We do not sell your information, and we do not share it for advertising.</p>
      </Section>

      <Section title="Who else handles it">
        <p>
          Running the shop online means some of it passes through companies we use. Each sees only
          what they need:
        </p>
        <Bullets
          items={[
            "Our payment provider, to take your payment and process any refund.",
            "WhatsApp, if you choose to order or talk to us there — your messages are covered by their privacy terms as well as ours.",
            "Our hosting and database providers, who store the order data on our behalf.",
          ]}
        />
      </Section>

      <Section title="Tracking">
        <p>
          This site runs <strong>no advertising trackers and no analytics</strong>. Nothing here
          follows you to other sites.
        </p>
        <p>
          Your browser does store your basket and the token that identifies your current order, so
          the shop still works if you reload the page. That stays on your device, and clearing your
          browser data removes it.
        </p>
      </Section>

      <Section title="How long we keep it">
        <p>
          Order and payment records are kept as long as the law requires us to keep business and tax
          records, and then no longer. A basket you never checked out with is cleared automatically.
        </p>
      </Section>

      <Section title="Your choices">
        <Bullets
          items={[
            "You can ask us what we hold about you, and we will tell you.",
            "You can ask us to correct something that is wrong — a misspelled address, for example.",
            "You can ask us to delete your information, and we will, except for records we are legally required to keep.",
          ]}
        />
        <p>
          Ask by emailing{" "}
          <a className="text-brand-700 underline" href={`mailto:${LEGAL.email}`}>
            {LEGAL.email}
          </a>{" "}
          or calling{" "}
          <a className="text-brand-700 underline" href={`tel:+91${LEGAL.phone}`}>
            +91 {LEGAL.phone}
          </a>
          .
        </p>
      </Section>

      <Section title="Keeping it safe">
        <p>
          Traffic to this site is encrypted. Payment credentials never reach our systems — they go
          straight to our payment provider. Access to order data is limited to the people running
          the shop.
        </p>
      </Section>

      <Section title="Changes">
        <p>
          If this policy changes, the new version appears here with a new date at the top. Questions
          about any of it, contact us at the address above.
        </p>
      </Section>
    </PolicyLayout>
  );
}
