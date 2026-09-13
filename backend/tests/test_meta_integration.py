"""Unit tests for the Meta Commerce integration.

These tests use mocks and do NOT make any real Meta API calls.
"""

from __future__ import annotations

import asyncio
import json
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.integrations.meta.catalog import (
    availability,
    map_inventory_update,
    map_product_to_meta,
    price_in_paise,
)
from app.integrations.meta.client import MetaCatalogClient, MetaCatalogError
from app.integrations.meta.schemas import MetaOrder, MetaOrderMessage, MetaProductItem


# ── Fixtures ──────────────────────────────────────────────────────────────────


def make_product(pid=1, name="Rice (Matta)", price="65.00", retailer_id=None, active=True):
    product = MagicMock()
    product.id = pid
    product.name = name
    product.selling_price = Decimal(price)
    product.whatsapp_retailer_id = retailer_id
    product.synced_to_whatsapp = bool(retailer_id)
    product.is_active = active
    product.clearance_description = None
    product.clearance_image_url = None
    product.category = MagicMock()
    product.category.name = "Grains"
    return product


def make_inventory(stock="100"):
    inv = MagicMock()
    inv.current_stock = Decimal(stock)
    return inv


def make_store(name="Demo Supermarket", storefront_url="https://store.example.com"):
    store = MagicMock()
    store.name = name
    store.storefront_url = storefront_url
    return store


# ── Product mapping tests ─────────────────────────────────────────────────────


def test_availability_in_stock():
    assert availability(Decimal("10")) == "in stock"
    assert availability(Decimal("1")) == "in stock"


def test_availability_out_of_stock():
    assert availability(Decimal("0")) == "out of stock"
    assert availability(Decimal("-5")) == "out of stock"


def test_price_in_paise():
    assert price_in_paise(Decimal("65.00")) == 6500
    assert price_in_paise(Decimal("42.50")) == 4250
    assert price_in_paise(Decimal("5")) == 500


def test_map_product_to_meta_fields():
    product = make_product(pid=4, name="Rice (Matta)", price="65.00", retailer_id="PROD-4")
    inventory = make_inventory("100")
    store = make_store()
    payload = map_product_to_meta(product, inventory, store)

    assert payload["retailer_id"] == "PROD-4"
    assert payload["name"] == "Rice (Matta)"
    assert payload["availability"] == "in stock"
    assert payload["condition"] == "new"
    assert payload["price"] == 6500
    assert payload["currency"] == "INR"
    assert payload["brand"] == "Demo Supermarket"
    assert payload["category"] == "Grains"
    assert payload["quantity_to_sell_on_facebook"] == 100
    assert payload["link"] == "https://store.example.com/products/4"
    assert "image_url" in payload


def test_map_product_to_meta_generates_retailer_id():
    product = make_product(pid=9, retailer_id=None)
    inventory = make_inventory("40")
    store = make_store()
    payload = map_product_to_meta(product, inventory, store)
    assert payload["retailer_id"] == "PROD-9"


def test_map_product_to_meta_omits_link_without_storefront():
    product = make_product(pid=4, name="Rice", price="65.00", retailer_id="PROD-4")
    inventory = make_inventory("100")
    store = make_store(storefront_url=None)
    payload = map_product_to_meta(product, inventory, store)
    assert "link" not in payload


def test_map_product_to_meta_out_of_stock():
    product = make_product(pid=1, retailer_id="PROD-1")
    inventory = make_inventory("0")
    store = make_store()
    payload = map_product_to_meta(product, inventory, store)
    assert payload["availability"] == "out of stock"
    assert payload["quantity_to_sell_on_facebook"] == 0


def test_map_inventory_update():
    product = make_product(pid=1, retailer_id="PROD-1")
    inventory = make_inventory("95")
    update = map_inventory_update(product, inventory)
    assert update["method"] == "UPDATE"
    assert update["data"]["id"] == "PROD-1"
    assert update["data"]["quantity_to_sell_on_facebook"] == 95
    assert update["data"]["availability"] == "in stock"


# ── Order schemas tests ───────────────────────────────────────────────────────


def test_meta_order_message_parsing():
    payload = {
        "from": "919947329927",
        "id": "wamid.test123",
        "timestamp": "1750096325",
        "type": "order",
        "order": {
            "catalog_id": "2056406215238982",
            "text": "Please deliver",
            "product_items": [
                {"product_retailer_id": "PROD-4", "quantity": 2, "item_price": 6500, "currency": "INR"},
            ],
        },
    }
    message = MetaOrderMessage.model_validate(payload)
    assert message.from_ == "919947329927"
    assert message.id == "wamid.test123"
    assert message.order is not None
    assert message.order.catalog_id == "2056406215238982"
    assert message.order.text == "Please deliver"
    assert len(message.order.product_items) == 1
    assert message.order.product_items[0].product_retailer_id == "PROD-4"
    assert message.order.product_items[0].quantity == 2


# ── Client tests (mocked HTTP) ────────────────────────────────────────────────


def test_meta_catalog_client_create_item_success():
    client = MetaCatalogClient(access_token="tok", catalog_id="2056406215238982")
    with patch.object(client, "_post", new=AsyncMock(return_value={"id": "123"})) as mock_post:
        result = asyncio.run(client.create_item({"name": "Test", "price": 100}))
        assert result == {"id": "123"}
        mock_post.assert_called_once()


def test_meta_catalog_client_handle_error():
    client = MetaCatalogClient(access_token="tok", catalog_id="2056406215238982")
    resp = MagicMock()
    resp.is_success = False
    resp.status_code = 400
    resp.text = '{"error":{"message":"bad"}}'
    with pytest.raises(MetaCatalogError):
        client._handle(resp)


def test_meta_catalog_client_create_product_set():
    client = MetaCatalogClient(access_token="tok", catalog_id="2056406215238982")
    with patch.object(client, "_post", new=AsyncMock(return_value={"id": "set-1"})) as mock_post:
        result = asyncio.run(
            client.create_product_set("Dairy Products", {"category": {"eq": "Dairy Products"}})
        )
        assert result == {"id": "set-1"}
        # filter must be JSON-encoded and carried in the form body.
        call = mock_post.call_args
        assert call.args[0].endswith("/product_sets")
        assert json.loads(call.args[1]["filter"]) == {"category": {"eq": "Dairy Products"}}
        assert call.args[1]["name"] == "Dairy Products"


# ── Order processing tests (mocked session) ──────────────────────────────────


@pytest.mark.asyncio
async def test_process_meta_order_catalog_mismatch():
    from app.integrations.meta.whatsapp import process_meta_order

    session = AsyncMock()
    # config with a different catalog_id
    config = MagicMock()
    config.catalog_id = "other_catalog"
    config_result = MagicMock()  # regular mock so scalar_one_or_none is not a coroutine
    config_result.scalar_one_or_none.return_value = config
    session.execute.return_value = config_result

    payload = {
        "from": "919947329927",
        "id": "wamid.test",
        "type": "order",
        "order": {"catalog_id": "2056406215238982", "product_items": []},
    }
    result = await process_meta_order(session, 12, payload)
    assert result["success"] is False
    assert "Catalog ID mismatch" in result["error"]


@pytest.mark.asyncio
async def test_process_meta_order_invalid_message():
    from app.integrations.meta.whatsapp import process_meta_order

    session = AsyncMock()
    result = await process_meta_order(session, 12, {"from": "x"})
    assert result["success"] is False
