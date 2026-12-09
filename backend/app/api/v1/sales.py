from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.permissions import ensure_not_cashier
from app.db.session import get_session
from app.models.user import User, UserRole
from app.repositories.sale_repository import (
    get_sale,
    list_sales,
    update_sale_delivery_status,
    update_sale_payment_status,
)
from app.schemas.sale import (
    PaymentStatusUpdate,
    SaleCreate,
    SaleRead,
    SaleReturnCreate,
    WebOrdersRead,
)
from app.repositories.store_repository import get_store
from app.schemas.whatsapp import DeliveryStatusUpdate, WhatsAppOrderRead, WhatsAppOrderItem
from app.services.order_notification_service import notify_customer_status
from app.services.sale_service import create_sale, return_sale_items
from app.services.storefront_service import (
    WEB_ORDER_SOURCE,
    apply_payment_status,
    release_expired_unpaid_orders,
)

router = APIRouter()


@router.get("", response_model=list[SaleRead])
async def read_sales(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """List sales for the current store, most recent first."""
    # No scheduler runs in this deployment, so the stock held by web orders
    # nobody ever paid for is swept here, where the shopkeeper looks anyway.
    await release_expired_unpaid_orders(session, current_user.store_id)
    return await list_sales(session, current_user.store_id, limit=limit, offset=offset)


@router.post("", response_model=SaleRead, status_code=status.HTTP_201_CREATED)
async def create_sale_endpoint(
    sale_in: SaleCreate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Create a sale and automatically reduce inventory."""
    return await create_sale(session, current_user.store_id, sale_in, current_user.id)


@router.get("/web", response_model=WebOrdersRead)
async def read_web_orders(
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Web orders plus the counts the admin app badges on.

    Separate from `GET /sales` because the admin polls this every half minute:
    fetching 200 rows of mixed POS and web sales and filtering them in the
    browser wasted the bandwidth and, worse, let web orders fall off the end of
    the window on a busy counter day.

    The expiry sweep runs here too. There is no scheduler, so before this
    endpoint existed the stock held by abandoned orders was only ever returned
    when a human opened the Web Orders tab.
    """
    await release_expired_unpaid_orders(session, current_user.store_id)
    orders = await list_sales(
        session, current_user.store_id, limit=limit, order_source=WEB_ORDER_SOURCE
    )

    # "Needs attention" means someone has to do something now: the money is in
    # (or is owed at the door) and the goods have not gone out. An order still
    # waiting for payment is deliberately excluded - there is nothing to do but
    # wait, and badging it would train the shop to ignore the badge.
    needs_attention = [
        o
        for o in orders
        if o.delivery_status not in ("delivered", "cancelled")
        and (o.payment_status in ("paid", "claimed") or o.payment_method == "cod")
    ]

    return {
        "orders": orders,
        "needs_attention": len(needs_attention),
        # Drives the "new order" chime: the client remembers the highest id it
        # has already seen, so a chime fires once per order and not on a reload.
        "latest_order_id": max((o.id for o in orders), default=0),
        "alerts_failed": sum(1 for o in orders if o.alert_error),
    }


@router.get("/whatsapp-orders", response_model=list[SaleRead])
async def list_whatsapp_orders(
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """List WhatsApp orders for the current store."""
    return await list_sales(session, current_user.store_id, limit=limit, order_source="whatsapp")


@router.get("/{sale_id}", response_model=SaleRead)
async def read_sale(
    sale_id: int,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Get a single sale with its line items."""
    sale = await get_sale(session, current_user.store_id, sale_id)
    if sale is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sale not found")
    return sale


@router.patch("/{sale_id}/delivery-status", response_model=SaleRead)
async def update_delivery_status(
    sale_id: int,
    data: DeliveryStatusUpdate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Update delivery status of a sale (all roles can update).

    This is also where the customer finds out. The shop taps a button here and
    the person waiting for the delivery gets a WhatsApp message and a freshly
    stamped timeline on their order page — which is the whole point of the
    stages existing.
    """
    sale, changed = await update_sale_delivery_status(
        session, current_user.store_id, sale_id, data.delivery_status, current_user.id,
    )
    if sale is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sale not found")
    await session.commit()
    await session.refresh(sale)

    # Only on a real change: a repeated tap must not message the customer
    # twice. Best-effort and after the commit, so a messaging problem can never
    # roll back a status the shop has already acted on.
    if changed:
        store = await get_store(session, current_user.store_id)
        if store is not None:
            await notify_customer_status(session, store, sale)
            await session.commit()
    return sale


@router.patch("/{sale_id}/payment-status", response_model=SaleRead)
async def update_payment_status(
    sale_id: int,
    data: PaymentStatusUpdate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Update payment status (e.g. mark a manual-UPI web order paid).

    Declaring money received is a financial decision, so it is closed to
    cashiers like the other owner/manager actions.
    """
    ensure_not_cashier(current_user)
    sale = await update_sale_payment_status(
        session, current_user.store_id, sale_id, data.payment_status, current_user.id,
    )
    if sale is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sale not found")

    # Stamping paid_at and returning held stock live in the service, so the
    # gateway webhook applies exactly the same rules this endpoint does.
    await apply_payment_status(session, sale, data.payment_status)

    await session.commit()
    await session.refresh(sale)
    return sale


@router.post("/{sale_id}/return", response_model=SaleRead)
async def return_sale_items_endpoint(
    sale_id: int,
    return_in: SaleReturnCreate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Process a return for items in a sale."""
    _ensure_can_bill(current_user)
    sale = await get_sale(session, current_user.store_id, sale_id)
    if sale is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sale not found")
    return await return_sale_items(
        session,
        current_user.store_id,
        sale,
        return_in,
        current_user.id,
    )


def _ensure_can_bill(user: User) -> None:
    _ = user  # All roles including cashier can bill, but not return
