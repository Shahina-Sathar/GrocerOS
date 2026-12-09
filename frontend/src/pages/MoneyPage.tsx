import { useCallback, useEffect, useState } from "react";

import { Badge, Button, Card, CardSkeleton, Input } from "../components/ui";
import { getApiError } from "../services/api";
import { moneyService, MoneyOrderRow, MoneyOverview, SettlementRow } from "../services/moneyService";
import { formatDateTime, formatDay, formatMoney } from "../utils/formatters";

/**
 * Where the shop's web money is.
 *
 * Cashfree settles T+2, so money paid on Monday reaches the bank on Wednesday
 * and the shopkeeper otherwise has no way to follow it without logging into
 * Cashfree — which cannot tell him which of *his* orders a payout was, and
 * knows nothing about cash on delivery.
 *
 * Every figure here is computed on the server. With no test setup in this app,
 * the safe amount of money arithmetic to do in the browser is none.
 */

const rupees = (value: string | null | undefined): string =>
  value === null || value === undefined ? "—" : `₹${formatMoney(Number(value))}`;

function isoDaysAgo(days: number): string {
  const d = new Date();
  d.setDate(d.getDate() - days);
  return d.toISOString().slice(0, 10);
}

function stateVariant(state: string): "default" | "warn" | "success" | "danger" {
  if (state === "settled") return "success";
  if (state === "settling" || state === "awaiting settlement") return "warn";
  if (state === "not paid") return "danger";
  return "default";
}

function Metric({
  label,
  value,
  hint,
  tone,
}: {
  label: string;
  value: string;
  hint?: string;
  tone?: "ok" | "warn" | "danger";
}) {
  const toneClass =
    tone === "warn" ? "text-amber-700" : tone === "danger" ? "text-red-700" : "text-slate-900";
  return (
    <Card className="min-h-24">
      <p className="text-xs font-medium text-slate-600">{label}</p>
      <p className={`mt-1 text-2xl font-semibold ${toneClass}`}>{value}</p>
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </Card>
  );
}

export function MoneyPage() {
  const [start, setStart] = useState(() => isoDaysAgo(30));
  const [end, setEnd] = useState(() => new Date().toISOString().slice(0, 10));
  const [data, setData] = useState<MoneyOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(
    async (refresh = false) => {
      setLoading(true);
      setError("");
      try {
        setData(await moneyService.getOverview({ start, end, refresh }));
      } catch (err) {
        setError(getApiError(err));
      } finally {
        setLoading(false);
      }
    },
    [start, end]
  );

  // Loads on mount and whenever the range changes. Deliberately no polling:
  // this calls Cashfree, and the admin app already polls /sales/web every 30s.
  useEffect(() => {
    void load();
  }, [load]);

  const orders = data?.orders ?? [];
  const flagged = orders.filter((o) => o.issue);

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Money</h1>
          <p className="text-sm text-slate-600">
            What has reached the bank, what is on its way, and what is still to collect.
          </p>
        </div>
        <div className="flex items-end gap-2">
          <Input
            label="From"
            type="date"
            value={start}
            max={end}
            onChange={(e) => setStart(e.target.value)}
          />
          <Input
            label="To"
            type="date"
            value={end}
            min={start}
            onChange={(e) => setEnd(e.target.value)}
          />
          <Button variant="secondary" onClick={() => void load(true)} loading={loading}>
            Refresh
          </Button>
        </div>
      </header>

      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </div>
      )}

      {/* Why the numbers might be empty. A confident zero is worse than an
          explanation, because the shop cannot tell the two apart. */}
      {data && !data.gateway_configured && (
        <div className="rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          No payment gateway is set up for this shop, so only cash-on-delivery figures are shown.
        </div>
      )}
      {data?.is_test_mode && (
        <div className="rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          Cashfree is in <strong>test mode</strong>. These are sandbox figures, not real money.
        </div>
      )}
      {data?.cashfree_error && (
        <div className="rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          {data.cashfree_error}. Cash-on-delivery figures below are still correct.
        </div>
      )}

      {loading && !data ? (
        <CardSkeleton count={4} />
      ) : (
        data && (
          <>
            <section className="space-y-2">
              <h2 className="text-sm font-semibold text-slate-600">
                Orders placed {formatDay(data.start_date)} – {formatDay(data.end_date)}
              </h2>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <Metric
                  label="Paid online"
                  value={rupees(data.online_confirmed)}
                  hint={`${data.online_confirmed_count} order${data.online_confirmed_count === 1 ? "" : "s"} confirmed by Cashfree`}
                />
                <Metric
                  label="Awaiting settlement"
                  value={rupees(data.awaiting_settlement)}
                  hint={`${data.awaiting_settlement_count} waiting · reaches the bank about 2 working days after payment`}
                  tone="warn"
                />
                <Metric
                  label="Cash to collect"
                  value={rupees(data.cod_to_collect)}
                  hint={`${data.cod_to_collect_count} order${data.cod_to_collect_count === 1 ? "" : "s"} on delivery`}
                />
                <Metric
                  label="Needs a look"
                  value={String(data.needs_attention_count)}
                  hint={
                    data.needs_attention_count
                      ? "An amount paid does not match the order"
                      : "Every payment matches its order"
                  }
                  tone={data.needs_attention_count ? "danger" : undefined}
                />
              </div>
            </section>

            <section className="space-y-2">
              <h2 className="text-sm font-semibold text-slate-600">
                Reached the bank in this period
              </h2>
              <p className="text-xs text-slate-500">
                A different count from the figures above: money settled now can belong to orders
                placed before this period began, so the two are not meant to add up.
              </p>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <Metric label="Credited" value={rupees(data.bank_credited)} />
                <Metric
                  label="Cashfree's fees"
                  value={rupees(data.bank_fees)}
                  hint={
                    Number(data.bank_fees) === 0
                      ? "Nothing deducted — UPI carries no merchant fee"
                      : "Deducted before the money was credited"
                  }
                />
                <Metric
                  label="Last credit"
                  value={rupees(data.last_settlement?.amount_settled)}
                  hint={
                    data.last_settlement
                      ? `${formatDateTime(data.last_settlement.settled_on)} · UTR ${data.last_settlement.settlement_utr ?? "—"}`
                      : "Nothing settled yet"
                  }
                />
                <Metric
                  label="Settlements"
                  value={String(data.settlements.length)}
                  hint="Separate credits into the bank"
                />
              </div>
            </section>

            {flagged.length > 0 && (
              <section className="space-y-2">
                <h2 className="text-sm font-semibold text-red-800">Check these</h2>
                <Card>
                  <ul className="space-y-2 text-sm">
                    {flagged.map((o) => (
                      <li key={o.sale_id} className="text-red-800">
                        <strong>Order #{o.sale_id}</strong> — {o.issue}. It has not been marked
                        paid.
                      </li>
                    ))}
                  </ul>
                </Card>
              </section>
            )}

            <OrdersTable orders={orders} />
            <SettlementsList settlements={data.settlements} />
          </>
        )
      )}
    </div>
  );
}

