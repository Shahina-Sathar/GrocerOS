"""WhatsApp messages about a web order, to the shopkeeper and to the customer.

Two audiences, one set of plumbing. The shopkeeper's alerts came first: without
a payment gateway nobody can confirm a UPI payment automatically, so they have
to look, and nothing told them to — they kept refreshing the admin Billing
page. Those alerts carry the order, the amount, and (once the shopper claims
payment) the UPI reference to match against.

The customer's updates close the matching gap at the other end. Their order
page could only ever show payment state, so from checkout until the groceries
arrived it said "We're preparing your order" no matter how far along the shop
actually was. `notify_customer_status` is what makes the shop's taps reach the
person waiting for the delivery.

The two differ in one important way. A shopkeeper might plausibly be inside
Meta's 24-hour window, so their alerts fall back to free-form text. A web
customer never is — they ordered on a website, not by messaging the shop — so
for them a template is not an optimisation but the only thing that will be
delivered at all. `whatsapp_use_templates` still gates it, because that switch
is the rollback for both.

Every function here is best-effort. A messaging failure must never break
checkout or a status change, so all of them swallow their exceptions and log
instead.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import NamedTuple
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.encryption import decrypt_value
from app.models.sale import Sale
from app.models.store import Store
from app.models.store_payment_config import StorePaymentConfig
from app.models.store_whatsapp_config import StoreWhatsAppConfig
from app.services import order_status_service
from app.services.storefront_service import COD_PAYMENT_METHOD, WEB_ORDER_SOURCE
from app.services.whatsapp_api_service import WhatsAppAPIService

logger = logging.getLogger(__name__)


async def _gateway_enabled(session: AsyncSession, store: Store) -> bool:
    """Whether this store confirms payments through a gateway.

    Decides which promise the new-order alert makes. Read here rather than
    imported from payment_gateway_service, which imports this module's caller
    and would make the cycle.
    """
    config = (
        await session.execute(
            select(StorePaymentConfig.is_payments_enabled).where(
                StorePaymentConfig.store_id == store.id
            )
        )
    ).scalar_one_or_none()
    return bool(config)


def _wa_number(raw: str | None) -> str:
    """WhatsApp wants a full international number, digits only.

    Shopkeepers type their number the way they say it ("9947885883"), which the
    Cloud API rejects. Assume India for a bare 10-digit number, the same
    assumption the storefront already makes for the store's own phone.
    """
    digits = "".join(ch for ch in (raw or "") if ch.isdigit())
    if len(digits) == 10:
        return f"91{digits}"
    return digits


class AlertResult(NamedTuple):
    """What became of one alert attempt.

    `error` is why nothing was delivered, or None. `message_ids` are the ids
    Meta returned for what it accepted — the only way to join a send to the
    delivery report that arrives later on the webhook.
    """

    error: str | None
    message_ids: list[str]


def _message_id(response: object) -> str | None:
    """Pull the wamid out of a Cloud API send response, if there is one."""
    if not isinstance(response, dict):
        return None
    messages = response.get("messages")
    if isinstance(messages, list) and messages and isinstance(messages[0], dict):
        wamid = messages[0].get("id")
        return str(wamid) if wamid else None
    return None


def notification_numbers(store: Store) -> list[str]:
    """Every number this store wants alerts on, normalised and de-duplicated.

    Two numbers so the shop is still reached when one phone is unattended —
    typically the owner and whoever is on shift. De-duplicated after
    normalising, because the same number written two ways ("9947885883" and
    "+91 99478 85883") would otherwise be messaged twice and billed twice.
    """
    seen: list[str] = []
    for raw in (store.notification_phone, store.notification_phone_2):
        number = _wa_number(raw)
        if number and number not in seen:
            seen.append(number)
    return seen


# Meta-approved templates. These names, the language, and the number and order
# of parameters must match what was approved in WhatsApp Manager exactly — a
# mismatch is a rejected send, not a mangled message. Every tenant creates
# templates with these names against their own WhatsApp account.
TEMPLATE_NEW_ORDER = "new_web_order"
TEMPLATE_ORDER_PAID = "web_order_paid"
TEMPLATE_LANGUAGE = "en"


def _param(value: object, fallback: str = "Not given") -> str:
    """One template parameter, in the shape Meta will accept.

    Parameters may not contain newlines, tabs or long runs of spaces, and may
    not be empty — and unlike free-form text a parameter cannot be left out, so
    a missing value needs a word rather than nothing.
    """
    text = " ".join(str(value).split()) if value is not None else ""
    return text or fallback


async def _api_for_store(
    session: AsyncSession, store: Store
) -> tuple[WhatsAppAPIService | None, str | None]:
    """A Cloud API client for this store, or why there isn't one.

    Returns the reason rather than raising it, because every caller records
    that reason against the order: a store that quietly cannot send is the
    failure mode worth making visible, since the shop goes on believing its
    customers are being kept informed.
    """
    config = (
        await session.execute(
            select(StoreWhatsAppConfig).where(StoreWhatsAppConfig.store_id == store.id)
        )
    ).scalar_one_or_none()
    if config is None or not config.is_whatsapp_enabled:
        logger.debug("WhatsApp not enabled for store %s; skipping message", store.id)
        return None, "WhatsApp not enabled for this store"

    try:
        access_token = decrypt_value(config.access_token)
    except Exception:
        logger.warning("Could not decrypt WhatsApp token for store %s", store.id)
        return None, "WhatsApp token could not be read"

    return (
        WhatsAppAPIService(
            access_token=access_token,
            phone_number_id=config.phone_number_id,
            mock_mode=config.is_mock_mode,
        ),
        None,
    )


async def _send_to_shopkeeper(
    session: AsyncSession,
    store: Store,
    text: str,
    template: tuple[str, list[str]] | None = None,
) -> AlertResult:
    """Send an alert to every configured notification number.

    `text` is the free-form message. `template` is the approved template and its
    parameters, used instead when `whatsapp_use_templates` is on — which is how
    an alert reaches a phone whose 24-hour window is shut. Passing both means
    turning the setting off reverts to free-form with no other change, so the
    switch is the rollback.

    Returns the outcome: why nothing was delivered, if so, and the message ids
    Meta accepted. The caller records both against the order, because an alert
    that silently never arrives is worse than no alert at all — the shop
    believes it is covered — and because a delivery report arrives later keyed
    only by the message id.
    """
    numbers = notification_numbers(store)
    if not numbers:
        logger.debug("Store %s has no notification number; skipping alert", store.id)
        return AlertResult("no notification number set", [])

    api, problem = await _api_for_store(session, store)
    if api is None:
        return AlertResult(problem, [])

    # One number failing must not stop the other: the whole point of having two
    # is that a problem with one phone does not lose the order.
    use_template = bool(template) and settings.whatsapp_use_templates

    failures: list[str] = []
    message_ids: list[str] = []
    for number in numbers:
        try:
            if use_template and template is not None:
                response = await api.send_template(
                    number, template[0], template[1], TEMPLATE_LANGUAGE
                )
            else:
                response = await api.send_text(number, text)
            wamid = _message_id(response)
            if wamid:
                message_ids.append(wamid)
                # "accepted", not "delivered" — Meta reports the real outcome
                # later, against this id, on the webhook.
                logger.info(
                    "Alert accepted by Meta for store %s, number %s, id %s",
                    store.id,
                    number,
                    wamid,
                )
        except Exception as exc:
            logger.warning("Alert to %s failed for store %s: %s", number, store.id, exc)
            failures.append(f"{number}: {type(exc).__name__}")

    if len(failures) == len(numbers):
        return AlertResult("; ".join(failures)[:200], message_ids)
    if failures:
        # Partially delivered. Someone was told, so this is not a failure, but
        # it is worth seeing before the working phone is the one that breaks.
        logger.warning("Alert partially delivered for store %s: %s", store.id, failures)
    return AlertResult(None, message_ids)


def _money(amount: Decimal) -> str:
    return f"Rs {float(amount):.2f}"


def _record(sale: Sale, result: "AlertResult | str | None") -> None:
    """Note on the order whether its alert got out.

    Without this a dropped alert is invisible: the send path has several
    reasons to give up quietly, and every caller swallows exceptions so that a
    messaging problem can never break a checkout. The admin shows `alert_error`
    on the order so the shop finds out from the screen rather than from a
    customer asking where their groceries are.
    """
    sale.alert_sent_at = datetime.now(UTC)
    if isinstance(result, AlertResult):
        sale.alert_error = result.error
        # Comma-joined when the alert went to both numbers, so either delivery
        # report can be matched back to this order.
        sale.alert_message_id = ",".join(result.message_ids)[:255] or None
    else:
        # A bare string: the unexpected-failure path, which has no ids.
        sale.alert_error = result


async def notify_new_web_order(session: AsyncSession, store: Store, sale: Sale) -> None:
    """Tell the shop an order arrived — but only when there is nothing to wait for.

    A gateway order is not worth announcing at checkout. The money has not
    moved, the order may never be paid for, and an alert that often leads
    nowhere teaches a shop to stop reading alerts. Those stores get one alert
    instead, when the payment is confirmed, which is the moment that actually
    means something. The admin's Web Orders badge still shows the order
    immediately, so nothing is hidden in the meantime.

    Pay-on-delivery is different: there is nothing to wait for, so the shop is
    told now and collects at the door.

    A store with no gateway is told now too, and this is the case to be careful
    about — no webhook will ever fire for it, so suppressing this would be the
    only alert it ever had.
    """
    try:
        if sale.payment_method == COD_PAYMENT_METHOD:
            heading = f"🛒 *New online order #{sale.id}* — 💵 PAY ON DELIVERY"
            footer = (
                f"Collect {_money(sale.total_amount)} at the door, then mark the "
                f"order paid in GrocerOS."
            )
        elif await _gateway_enabled(session, store):
            # Nothing is sent and nothing is recorded as failed: the alert for
            # this order is notify_payment_confirmed, which has not fired yet.
            logger.debug(
                "Order %s pays by gateway; holding the alert until payment confirms",
                sale.id,
            )
            return
        else:
            heading = f"🛒 *New online order #{sale.id}*"
            footer = (
                "Waiting for UPI payment. You'll get another message when the "
                "customer says they've paid."
            )
        customer = sale.customer_name or "Not given"
        if sale.customer_phone:
            customer = f"{customer} ({sale.customer_phone})"

        result = await _send_to_shopkeeper(
            session,
            store,
            f"{heading}\n\n"
            f"Total: {_money(sale.total_amount)}\n"
            f"Customer: {customer}\n"
            f"Deliver to: {sale.delivery_address or 'Not given'}\n\n"
            f"{footer}",
            # Order matches the approved template: id, total, customer,
            # address, next action.
            template=(
                TEMPLATE_NEW_ORDER,
                [
                    _param(sale.id),
                    _param(_money(sale.total_amount)),
                    _param(customer),
                    _param(sale.delivery_address),
                    _param(footer),
                ],
            ),
        )
        _record(sale, result)
    except Exception:
        logger.exception("Failed to send new-order alert for sale %s", sale.id)
        _record(sale, "alert failed unexpectedly")


async def notify_payment_claimed(session: AsyncSession, store: Store, sale: Sale) -> None:
    try:
        result = await _send_to_shopkeeper(
            session,
            store,
            f"💰 *Payment claimed for order #{sale.id}*\n\n"
            f"Amount: {_money(sale.total_amount)}\n"
            f"UPI reference: {sale.payment_utr or 'Not given'}\n"
            f"Customer: {sale.customer_name or 'Not given'}\n\n"
            f"Check this reference in your UPI app, then mark the order paid in "
            f"GrocerOS. The customer is waiting on that.",
        )
        _record(sale, result)
    except Exception:
        logger.exception("Failed to send payment-claim alert for sale %s", sale.id)
        _record(sale, "alert failed unexpectedly")


async def notify_payment_confirmed(session: AsyncSession, store: Store, sale: Sale) -> None:
    """The payment gateway has confirmed the money arrived.

    This is the only alert that can say so as a fact rather than the customer's
    word: the webhook was signature-verified and the amount checked against our
    own record. So it is the one that authorises handing the order over, and it
    says exactly that.
    """
    try:
        customer = sale.customer_name or "Not given"
        if sale.customer_phone:
            customer = f"{customer} ({sale.customer_phone})"

        result = await _send_to_shopkeeper(
            session,
            store,
            f"✅ *Payment received for order #{sale.id}*\n\n"
            f"Amount: {_money(sale.total_amount)}\n"
            f"Customer: {customer}\n"
            f"Deliver to: {sale.delivery_address or 'Not given'}\n"
            f"{f'Reference: {sale.payment_utr}' if sale.payment_utr else ''}\n\n"
            f"Confirmed by the payment gateway — nothing to check. "
            f"Safe to pack and send.",
            # Order matches the approved template: id, amount, customer,
            # address, reference. The reference needs a word rather than an
            # empty string — a template parameter cannot be blank, and the
            # free-form version simply omitted the line.
            template=(
                TEMPLATE_ORDER_PAID,
                [
                    _param(sale.id),
                    _param(_money(sale.total_amount)),
                    _param(customer),
                    _param(sale.delivery_address),
                    _param(sale.payment_utr, "Not provided"),
                ],
            ),
        )
        _record(sale, result)
    except Exception:
        logger.exception("Failed to send payment-confirmed alert for sale %s", sale.id)
        _record(sale, "alert failed unexpectedly")


async def notify_payment_problem(
    session: AsyncSession, store: Store, sale: Sale, reason: str
) -> None:
    """Something went wrong with a payment that needs a person to look.

    Deliberately worded as a problem rather than an order, because the two need
    opposite reactions. An amount mismatch in particular is security-relevant:
    the gateway reported a figure that is not what we charged, and until now
    that only ever reached a log file nobody reads.
    """
    try:
        result = await _send_to_shopkeeper(
            session,
            store,
            f"⚠️ *Payment problem on order #{sale.id}*\n\n"
            f"{reason}\n\n"
            f"Order total: {_money(sale.total_amount)}\n"
            f"Customer: {sale.customer_name or 'Not given'}"
            f"{f' ({sale.customer_phone})' if sale.customer_phone else ''}\n\n"
            f"This order has NOT been marked paid. Check it in GrocerOS before "
            f"handing anything over.",
        )
        # Recorded like every other alert. This is the one that must not go
        # missing quietly: if nobody was told about an amount mismatch, the
        # order page is the only remaining way anyone finds out.
        _record(sale, result)
    except Exception:
        logger.exception("Failed to send payment-problem alert for sale %s", sale.id)
        _record(sale, "alert failed unexpectedly")


# ──────────────────────────────────────────────────────────────────────────────
# The customer's side
# ──────────────────────────────────────────────────────────────────────────────

#: One template serves every customer update, with the sentence that differs
#: passed in as a parameter. Five templates would mean five Meta approvals and
#: five chances for one of them to be rejected while the others work, which is
#: a confusing way for a shop to half-lose this feature.
TEMPLATE_ORDER_STATUS = "order_status"

#: What the customer is told at the moment their order becomes real. For a
#: pay-on-delivery order that is checkout; for a gateway order it is when the
#: payment is confirmed, which is the same rule the shopkeeper's alert follows.
CONFIRMED_MESSAGE = (
    "We've got your order and the store has been notified. "
    "We'll message you as it progresses."
)


def _tracking_suffix(sale: Sale) -> str | None:
    """The variable tail of the tracking link: "<reference>-<token>".

    The order page authenticates on the cart token, so a link that works
    without a login has to carry it. That is sound here - it goes only to the
    number that placed the order, and it unlocks nothing but that one order -
    but it does mean the token passes through Meta, so it is sent as a path
    segment rather than a query string. A dynamic URL button appends this to
    the address held in the approved template, and `?` surviving that
    round-trip unencoded is not something to depend on.

    Split back apart on the *first* hyphen only: the reference has none, and
    the token is url-safe base64, which does.

    The reference and not `sale.id`, because this link is what the customer
    opens and what sits in their browser's address bar - putting the key there
    would hand over the shop's order count no matter what the page displays.
    """
    if not sale.payment_reference:
        return None
    return f"{sale.public_reference or sale.id}-{sale.payment_reference}"


def _tracking_url(store: Store, sale: Sale) -> str | None:
    """The whole tracking link, for the free-form text version of a message."""
    suffix = _tracking_suffix(sale)
    if not suffix or not store.storefront_url:
        return None
    return f"{store.storefront_url.rstrip('/')}/t/{suffix}"


def _record_customer(sale: Sale, result: "AlertResult | str | None") -> None:
    """Note whether the customer's update got out.

    Kept apart from `_record`, which covers the shopkeeper's alert, so that a
    customer message failing cannot overwrite the record of whether the *shop*
    was told. Those are separate questions and the shop acts on them
    differently.
    """
    sale.customer_alerted_at = datetime.now(UTC)
    error = result.error if isinstance(result, AlertResult) else result
    sale.customer_alert_error = error[:200] if error else None


async def _send_to_customer(
    session: AsyncSession, store: Store, sale: Sale, sentence: str
) -> AlertResult:
    """Send one progress update to the person who placed the order.

    `sentence` is the only part that changes between stages; everything else is
    fixed by the approved template. It is passed through `_param`, so a stray
    newline becomes a space rather than a rejected send.
    """
    # Only a web order can be messaged this way, and the reason is mechanical
    # rather than a matter of taste: the approved template ends in a button
    # pointing at the shopper's order page, and that page authorises on the
    # cart token. A till sale or a WhatsApp order has no token, so the button
    # would have no parameter and Meta would reject the whole send. A walk-in
    # customer should not be messaged about shelf-picking anyway.
    if sale.order_source != WEB_ORDER_SOURCE:
        logger.debug("Order %s is not a web order; no customer update", sale.id)
        return AlertResult("not a web order", [])

    number = _wa_number(sale.customer_phone)
    if not number:
        # Checkout does not require a phone number, so this is an ordinary
        # outcome, not a fault. The order page still shows every stage.
        logger.debug("Order %s has no usable customer number; skipping update", sale.id)
        return AlertResult("no customer phone number on the order", [])

    api, problem = await _api_for_store(session, store)
    if api is None:
        return AlertResult(problem, [])

    suffix = _tracking_suffix(sale)
    if settings.whatsapp_use_templates and not suffix:
        # The template's button needs this parameter, so sending without it is
        # a guaranteed rejection. Better to say so than to spend a message
        # finding out.
        logger.warning("Order %s has no tracking token; cannot send the template", sale.id)
        return AlertResult("order has no tracking token", [])

    link = _tracking_url(store, sale)
    try:
        if settings.whatsapp_use_templates:
            response = await api.send_template(
                number,
                TEMPLATE_ORDER_STATUS,
                # Order matches the approved template: customer, order number,
                # store, what has happened.
                [
                    _param(sale.customer_name, "there"),
                    _param(sale.public_reference or sale.id),
                    _param(store.name),
                    _param(sentence),
                ],
                TEMPLATE_LANGUAGE,
                url_suffix=suffix,
            )
        else:
            text = (
                f"*Order #{sale.public_reference or sale.id}* — {store.name}"
                f"\n\n{sentence}"
            )
            if link:
                text += f"\n\nFollow your order: {link}"
            response = await api.send_text(number, text)
    except Exception as exc:
        logger.warning("Customer update for order %s failed: %s", sale.id, exc)
        return AlertResult(f"{type(exc).__name__}: {exc}"[:200], [])

    wamid = _message_id(response)
    if wamid:
        logger.info("Customer update accepted by Meta for order %s, id %s", sale.id, wamid)
    return AlertResult(None, [wamid] if wamid else [])


async def notify_customer_order_confirmed(
    session: AsyncSession, store: Store, sale: Sale
) -> None:
    """Tell the customer their order is in, and give them the tracking link.

    This is the message that matters most, because it is the one carrying the
    link back to their order page. Without it the only route back is whatever
    the browser still remembers, which is gone the moment they close the tab on
    a different device.
    """
    try:
        _record_customer(sale, await _send_to_customer(session, store, sale, CONFIRMED_MESSAGE))
    except Exception:
        logger.exception("Failed to send order confirmation for sale %s", sale.id)
        _record_customer(sale, "confirmation failed unexpectedly")


async def notify_customer_status(session: AsyncSession, store: Store, sale: Sale) -> None:
    """Tell the customer the order has moved on, if this stage is worth a message.

    Called only when `order_status_service.advance` reported a real change, so
    a shopkeeper double-tapping a button on their phone does not message the
    customer twice.
    """
    sentence = order_status_service.MESSAGES.get(sale.delivery_status)
    if sentence is None or sale.delivery_status not in order_status_service.NOTIFY_ON:
        logger.debug(
            "Status %s on order %s is not announced to the customer",
            sale.delivery_status,
            sale.id,
        )
        return
    try:
        _record_customer(sale, await _send_to_customer(session, store, sale, sentence))
    except Exception:
        logger.exception("Failed to send status update for sale %s", sale.id)
        _record_customer(sale, "status update failed unexpectedly")


async def notify_customer_at_checkout(session: AsyncSession, store: Store, sale: Sale) -> None:
    """Confirm the order to the customer, unless a payment is still pending.

    Follows exactly the same rule as `notify_new_web_order`, and for the same
    reason: a gateway order is not confirmed yet. Telling the customer "we've
    got your order" before the money has moved would be the one message in the
    sequence that could turn out to be untrue, and an abandoned checkout would
    leave them waiting for groceries nobody is packing.

    Pay-on-delivery and manual-UPI stores send now - for them there is no later
    moment, so suppressing this would mean the customer never gets the link.
    """
    if sale.payment_method != COD_PAYMENT_METHOD and await _gateway_enabled(session, store):
        logger.debug(
            "Order %s pays by gateway; holding the customer's confirmation until payment",
            sale.id,
        )
        return
    await notify_customer_order_confirmed(session, store, sale)
