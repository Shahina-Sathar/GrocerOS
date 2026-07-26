import pytest


class TestProductStockAdjustmentIntegration:

    def test_app_import(self):
        import app
        assert app is not None

    def test_main_app(self):
        from app.main import app as fastapi_app
        assert fastapi_app is not None
        assert fastapi_app.title == "GrocerOS"

    def test_api_router_contains_adjust_stock_endpoint(self):
        from app.api.v1.products import router
        paths = [r.path for r in router.routes]
        # router is mounted under /api/v1/products, so paths are relative
        assert "/{product_id}/adjust-stock" in paths

    def test_adjust_product_stock_service_exists(self):
        from app.services.product_service import adjust_product_stock
        assert callable(adjust_product_stock)

    def test_stock_adjustment_schema_defined(self):
        from app.schemas.product import StockAdjustment
        fields = StockAdjustment.model_fields
        assert "quantity_change" in fields
        assert "reason" in fields

    def test_product_has_inventory_relationship(self):
        from app.models.product import Product
        assert hasattr(Product, "inventory")
        assert hasattr(Product, "inventory_transactions")

    def test_inventory_has_relationships(self):
        from app.models.inventory import Inventory
        assert hasattr(Inventory, "product")
        assert hasattr(Inventory, "store")

    def test_transaction_model_has_relationships(self):
        from app.models.inventory_transaction import InventoryTransaction
        assert hasattr(InventoryTransaction, "product")
        assert hasattr(InventoryTransaction, "store")
        assert hasattr(InventoryTransaction, "created_by")

    def test_stock_movement_functions_exist(self):
        from app.services.stock_service import record_stock_movement, record_stock_adjustment
        assert callable(record_stock_movement)
        assert callable(record_stock_adjustment)

    def test_health_endpoint(self):
        from fastapi.testclient import TestClient
        from app.main import app
        client = TestClient(app)
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
