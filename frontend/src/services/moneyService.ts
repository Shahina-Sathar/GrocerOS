import api from "./api";
import { toQueryString } from "../utils/formatters";

/**
 * Money amounts are typed as `string`, not `number`, on purpose.
 *
 * The backend keeps them as Decimal and Pydantic serialises Decimal to a JSON
 * string, so `total_amount: number` elsewhere in this app is a lie the
 * compiler cannot catch. On a page whose whole job is comparing amounts, the
 * type should say what actually arrives. Convert at the point of display with
 * `formatMoney(Number(value))`.
 */
type Money = string;

export interface SettlementRow {
  cf_settlement_id: string | null;
  status: string;
  settlement_utr: string | null;
  gross_amount: Money | null;
  amount_settled: Money | null;
  adjustment: Money | null;
  fees: Money;
  settled_on: string | null;
  initiated_on: string | null;
}

export interface MoneyOrderRow {
  sale_id: number;
  sale_date: string;
  customer_name: string | null;
  payment_method: string | null;
  payment_status: string;
  /** What we charged. */
  order_amount: Money;
  /** What Cashfree says was actually paid. Null when it has no view of it. */
  paid_amount: Money | null;
  gateway_confirmed: boolean;
  /** "settled" | "settling" | "awaiting settlement" | "cash on delivery" | "not paid" */
  settlement_state: string;
  settlement_utr: string | null;
  /** What the shop keeps after Cashfree's cut. Known at payment time, so
   *  this says nothing about whether the money has been paid out yet —
   *  `settled_on` is the field that says that. */
  net_amount: Money | null;
  fees: Money | null;
  settled_on: string | null;
  refunded: boolean;
  /** A plain sentence when the amount paid differs from the order. */
  issue: string | null;
}

export interface MoneyOverview {
  start_date: string;
  end_date: string;
  online_confirmed: Money;
  online_confirmed_count: number;
  awaiting_settlement: Money;
  awaiting_settlement_count: number;
  cod_to_collect: Money;
  cod_to_collect_count: number;
  needs_attention_count: number;
  bank_credited: Money;
  bank_fees: Money;
  last_settlement: SettlementRow | null;
  gateway_configured: boolean;
  payments_enabled: boolean;
  is_test_mode: boolean;
  cashfree_error: string | null;
  orders: MoneyOrderRow[];
  settlements: SettlementRow[];
}

export const moneyService = {
  async getOverview(params: {
    start?: string;
    end?: string;
    refresh?: boolean;
  }): Promise<MoneyOverview> {
    const query = toQueryString({
      start: params.start,
      end: params.end,
      refresh: params.refresh ? true : undefined,
    });
    const { data } = await api.get<MoneyOverview>(`/money/overview${query}`);
    return data;
  },
};
