"""Tell the shopkeeper, on WhatsApp, that a web order needs their attention.

Without a payment gateway nobody can confirm a UPI payment automatically, so
the shopkeeper has to look. Previously nothing told them to: they had to keep
refreshing the admin Billing page. These alerts close that gap — they carry the
order, the amount, and (once the shopper claims payment) the UPI reference to
match against.

Every function here is best-effort. A messaging failure must never break
checkout, so all of them swallow their exceptions and log instead.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.encryption import decrypt_value
from app.models.sale import Sale
from app.models.store import Store
from app.models.store_payment_config import StorePaymentConfig
from app.models.store_whatsapp_config import StoreWhatsAppConfig
from app.services.storefront_service import COD_PAYMENT_METHOD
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


async def _send_to_shopkeeper(
    session: AsyncSession,
    store: Store,
    text: str,
    template: tuple[str, list[str]] | None = None,
) -> str | None:
    """Send an alert to every configured notification number.

    `text` is the free-form message. `template` is the approved template and its
    parameters, used instead when `whatsapp_use_templates` is on — which is how
    an alert reaches a phone whose 24-hour window is shut. Passing both means
    turning the setting off reverts to free-form with no other change, so the
    switch is the rollback.

    Returns None on success, or a short reason why nothing was delivered. The
    caller records that against the order, because an alert that silently never
    arrives is worse than no alert at all: the shop believes it is covered.
    """
    numbers = notification_numbers(store)
    if not numbers:
        logger.debug("Store %s has no notification number; skipping alert", store.id)
        return "no notification number set"

    config = (
        await session.execute(
            select(StoreWhatsAppConfig).where(StoreWhatsAppConfig.store_id == store.id)
        )
    ).scalar_one_or_none()
    if config is None or not config.is_whatsapp_enabled:
        logger.debug("WhatsApp not enabled for store %s; skipping alert", store.id)
        return "WhatsApp not enabled for this store"

    try:
        access_token = decrypt_value(config.access_token)
    except Exception:
        logger.warning("Could not decrypt WhatsApp token for store %s", store.id)
        return "WhatsApp token could not be read"

    api = WhatsAppAPIService(
        access_token=access_token,
        phone_number_id=config.phone_number_id,
        mock_mode=config.is_mock_mode,
    )

    # One number failing must not stop the other: the whole point of having two
    # is that a problem with one phone does not lose the order.
    use_template = bool(template) and settings.whatsapp_use_templates

    failures: list[str] = []
    for number in numbers:
        try:
            if use_template and template is not None:
                await api.send_template(number, template[0], template[1], TEMPLATE_LANGUAGE)
            else:
                await api.send_text(number, text)
        except Exception as exc:
            logger.warning("Alert to %s failed for store %s: %s", number, store.id, exc)
            failures.append(f"{number}: {type(exc).__name__}")

    if len(failures) == len(numbers):
        return "; ".join(failures)[:200]
    if failures:
        # Partially delivered. Someone was told, so this is not a failure, but
        # it is worth seeing before the working phone is the one that breaks.
        logger.warning("Alert partially delivered for store %s: %s", store.id, failures)
    return None


def _money(amount: Decimal) -> str:
    return f"Rs {float(amount):.2f}"


def _record(sale: Sale, error: str | None) -> None:
    """Note on the order whether its alert got out.

    Without this a dropped alert is invisible: the send path has several
    reasons to give up quietly, and every caller swallows exceptions so that a
    messaging problem can never break a checkout. The admin shows `alert_error`
    on the order so the shop finds out from the screen rather than from a
    customer asking where their groceries are.
    """
    sale.alert_sent_at = datetime.now(UTC)
    sale.alert_error = error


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

        error = await _send_to_shopkeeper(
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
        _record(sale, error)
    except Exception:
        logger.exception("Failed to send new-order alert for sale %s", sale.id)
        _record(sale, "alert failed unexpectedly")


async def notify_payment_claimed(session: AsyncSession, store: Store, sale: Sale) -> None:
    try:
        error = await _send_to_shopkeeper(
            session,
            store,
            f"💰 *Payment claimed for order #{sale.id}*\n\n"
            f"Amount: {_money(sale.total_amount)}\n"
            f"UPI reference: {sale.payment_utr or 'Not given'}\n"
            f"Customer: {sale.customer_name or 'Not given'}\n\n"
            f"Check this reference in your UPI app, then mark the order paid in "
            f"GrocerOS. The customer is waiting on that.",
        )
        _record(sale, error)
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

        error = await _send_to_shopkeeper(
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
        _record(sale, error)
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
        error = await _send_to_shopkeeper(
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
        _record(sale, error)
    except Exception:
        logger.exception("Failed to send payment-problem alert for sale %s", sale.id)
        _record(sale, "alert failed unexpectedly")