function OrdersTable({ orders }: { orders: MoneyOrderRow[] }) {
  if (orders.length === 0) {
    return (
      <Card>
        <p className="px-4 py-8 text-center text-sm text-slate-600">
          No web orders in this period.
        </p>
      </Card>
    );
  }

  return (
    <section className="space-y-2">
      <h2 className="text-sm font-semibold text-slate-600">Every web order</h2>

      <Card padding="none" className="hidden overflow-x-auto md:block">
        <table className="w-full min-w-[840px] text-left text-sm">
          <thead className="border-b border-slate-200 text-slate-600">
            <tr>
              <th className="px-4 py-3 font-medium">Order</th>
              <th className="px-4 py-3 font-medium">Date</th>
              <th className="px-4 py-3 font-medium">How</th>
              <th className="px-4 py-3 text-right font-medium">Order</th>
              <th className="px-4 py-3 text-right font-medium">Paid</th>
              <th className="px-4 py-3 text-right font-medium">Fee</th>
              <th className="px-4 py-3 font-medium">Where the money is</th>
              <th className="px-4 py-3 font-medium">Reference</th>
            </tr>
          </thead>
          <tbody>
            {orders.map((o) => (
              <tr
                key={o.sale_id}
                className={`border-b border-slate-100 ${o.issue ? "bg-red-50" : ""}`}
              >
                <td className="px-4 py-3 font-medium text-slate-900">#{o.sale_id}</td>
                <td className="px-4 py-3 text-slate-600">{formatDay(o.sale_date)}</td>
                <td className="px-4 py-3 text-slate-600">
                  {o.payment_method === "cod" ? "On delivery" : "Online"}
                </td>
                <td className="px-4 py-3 text-right">{rupees(o.order_amount)}</td>
                <td className={`px-4 py-3 text-right ${o.issue ? "font-semibold text-red-800" : ""}`}>
                  {rupees(o.paid_amount)}
                </td>
                <td className="px-4 py-3 text-right text-slate-600">{rupees(o.fees)}</td>
                <td className="px-4 py-3">
                  <Badge variant={stateVariant(o.settlement_state)}>{o.settlement_state}</Badge>
                  {o.refunded && <span className="ml-1 text-xs text-slate-600">refunded</span>}
                </td>
                <td className="px-4 py-3 font-mono text-xs text-slate-600">
                  {o.settlement_utr ?? "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>

      {/* Mobile: four facts, not eight columns squeezed. */}
      <div className="space-y-2 md:hidden">
        {orders.map((o) => (
          <Card key={o.sale_id} className={o.issue ? "border-red-200 bg-red-50" : ""}>
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="font-medium text-slate-900">#{o.sale_id}</p>
                <p className="text-xs text-slate-600">{formatDay(o.sale_date)}</p>
              </div>
              <div className="text-right">
                <p className="font-semibold">{rupees(o.order_amount)}</p>
                <Badge variant={stateVariant(o.settlement_state)}>{o.settlement_state}</Badge>
              </div>
            </div>
            {o.issue && <p className="mt-2 text-xs font-medium text-red-800">{o.issue}</p>}
            {o.settlement_utr && (
              <p className="mt-1 font-mono text-xs text-slate-600">Ref {o.settlement_utr}</p>
            )}
          </Card>
        ))}
      </div>
    </section>
  );
}

function SettlementsList({ settlements }: { settlements: SettlementRow[] }) {
  if (settlements.length === 0) {
    return null;
  }
  return (
    <section className="space-y-2">
      <h2 className="text-sm font-semibold text-slate-600">Credits into the bank</h2>
      <div className="space-y-2">
        {settlements.map((s) => (
          <Card key={s.cf_settlement_id ?? s.settlement_utr ?? Math.random()}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="font-medium text-slate-900">{rupees(s.amount_settled)}</p>
                <p className="text-xs text-slate-600">
                  {formatDateTime(s.settled_on)} · UTR{" "}
                  <span className="font-mono">{s.settlement_utr ?? "—"}</span>
                </p>
              </div>
              <div className="text-right text-xs text-slate-600">
                <Badge variant={s.status === "SUCCESS" ? "success" : "warn"}>{s.status}</Badge>
                <p className="mt-1">
                  {rupees(s.gross_amount)} taken · {rupees(s.fees)} fees
                </p>
              </div>
            </div>
          </Card>
        ))}
      </div>
    </section>
  );
}
