"""Tests for analytics and delivery tracking modules."""

from decimal import Decimal


class TestAnalyticsModule:
    """Verify analytics module structure imports correctly."""

    def test_analytics_package_imports(self):
        from app.analytics import schemas, repository, predictions, service, api
        assert schemas is not None
        assert repository is not None
        assert predictions is not None
        assert service is not None
        assert api is not None

    def test_analytics_schemas_defined(self):
        from app.analytics.schemas import (
            AnalyticsConfig,
            CategoryBreakdown,
            DemandForecast,
            LowStockAlert,
            OverviewMetrics,
            ProductAffinity,
            ProfitabilityMetrics,
            ReorderSuggestion,
            SalesTrendPoint,
            SeasonalTrends,
            StockOutPrediction,
            TopProductItem,
        )
        assert OverviewMetrics.model_fields.get("total_revenue") is not None
        assert SalesTrendPoint.model_fields.get("date") is not None
        assert TopProductItem.model_fields.get("product_name") is not None
        assert LowStockAlert.model_fields.get("product_name") is not None
        assert ProfitabilityMetrics.model_fields.get("total_profit") is not None
        assert CategoryBreakdown.model_fields.get("category_name") is not None
        assert DemandForecast.model_fields.get("product_name") is not None
        assert StockOutPrediction.model_fields.get("risk_level") is not None
        assert ReorderSuggestion.model_fields.get("economic_order_qty") is not None
        assert SeasonalTrends.model_fields.get("peak_month") is not None
        assert ProductAffinity.model_fields.get("total_transactions") is not None
        assert AnalyticsConfig.model_fields.get("free_delivery_min") is not None

    def test_analytics_service_class(self):
        from app.analytics.service import AnalyticsService
        assert hasattr(AnalyticsService, "get_overview")
        assert hasattr(AnalyticsService, "get_sales_trend")
        assert hasattr(AnalyticsService, "get_top_products")
        assert hasattr(AnalyticsService, "get_low_stock_alerts")
        assert hasattr(AnalyticsService, "get_profitability")
        assert hasattr(AnalyticsService, "get_category_breakdown")
        assert hasattr(AnalyticsService, "get_demand_forecast")
        assert hasattr(AnalyticsService, "get_stockout_predictions")
        assert hasattr(AnalyticsService, "get_reorder_suggestions")
        assert hasattr(AnalyticsService, "get_seasonal_trends")
        assert hasattr(AnalyticsService, "get_product_affinity")
        assert hasattr(AnalyticsService, "get_config")

    def test_analytics_api_router(self):
        from app.analytics.api import router
        paths = [r.path for r in router.routes]
        assert "/overview" in paths
        assert "/sales-trend" in paths
        assert "/top-products" in paths
        assert "/low-stock" in paths
        assert "/profitability" in paths
        assert "/categories" in paths
        assert "/demand-forecast" in paths
        assert "/stockout-predictions" in paths
        assert "/reorder-suggestions" in paths
        assert "/seasonal-trends" in paths
        assert "/product-affinity" in paths
        assert "/config" in paths

    def test_analytics_router_included_in_main_app(self):
        # Verify analytics endpoints are registered in the API router
        from app.api.v1.router import router
        paths = []
        for route in router.routes:
            r = getattr(route, "original_router", None)
            if r:
                for sub in r.routes:
                    if hasattr(sub, "path"):
                        paths.append(sub.path)
        path_set = set(p for p in paths if p)
        assert "/overview" in path_set
        assert "/sales-trend" in path_set
        assert "/top-products" in path_set
        assert "/low-stock" in path_set
        assert "/demand-forecast" in path_set
        assert "/reorder-suggestions" in path_set
        assert "/product-affinity" in path_set
        assert "/config" in path_set

    def test_repository_functions_exist(self):
        from app.analytics import repository
        assert callable(getattr(repository, "get_overview", None))
        assert callable(getattr(repository, "get_sales_trend", None))
        assert callable(getattr(repository, "get_top_products", None))
        assert callable(getattr(repository, "get_low_stock_alerts", None))
        assert callable(getattr(repository, "get_profitability", None))
        assert callable(getattr(repository, "get_category_breakdown", None))
        assert callable(getattr(repository, "get_product_affinity", None))
        assert callable(getattr(repository, "get_daily_demand", None))
        assert callable(getattr(repository, "get_average_daily_demand", None))

    def test_predictions_functions_exist(self):
        from app.analytics import predictions
        assert callable(getattr(predictions, "forecast_demand", None))
        assert callable(getattr(predictions, "predict_stockouts", None))
        assert callable(getattr(predictions, "suggest_reorders", None))
        assert callable(getattr(predictions, "analyze_seasonal_trends", None))

    def test_prediction_defaults(self):
        from app.analytics.predictions import (
            DEFAULT_LEAD_TIME_DAYS,
            DEFAULT_ORDERING_COST,
            DEFAULT_CARRYING_COST_PCT,
            DEFAULT_MIN_AFFINITY,
        )
        assert DEFAULT_LEAD_TIME_DAYS == 3
        assert DEFAULT_ORDERING_COST == Decimal("50.00")
        assert DEFAULT_CARRYING_COST_PCT == Decimal("25.00")
        assert DEFAULT_MIN_AFFINITY == 1


class TestDeliveryTracking:
    """Verify delivery tracking additions to sales module."""

    def test_sale_model_has_delivery_fields(self):
        from app.models.sale import Sale
        assert hasattr(Sale, "delivery_status")
        assert hasattr(Sale, "delivery_fee")
        assert hasattr(Sale, "expected_delivery_minutes")

    def test_sale_read_schema_has_delivery_fields(self):
        from app.schemas.sale import SaleRead
        assert "delivery_status" in SaleRead.model_fields
        assert "delivery_fee" in SaleRead.model_fields
        assert "expected_delivery_minutes" in SaleRead.model_fields

    def test_delivery_constants_exist(self):
        from app.services.sale_service import FREE_DELIVERY_MIN, DELIVERY_FEE
        assert FREE_DELIVERY_MIN == Decimal("89.00")
        assert DELIVERY_FEE == Decimal("20.00")

    def test_create_sale_has_delivery_logic(self):
        from app.services.sale_service import create_sale
        import inspect
        source = inspect.getsource(create_sale)
        assert "delivery_fee" in source
        assert "FREE_DELIVERY_MIN" in source
        assert "delivery_status" in source

    def test_sale_api_router(self):
        from app.api.v1.sales import router
        paths = [r.path for r in router.routes]
        assert "" in paths
        assert "/{sale_id}" in paths
        assert "/{sale_id}/return" in paths
