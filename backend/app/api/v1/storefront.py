"""Public storefront API — no JWT auth.

Keyed by ``Store.slug`` so the same endpoints serve every tenant. Cart
mutations and checkout are guarded by the unguessable ``X-Cart-Token`` header.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.models.store import Store
from app.schemas.storefront import (
    CartCreate,
    CartItemInput,
    CartItemUpdate,
    CartRead,
    CheckoutIn,
    OrderRead,
    PaymentClaimIn,
    StorefrontCategory,
    StorefrontProduct,
    StorefrontStore,
)
from app.services import storefront_service

router = APIRouter()


async def _require_store(session: AsyncSession, slug: str) -> Store:
    return await storefront_service.require_store(session, slug)


@router.get("/{slug}", response_model=StorefrontStore)
async def get_storefront(
    slug: str,
    session: AsyncSession = Depends(get_session),
) -> dict:
    store = await _require_store(session, slug)
    return await storefront_service.get_storefront(session, store)


@router.get("/{slug}/categories", response_model=list[StorefrontCategory])
async def get_categories(
    slug: str,
    session: AsyncSession = Depends(get_session),
) -> list:
    store = await _require_store(session, slug)
    return await storefront_service.list_categories(session, store.id)


@router.get("/{slug}/products", response_model=list[StorefrontProduct])
async def get_products(
    slug: str,
    category_id: int | None = Query(default=None),
    search: str | None = Query(default=None, min_length=1),
    variant_group: str | None = Query(default=None, min_length=1, max_length=80),
    session: AsyncSession = Depends(get_session),
) -> list:
    store = await _require_store(session, slug)
    products = await storefront_service.list_products(
        session, store.id, category_id=category_id, search=search, variant_group=variant_group
    )
    return [storefront_service.to_product_dict(p) for p in products]


@router.get("/{slug}/products/{product_id}", response_model=StorefrontProduct)
async def get_product(
    slug: str,
    product_id: int,
    session: AsyncSession = Depends(get_session),
) -> dict:
    store = await _require_store(session, slug)
    product = await storefront_service.get_product_for_store(session, store.id, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return storefront_service.to_product_dict(product)


@router.post("/{slug}/cart", response_model=CartRead)
async def create_or_get_cart(
    slug: str,
    data: CartCreate,
    session: AsyncSession = Depends(get_session),
) -> dict:
    store = await _require_store(session, slug)
    cart = await storefront_service.get_or_create_cart(session, store.id, data.phone)
    await session.commit()
    return await storefront_service.cart_to_read(session, cart)


@router.get("/{slug}/cart", response_model=CartRead)
async def get_cart(
    slug: str,
    x_cart_token: str = Header(default=""),
    session: AsyncSession = Depends(get_session),
) -> dict:
    store = await _require_store(session, slug)
    cart = await storefront_service.get_cart_by_token(session, store.id, x_cart_token)
    if cart is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart not found")
    return await storefront_service.cart_to_read(session, cart)


@router.post("/{slug}/cart/items", response_model=CartRead)
async def add_cart_item(
    slug: str,
    data: CartItemInput,
    x_cart_token: str = Header(default=""),
    session: AsyncSession = Depends(get_session),
) -> dict:
    store = await _require_store(session, slug)
    cart = await storefront_service.get_cart_by_token(session, store.id, x_cart_token)
    if cart is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart not found")
    await storefront_service.add_cart_item(session, store.id, cart, data.product_id, data.quantity)
    await session.commit()
    return await storefront_service.cart_to_read(session, cart)


@router.patch("/{slug}/cart/items/{item_id}", response_model=CartRead)
async def update_cart_item(
    slug: str,
    item_id: int,
    data: CartItemUpdate,
    x_cart_token: str = Header(default=""),
    session: AsyncSession = Depends(get_session),
) -> dict:
    store = await _require_store(session, slug)
    cart = await storefront_service.get_cart_by_token(session, store.id, x_cart_token)
    if cart is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart not found")
    await storefront_service.update_cart_item(session, store.id, cart, item_id, data.quantity)
    await session.commit()
    return await storefront_service.cart_to_read(session, cart)


@router.delete("/{slug}/cart/items/{item_id}", response_model=CartRead)
async def remove_cart_item(
    slug: str,
    item_id: int,
    x_cart_token: str = Header(default=""),
    session: AsyncSession = Depends(get_session),
) -> dict:
    store = await _require_store(session, slug)
    cart = await storefront_service.get_cart_by_token(session, store.id, x_cart_token)
    if cart is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart not found")
    await storefront_service.remove_cart_item(session, cart, item_id)
    await session.commit()
    return await storefront_service.cart_to_read(session, cart)


@router.post("/{slug}/checkout", response_model=OrderRead)
async def checkout(
    slug: str,
    data: CheckoutIn,
    x_cart_token: str = Header(default=""),
    session: AsyncSession = Depends(get_session),
) -> dict:
    store = await _require_store(session, slug)
    return await storefront_service.checkout(session, store, x_cart_token, data)


@router.get("/{slug}/orders/{order_key}", response_model=OrderRead)
async def get_order(
    slug: str,
    order_key: str,
    token: str = Query(default=""),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """One order, by its customer-facing reference.

    A string rather than an int because the reference replaced the sale id in
    everything the customer sees. Old numeric links still resolve - see
    `order_key_matches` - so a tracking link already sent keeps working.
    """
    store = await _require_store(session, slug)
    sale = await storefront_service.get_sale_by_cart_token(session, store.id, token)
    if sale is None or not storefront_service.order_key_matches(sale, order_key):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return storefront_service.sale_to_order_payload(store, sale)


@router.post("/{slug}/orders/{order_key}/claim-payment", response_model=OrderRead)
async def claim_payment(
    slug: str,
    order_key: str,
    data: PaymentClaimIn,
    token: str = Query(default=""),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """The shopper reporting that they have paid, with their UPI reference.

    Authorised by the same unguessable cart token as `get_order`. This only
    records the claim and alerts the shop — it never marks the order paid.
    """
    store = await _require_store(session, slug)
    sale = await storefront_service.get_sale_by_cart_token(session, store.id, token)
    if sale is None or not storefront_service.order_key_matches(sale, order_key):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return await storefront_service.claim_payment(session, store, sale, data.reference)