"""Route-shape tests for the sales endpoints.

These exist because `GET /sales/whatsapp-orders` was unreachable in production:
it was declared after `GET /sales/{sale_id}`, so FastAPI matched the
parameterised route first and tried to read "whatsapp-orders" as an integer.
The same trap was waiting for `/sales/web`, which the admin app polls.

A 401 here means the route resolved and auth ran. A 422 means the path was
swallowed by `/{sale_id}` again.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.mark.parametrize("path", ["/api/v1/sales/web", "/api/v1/sales/whatsapp-orders"])
def test_literal_routes_are_not_shadowed_by_sale_id(client, path):
    response = client.get(path)
    assert response.status_code != 422, (
        f"{path} is being matched by /sales/{{sale_id}} - move it above that route"
    )
    assert response.status_code == 401


def test_sale_id_route_still_works_for_a_number(client):
    # The fix must not break the parameterised route it was shadowing us from.
    assert client.get("/api/v1/sales/42").status_code == 401


def test_web_orders_requires_auth(client):
    # It carries customer names, phone numbers and delivery addresses.
    assert client.get("/api/v1/sales/web").status_code == 401
