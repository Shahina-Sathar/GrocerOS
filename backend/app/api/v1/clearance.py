"""API endpoints for clearance management."""

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.permissions import ensure_can_manage_clearance
from app.db.session import get_session
from app.models.user import User
from app.repositories.product_repository import get_product
from app.schemas.clearance import ClearanceMark, ClearanceStatus, ClearanceImageUpload
from app.schemas.product import ProductRead
from app.services.gcs_storage_service import GCSStorageService

router = APIRouter()


@router.post("/products/{product_id}/mark-clearance", response_model=ClearanceStatus)
async def mark_product_clearance(
    product_id: int,
    data: ClearanceMark,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Mark a product as clearance with a fixed price or discount percentage."""
    _ensure_can_manage_clearance(current_user)

    product = await get_product(session, current_user.store_id, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    effective_price = data.clearance_price
    if effective_price is None and data.clearance_discount_percent is not None:
        discount = product.selling_price * data.clearance_discount_percent / 100
        effective_price = (product.selling_price - discount).quantize(
            __import__("decimal").Decimal("0.01")
        )

    if effective_price is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either clearance_price or clearance_discount_percent is required",
        )

    product.is_clearance = True
    product.clearance_price = effective_price
    product.clearance_discount_percent = data.clearance_discount_percent
    product.clearance_description = data.clearance_description
    product.synced_to_whatsapp = False

    await session.commit()
    await session.refresh(product)

    return ClearanceStatus(
        product_id=product.id,
        is_clearance=True,
        clearance_price=product.clearance_price,
        clearance_discount_percent=product.clearance_discount_percent,
        clearance_image_url=product.clearance_image_url,
        clearance_description=product.clearance_description,
        synced_to_whatsapp=False,
    )


@router.post("/products/{product_id}/remove-clearance", response_model=ProductRead)
async def remove_product_clearance(
    product_id: int,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Remove a product from clearance."""
    _ensure_can_manage_clearance(current_user)

    product = await get_product(session, current_user.store_id, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    product.is_clearance = False
    product.clearance_price = None
    product.clearance_discount_percent = None
    product.clearance_description = None
    product.synced_to_whatsapp = False

    await session.commit()
    await session.refresh(product)
    return product


@router.post("/products/{product_id}/upload-clearance-image", response_model=ClearanceImageUpload)
async def upload_clearance_image(
    product_id: int,
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Upload a clearance image for a product."""
    _ensure_can_manage_clearance(current_user)

    product = await get_product(session, current_user.store_id, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    svc = GCSStorageService()
    try:
        image_url = await svc.upload_product_image(file, product_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to upload image. Check GCS configuration.",
        )

    # Delete old image if exists
    if product.clearance_image_url:
        try:
            await svc.delete_product_image(product.clearance_image_url)
        except Exception:
            pass  # Non-critical

    product.clearance_image_url = image_url
    await session.commit()
    await session.refresh(product)

    return ClearanceImageUpload(image_url=image_url)


@router.get("/clearance/products", response_model=list[ProductRead])
async def list_clearance_products(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """List all products currently marked as clearance."""
    from app.repositories.product_repository import list_products

    all_products = await list_products(session, current_user.store_id, include_inactive=False)
    return [p for p in all_products if p.is_clearance]
