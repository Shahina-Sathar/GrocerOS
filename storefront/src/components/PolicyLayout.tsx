/**
 * Shared chrome for the four policy pages.
 *
 * These exist because a payment aggregator will not activate a merchant
 * without them, and behind that the RBI expects a customer handing over money
 * to be able to read the terms before doing so. They are linked from the footer
 * of every page for that reason — do not bury them.
 *
 * The content is written from how the shop actually runs (7 km radius, ~30
 * minute delivery, the real hours and payment methods), not from a template.
 * If any of those change in GrocerOS, the wording here has to change with them,
 * or the site contradicts itself in front of a reviewer.
 */
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { ChevronLeft } from "lucide-react";

import { BRAND, LEGAL } from "../content";

/** Changed by hand when the wording changes — it is a legal document. */
export const POLICY_UPDATED = "29 November 2026";

export function PolicyLayout({
  title,
  intro,
  children,
}: {
  title: string;
  intro: string;
  children: ReactNode;
}) {
  return (
    <div className="page max-w-3xl py-10">
      <Link to="/" className="btn-secondary mb-6">
        <ChevronLeft className="h-4 w-4" aria-hidden /> Back to shop
      </Link>

      <h1 className="font-display text-3xl font-semibold text-ink">{title}</h1>
      <p className="mt-3 text-sm leading-relaxed text-slate-600">{intro}</p>
      <p className="mt-2 text-xs text-slate-500">Last updated {POLICY_UPDATED}</p>

      <div className="mt-8 space-y-7">{children}</div>

      <div className="mt-10 card p-5 text-sm text-slate-600">
        <h2 className="text-xs font-bold uppercase tracking-[0.16em] text-slate-500">
          Who you are dealing with
        </h2>
        <p className="mt-2">
          This shop is operated by <span className="font-semibold text-ink">{LEGAL.name}</span>,
          trading as {BRAND.name}.
        </p>
        <p className="mt-1">
          <a className="text-brand-700 underline" href={`mailto:${LEGAL.email}`}>
            {LEGAL.email}
          </a>{" "}
          ·{" "}
          <a className="text-brand-700 underline" href={`tel:+91${LEGAL.phone}`}>
            +91 {LEGAL.phone}
          </a>
        </p>
      </div>
    </div>
  );
}

/** One numbered section of a policy. */
export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h2 className="font-display text-lg font-semibold text-ink">{title}</h2>
      <div className="mt-2 space-y-3 text-sm leading-relaxed text-slate-600">{children}</div>
    </section>
  );
}

/** A bulleted list inside a section, styled consistently across all four pages. */
export function Bullets({ items }: { items: ReactNode[] }) {
  return (
    <ul className="list-outside list-disc space-y-1.5 pl-5">
      {items.map((item, i) => (
        <li key={i}>{item}</li>
      ))}
    </ul>
  );
}
