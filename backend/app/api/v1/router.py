from fastapi import APIRouter

from app.analytics.api import router as analytics_router
from app.api.v1 import auth, categories, clearance, inventory, meta, money, payment_config, payments, products, purchases, sales, store, storefront, suppliers, units, users, whatsapp, whatsapp_config

router = APIRouter()
router.include_router(auth.router, prefix="/auth", tags=["auth"])
router.include_router(categories.router, prefix="/categories", tags=["categories"])
router.include_router(clearance.router, prefix="/clearance", tags=["clearance"])
router.include_router(inventory.router, prefix="/inventory", tags=["inventory"])
router.include_router(products.router, prefix="/products", tags=["products"])
router.include_router(purchases.router, prefix="/purchases", tags=["purchases"])
router.include_router(sales.router, prefix="/sales", tags=["sales"])
router.include_router(suppliers.router, prefix="/suppliers", tags=["suppliers"])
router.include_router(store.router, prefix="/store", tags=["store"])
router.include_router(storefront.router, prefix="/storefront", tags=["storefront"])
router.include_router(units.router, prefix="/units", tags=["units"])
router.include_router(users.router, prefix="/users", tags=["users"])
router.include_router(money.router, prefix="/money", tags=["money"])
router.include_router(payments.router, prefix="/payments", tags=["payments"])
router.include_router(payment_config.router, prefix="/payment-config", tags=["payment-config"])
router.include_router(whatsapp.router, prefix="/whatsapp", tags=["whatsapp"])
router.include_router(whatsapp_config.router, prefix="/whatsapp-config", tags=["whatsapp-config"])
router.include_router(meta.router, prefix="/meta", tags=["meta"])
router.include_router(analytics_router, prefix="/analytics", tags=["analytics"])
