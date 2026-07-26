from fastapi import APIRouter

from app.analytics.api import router as analytics_router
from app.api.v1 import auth, categories, inventory, products, purchases, sales, suppliers, units

router = APIRouter()
router.include_router(auth.router, prefix="/auth", tags=["auth"])
router.include_router(categories.router, prefix="/categories", tags=["categories"])
router.include_router(inventory.router, prefix="/inventory", tags=["inventory"])
router.include_router(products.router, prefix="/products", tags=["products"])
router.include_router(purchases.router, prefix="/purchases", tags=["purchases"])
router.include_router(sales.router, prefix="/sales", tags=["sales"])
router.include_router(suppliers.router, prefix="/suppliers", tags=["suppliers"])
router.include_router(units.router, prefix="/units", tags=["units"])
router.include_router(analytics_router, prefix="/analytics", tags=["analytics"])
