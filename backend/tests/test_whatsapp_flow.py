"""Unit tests for the WhatsApp storefront-link greeting flow.

These tests use mocks and do NOT make any real WhatsApp/Meta API calls.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.whatsapp_api_service import WhatsAppAPIService
from app.services.whatsapp_flow_service import build_storefront_link, process_message

# ── build_storefront_link ─────────────────────────────────────────────────────


def test_build_storefront_link_appends_phone():
    assert (
        build_storefront_link("https://store.example.com", "919947329927")
        == "https://store.example.com/?phone=919947329927"
    )


def test_build_storefront_link_handles_trailing_slash():
    assert (
        build_storefront_link("https://store.example.com/", "919947329927")
        == "https://store.example.com/?phone=919947329927"
    )


def test_build_storefront_link_preserves_path():
    assert (
        build_storefront_link("https://store.example.com/shop", "919947329927")
        == "https://store.example.com/shop?phone=919947329927"
    )


def test_build_storefront_link_preserves_existing_query():
    assert (
        build_storefront_link("https://store.example.com/?ref=wa", "919947329927")
        == "https://store.example.com/?ref=wa&phone=919947329927"
    )


# ── send_url_button payload ───────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_send_url_button_payload():
    api = WhatsAppAPIService(access_token="tok", phone_number_id="pid", mock_mode=False)
    with patch.object(api, "_send", new=AsyncMock(return_value={"message_id": "wamid.1"})) as mock_send:
        await api.send_url_button(
            to="919947329927",
            body_text="Welcome!",
            url="https://store.example.com/?phone=919947329927",
            display_text="Open our store",
        )
        payload = mock_send.call_args.args[0]
        assert payload["to"] == "919947329927"
        assert payload["type"] == "interactive"
        interactive = payload["interactive"]
        assert interactive["type"] == "cta_url"
        assert interactive["body"]["text"] == "Welcome!"
        assert interactive["action"]["name"] == "cta_url"
        assert interactive["action"]["parameters"]["display_text"] == "Open our store"
        assert (
            interactive["action"]["parameters"]["url"]
            == "https://store.example.com/?phone=919947329927"
        )


# ── process_message flow ──────────────────────────────────────────────────────


def _make_store(**overrides) -> MagicMock:
    store = MagicMock()
    store.id = 4
    store.name = "Demo Store"
    store.storefront_url = "https://store.example.com"
    store.open_hour = 8
    store.close_hour = 22
    for key, value in overrides.items():
        setattr(store, key, value)
    return store


def _make_config(**overrides) -> MagicMock:
    config = MagicMock()
    config.is_whatsapp_enabled = True
    config.access_token = "encrypted-token"
    config.phone_number_id = "pid"
    config.is_mock_mode = False
    config.catalog_id = "catalog-1"
    for key, value in overrides.items():
        setattr(config, key, value)
    return config


def _mock_deps(store: MagicMock, config: MagicMock, store_open: bool):
    session = AsyncMock()
    store_result = MagicMock()
    store_result.scalar_one_or_none.return_value = store
    session.execute.return_value = store_result

    api = AsyncMock()
    MockAPI = MagicMock(return_value=api)

    patchers = [
        patch(
            "app.services.whatsapp_flow_service.get_whatsapp_config",
            new=AsyncMock(return_value=config),
        ),
        patch("app.services.whatsapp_flow_service.decrypt_value", return_value="tok"),
        patch("app.services.whatsapp_flow_service.is_store_open", return_value=store_open),
        patch("app.services.whatsapp_flow_service.WhatsAppAPIService", MockAPI),
        patch("app.services.whatsapp_flow_service.settings.whatsapp_platform_enabled", True),
    ]
    return session, api, patchers


@pytest.mark.asyncio
async def test_process_message_sends_storefront_button_when_open():
    session, api, patchers = _mock_deps(_make_store(), _make_config(), store_open=True)
    with patchers[0], patchers[1], patchers[2], patchers[3], patchers[4]:
        await process_message(session, 4, "919947329927", "text", "hi")

    api.send_url_button.assert_awaited_once()
    kwargs = api.send_url_button.await_args.kwargs
    assert kwargs["url"] == "https://store.example.com/?phone=919947329927"
    assert kwargs["display_text"] == "Open our store"
    assert "Welcome" in kwargs["body_text"]
    api.send_catalog_message.assert_not_called()


@pytest.mark.asyncio
async def test_process_message_sends_closed_warning_with_button():
    session, api, patchers = _mock_deps(_make_store(), _make_config(), store_open=False)
    with patchers[0], patchers[1], patchers[2], patchers[3], patchers[4]:
        await process_message(session, 4, "919947329927", "text", "hi")

    api.send_url_button.assert_awaited_once()
    kwargs = api.send_url_button.await_args.kwargs
    assert "closed" in kwargs["body_text"]
    assert "next working day" in kwargs["body_text"]
    api.send_catalog_message.assert_not_called()


@pytest.mark.asyncio
async def test_process_message_falls_back_to_catalog_without_storefront():
    store = _make_store(storefront_url=None)
    session, api, patchers = _mock_deps(store, _make_config(), store_open=True)
    with patchers[0], patchers[1], patchers[2], patchers[3], patchers[4]:
        await process_message(session, 4, "919947329927", "text", "hi")

    api.send_url_button.assert_not_called()
    api.send_catalog_message.assert_awaited_once()
    kwargs = api.send_catalog_message.await_args.kwargs
    assert kwargs["catalog_id"] == "catalog-1"


@pytest.mark.asyncio
async def test_process_message_closed_text_without_storefront():
    store = _make_store(storefront_url=None)
    session, api, patchers = _mock_deps(store, _make_config(), store_open=False)
    with patchers[0], patchers[1], patchers[2], patchers[3], patchers[4]:
        await process_message(session, 4, "919947329927", "text", "hi")

    api.send_url_button.assert_not_called()
    api.send_catalog_message.assert_not_called()
    api.send_text.assert_awaited_once()

@pytest.mark.asyncio
async def test_send_template_payload():
    """The exact shape Meta expects for a template message.

    Order alerts depend on this: a malformed component array is rejected
    outright, and the rejection is what a shop experiences as silence.
    """
    api = WhatsAppAPIService(access_token="tok", phone_number_id="pid", mock_mode=False)
    with patch.object(api, "_send", new=AsyncMock(return_value={"message_id": "wamid.1"})) as mock_send:
        await api.send_template(
            "919947885883", "web_order_paid", ["54", "Rs 7.00", "Asha"], "en"
        )
        payload = mock_send.call_args.args[0]

    assert payload["to"] == "919947885883"
    assert payload["type"] == "template"
    assert payload["template"]["name"] == "web_order_paid"
    assert payload["template"]["language"] == {"code": "en"}
    body = payload["template"]["components"][0]
    assert body["type"] == "body"
    assert body["parameters"] == [
        {"type": "text", "text": "54"},
        {"type": "text", "text": "Rs 7.00"},
        {"type": "text", "text": "Asha"},
    ]


@pytest.mark.asyncio
async def test_send_template_is_mocked_out_in_mock_mode():
    # A store in mock mode must not reach Meta, template or not.
    api = WhatsAppAPIService(access_token="tok", phone_number_id="pid", mock_mode=True)
    result = await api.send_template("919947885883", "web_order_paid", ["54"])
    assert result["mock"] is True
