# The `order_status` WhatsApp template

This is the one template that carries every progress update to a customer. It
has to be created and approved in WhatsApp Manager before any of those messages
will be delivered — Meta will not send a business-initiated message to someone
who has not messaged you first, and a web shopper never has.

Until it is approved, nothing breaks. The storefront's order timeline works on
its own, and each failed send is recorded on the order in
`sales.customer_alert_error` rather than raised.

## Why one template and not five

Five templates would mean five approvals and five chances for one to be
rejected while the others work, which is a confusing way for a shop to
half-lose this feature. The sentence that differs between stages is passed in
as `{{4}}`; the wording lives in
`backend/app/services/order_status_service.py` (`MESSAGES`).

## What to create

In **WhatsApp Manager → Message templates → Create template**:

| Field | Value |
|---|---|
| Name | `order_status` |
| Category | **Utility** (not Marketing — this is a transactional update) |
| Language | English (`en`) |

Header: **none**.

Body — paste exactly this, including the blank lines:

```
Hi {{1}}, an update on your order #{{2}} from {{3}}.

{{4}}

Tap below to follow your order.
```

Footer: leave empty.

Buttons: add **one** button, type **Visit website**, and set it to **Dynamic**:

| Field | Value |
|---|---|
| Button text | `Track my order` |
| URL type | Dynamic |
| Website URL | `https://greenland.millx.in/t/{{1}}` |

Sample values Meta asks for while you create it:

- `{{1}}` → `Asha`
- `{{2}}` → `57`
- `{{3}}` → `Greenland Supermarket`
- `{{4}}` → `Your order is out for delivery and on its way to you.`
- Button `{{1}}` → `57-abc123`

## The parameter order is load-bearing

The code sends four body parameters in this order, from
`order_notification_service._send_to_customer`:

1. the customer's name (`there` when they did not give one — a template
   parameter may not be empty)
2. the order number
3. the store name
4. the sentence for this stage

A mismatch between that order and the approved template is a **rejected send**,
not a mangled message. If you reword the body, keep the placeholders in the
same sequence.

## Why the link is a path and not `?t=`

The tracking URL is `/t/<order id>-<token>`. The token is what authorises the
order page without a login, so the link has to carry it, and it is appended by
Meta to the URL held in the template. A `?` surviving that round-trip
unencoded is not something to depend on, so the token goes in the path instead.
`storefront/src/pages/TrackPage.tsx` splits it back apart on the first hyphen —
the order id has none, and the url-safe token does.

## Cost

Each of these is a billable utility message. An order that runs the full course
sends five (confirmed, accepted, collecting, out for delivery, delivered), so
roughly ₹0.55–0.70 per order at current Indian utility rates.

If that is more than the shop wants, the dial is `NOTIFY_ON` in
`order_status_service.py`. Removing a status from that set stops its message
and changes nothing else — the storefront timeline reads the timestamps, not
the messages.
