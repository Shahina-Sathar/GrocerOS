"""Meta Catalog API client.

Thin client for interacting with Meta Commerce Manager product catalogs via
the Graph API. This is the ONLY place that talks to Meta's catalog endpoints.

No SQLAlchemy models are used here — callers pass plain dictionaries.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# Meta Graph API base. We use a configurable version constant here.
GRAPH_API_BASE = "https://graph.facebook.com/v21.0"


class MetaCatalogError(Exception):
    """Raised for Meta Catalog API failures (non-2xx responses)."""


class MetaCatalogClient:
    """Client for Meta Commerce product catalog operations."""

    def __init__(
        self,
        access_token: str,
        catalog_id: str,
        base_url: str = GRAPH_API_BASE,
        timeout: float = 15.0,
    ) -> None:
        self.access_token = access_token
        self.catalog_id = catalog_id
        self.base_url = base_url
        self.timeout = timeout

    # ── Product item operations ────────────────────────────────────────────────

    async def create_item(self, data: dict[str, Any]) -> dict[str, Any]:
        """Create a single product item in the catalog.

        `data` should contain the product fields keyed by Meta's expected names
        (e.g. `retailer_id`, `name`, `description`, `price`, `currency`,
        `availability`, `condition`, `link`, `image_url`, `brand`).
        """
        url = f"{self.base_url}/{self.catalog_id}/products"
        body = {"access_token": self.access_token, **data}
        return await self._post(url, body)

    async def update_item(self, retailer_id: str, data: dict[str, Any]) -> dict[str, Any]:
        """Update an existing product item identified by its retailer_id.

        Meta's /products edge behaves as an upsert keyed on retailer_id.
        """
        url = f"{self.base_url}/{self.catalog_id}/products"
        body = {"access_token": self.access_token, "retailer_id": retailer_id, **data}
        return await self._post(url, body)

    async def delete_item(self, retailer_id: str) -> dict[str, Any]:
        """Delete a product item from the catalog by retailer_id (via Batch API)."""
        url = f"{self.base_url}/{self.catalog_id}/items_batch"
        body = {
            "access_token": self.access_token,
            "item_type": "PRODUCT_ITEM",
            "requests": json.dumps(
                [{"method": "DELETE", "data": {"id": retailer_id}}]
            ),
        }
        return await self._post(url, body)

    # ── Batch operations ───────────────────────────────────────────────────────

    async def batch_update(
        self,
        updates: list[dict[str, Any]],
        item_type: str = "PRODUCT_ITEM",
    ) -> dict[str, Any]:
        """Update multiple product items in a single request via the Batch API.

        `updates` is a list of request objects, each shaped like:
        {
            "method": "UPDATE",
            "data": { "id": "<retailer_id>", "quantity_to_sell_on_facebook": 95, "availability": "in stock" }
        }
        Note: the Batch API identifies items via `id` inside `data` (the
        retailer_id), NOT a top-level `retailer_id` key.
        """
        url = f"{self.base_url}/{self.catalog_id}/items_batch"
        body = {
            "access_token": self.access_token,
            "item_type": item_type,
            "requests": json.dumps(updates),
        }
        return await self._post(url, body)

    async def batch_create(self, items: list[dict[str, Any]]) -> dict[str, Any]:
        """Create multiple product items in one request."""
        requests = [
            {"method": "CREATE", "data": item}
            for item in items
        ]
        return await self.batch_update(requests)

    # ── Feed operations ────────────────────────────────────────────────────────

    async def create_feed(
        self,
        name: str,
        schedule_url: str,
        interval: str = "DAILY",
        update_only: bool = True,
    ) -> dict[str, Any]:
        """Create a scheduled product feed that Meta fetches from `schedule_url`."""
        url = f"{self.base_url}/{self.catalog_id}/product_feeds"
        body = {
            "access_token": self.access_token,
            "name": name,
            "update_only": update_only,
            "schedule": json.dumps(
                {"interval": interval, "url": schedule_url}
            ),
        }
        return await self._post(url, body)

    # ── Product sets (native-catalog collections) ──────────────────────────────

    async def list_product_sets(self) -> list[dict[str, Any]]:
        """List product sets in the catalog.

        Returns a list of nodes like ``{"id": "...", "name": "..."}``.
        Product sets power the category groupings shown in the native WhatsApp
        storefront ("View catalog" → collections).
        """
        url = f"{self.base_url}/{self.catalog_id}/product_sets"
        params = {
            "access_token": self.access_token,
            "fields": "id,name,product_count",
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(url, params=params)
            if not resp.is_success:
                raise MetaCatalogError(f"GET product_sets failed: {resp.status_code} {resp.text}")
            return resp.json().get("data", [])

    async def create_product_set(self, name: str, filters: dict[str, Any]) -> dict[str, Any]:
        """Create a product set with a filter rule.

        ``filters`` is a rule dict, e.g. ``{"category": {"eq": "Dairy Products"}}``
        to auto-group products whose ``category`` field matches. Meta keys on the
        filter (not the name), so re-creating an identical filter returns the
        existing set id instead of a duplicate.
        """
        url = f"{self.base_url}/{self.catalog_id}/product_sets"
        body = {
            "access_token": self.access_token,
            "name": name,
            "filter": json.dumps(filters),
        }
        return await self._post(url, body)

    async def delete_product_set(self, product_set_id: str) -> dict[str, Any]:
        """Delete a product set by its id (used to prune stale categories)."""
        url = f"{self.base_url}/{product_set_id}"
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.request(
                "DELETE", url, data={"access_token": self.access_token}
            )
            if not resp.is_success:
                raise MetaCatalogError(f"DELETE product_set failed: {resp.status_code} {resp.text}")
            try:
                return resp.json()
            except Exception:
                return {"success": True}

    # ── Catalog metadata ───────────────────────────────────────────────────────

    async def get_catalog(self) -> dict[str, Any]:
        """Fetch catalog details (name, vertical, etc.)."""
        url = f"{self.base_url}/{self.catalog_id}"
        params = {
            "access_token": self.access_token,
            "fields": "name,vertical,product_count",
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(url, params=params)
            if not resp.is_success:
                raise MetaCatalogError(f"GET catalog failed: {resp.status_code} {resp.text}")
            return resp.json()

    # ── Internal HTTP helpers ──────────────────────────────────────────────────

    async def _post(self, url: str, body: dict[str, Any]) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(url, data=body)
            return self._handle(resp)

    async def _delete(self, url: str, body: dict[str, Any]) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.request("DELETE", url, data=body)
            return self._handle(resp)

    def _handle(self, resp: httpx.Response) -> dict[str, Any]:
        if not resp.is_success:
            logger.error(
                "Meta Catalog API error %s: %s",
                resp.status_code,
                resp.text,
            )
            raise MetaCatalogError(f"Meta Catalog API error {resp.status_code}: {resp.text}")
        try:
            return resp.json()
        except Exception:
            return {"status": "ok"}
