"""Security tests for the WhatsApp webhook.

The webhook decides which store a message belongs to from a `phone_number_id`
read out of the request body. Unauthenticated, that means anyone who learned a
store's phone_number_id could POST messages the system would then act on as if
that store's own customer had sent them — placing orders, in the worst case.

These tests pin the `X-Hub-Signature-256` HMAC check that closes it, including
the deliberate fail-open when no app secret is configured.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.api.v1.whatsapp import SIGNATURE_HEADER, signature_is_valid
from app.core.config import settings
from app.db.session import get_session
from app.main import app

WEBHOOK_URL = "/api/v1/whatsapp/webhook"
SECRET = "test-app-secret"

BODY = json.dumps(
    {"entry": [{"changes": [{"value": {"metadata": {"phone_number_id": "999"}}}]}]}
).encode()


def _sign(body: bytes, secret: str = SECRET) -> str:
    """The header Meta would send for this exact body."""
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


@pytest.fixture
def client(monkeypatch):
    """A client whose store lookup finds nothing, so a *verified* POST still 200s.

    That is all these tests need to tell the outcomes apart: 403 means the
    signature was rejected, 200 means it was accepted and tenant routing took
    over (and then found no store, which is fine).
    """
    monkeypatch.setattr(settings, "whatsapp_platform_enabled", True)
    monkeypatch.setattr(settings, "meta_app_secret", SECRET)

    async def _session():
        session = MagicMock()
        result = MagicMock()
        result.scalar_one_or_none.return_value = None
        session.execute = AsyncMock(return_value=result)
        yield session

    app.dependency_overrides[get_session] = _session
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_session, None)


# ── Through the endpoint ──────────────────────────────────────────────────────


def test_accepts_a_correctly_signed_payload(client):
    response = client.post(
        WEBHOOK_URL, content=BODY, headers={SIGNATURE_HEADER: _sign(BODY)}
    )
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_rejects_a_tampered_body(client):
    # Signature computed over BODY, but a different body is sent — the exact
    # attack the check exists to stop.
    tampered = json.dumps(
        {"entry": [{"changes": [{"value": {"metadata": {"phone_number_id": "666"}}}]}]}
    ).encode()
    response = client.post(
        WEBHOOK_URL, content=tampered, headers={SIGNATURE_HEADER: _sign(BODY)}
    )
    assert response.status_code == 403


def test_rejects_a_signature_made_with_the_wrong_secret(client):
    response = client.post(
        WEBHOOK_URL,
        content=BODY,
        headers={SIGNATURE_HEADER: _sign(BODY, "not-the-app-secret")},
    )
    assert response.status_code == 403


def test_rejects_a_missing_signature_header(client):
    response = client.post(WEBHOOK_URL, content=BODY)
    assert response.status_code == 403


@pytest.mark.parametrize(
    "header",
    [
        "",
        "deadbeef",  # no algorithm prefix
        "sha1=deadbeef",  # wrong algorithm
        "sha256=",  # empty digest
        "sha256=notbase16",
    ],
)
def test_rejects_a_malformed_signature_header(client, header):
    response = client.post(WEBHOOK_URL, content=BODY, headers={SIGNATURE_HEADER: header})
    assert response.status_code == 403


def test_rejects_invalid_json_even_when_correctly_signed(client):
    body = b"this is not json"
    response = client.post(
        WEBHOOK_URL, content=body, headers={SIGNATURE_HEADER: _sign(body)}
    )
    assert response.status_code == 400


def test_rejects_a_signed_json_array(client):
    # json.loads happily returns a list; the handler expects an object and the
    # routing code would otherwise probe it with .get().
    body = b"[]"
    response = client.post(
        WEBHOOK_URL, content=body, headers={SIGNATURE_HEADER: _sign(body)}
    )
    assert response.status_code == 400


def test_rejects_everything_when_no_app_secret_is_configured(client, monkeypatch):
    # Fail closed. Without a secret nothing can be verified, and an unverified
    # payload is a stranger claiming a customer placed an order - attributed to
    # a tenant read out of that same unverified body. A loud failure beats a
    # silent open door; 503 says "not configured", not "rejected".
    monkeypatch.setattr(settings, "meta_app_secret", "")
    response = client.post(WEBHOOK_URL, content=BODY)
    assert response.status_code == 503


def test_a_correctly_signed_payload_is_still_accepted_after_failing_closed(client):
    # The guard must not reject the real thing.
    response = client.post(
        WEBHOOK_URL, content=BODY, headers={SIGNATURE_HEADER: _sign(BODY)}
    )
    assert response.status_code == 200


def test_kill_switch_short_circuits_before_verification(client, monkeypatch):
    # Platform off: answer 200 without spending any crypto on the body.
    monkeypatch.setattr(settings, "whatsapp_platform_enabled", False)
    response = client.post(
        WEBHOOK_URL, content=BODY, headers={SIGNATURE_HEADER: "sha256=garbage"}
    )
    assert response.status_code == 200


# ── The verifier itself ───────────────────────────────────────────────────────


def test_signature_is_valid_accepts_the_real_digest():
    assert signature_is_valid(BODY, _sign(BODY), SECRET) is True


def test_signature_is_valid_is_case_sensitive_about_the_algorithm():
    # Meta sends lowercase "sha256"; anything else is not a contract we accept.
    digest = hmac.new(SECRET.encode(), BODY, hashlib.sha256).hexdigest()
    assert signature_is_valid(BODY, f"SHA256={digest}", SECRET) is False


@pytest.mark.parametrize("header", [None, "", "sha256=", "sha256=00", "garbage"])
def test_signature_is_valid_rejects_unusable_headers(header):
    assert signature_is_valid(BODY, header, SECRET) is False


def test_signature_is_valid_rejects_an_empty_secret():
    # No secret means nothing can be verified, so nothing is.
    assert signature_is_valid(BODY, _sign(BODY), "") is False


def test_signature_is_valid_is_sensitive_to_a_single_byte():
    assert signature_is_valid(BODY + b" ", _sign(BODY), SECRET) is False


def test_signature_is_valid_rejects_a_non_ascii_header_without_raising():
    # Header values decode as latin-1, and hmac.compare_digest raises TypeError
    # on non-ASCII. A hostile header must be a plain rejection, not a 500.
    assert signature_is_valid(BODY, "sha256=" + "é" * 64, SECRET) is False


def test_signature_is_valid_tolerates_an_uppercase_digest():
    digest = hmac.new(SECRET.encode(), BODY, hashlib.sha256).hexdigest()
    assert signature_is_valid(BODY, f"sha256={digest.upper()}", SECRET) is True


def test_a_well_formed_but_wrong_digest_is_a_403(client):
    # Correct shape, correct charset, 64 hex chars — and still not the digest
    # for this body. The guards above must not accidentally wave this through.
    response = client.post(
        WEBHOOK_URL, content=BODY, headers={SIGNATURE_HEADER: "sha256=" + "e9" * 32}
    )
    assert response.status_code == 403
