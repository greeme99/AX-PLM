from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from axplm.auth import get_settings
from axplm.config import Settings
from axplm.main import app

ISSUER = "https://identity.example/realms/axplm"
AUDIENCE = "axplm-api"
PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def oidc_client(client, monkeypatch):
    settings = Settings(auth_mode="oidc", keycloak_issuer=ISSUER, keycloak_audience=AUDIENCE)
    app.dependency_overrides[get_settings] = lambda: settings

    class StaticJwksClient:
        def __init__(self, uri):
            assert uri == f"{ISSUER}/protocol/openid-connect/certs"

        def get_signing_key_from_jwt(self, token):
            return SimpleNamespace(key=PRIVATE_KEY.public_key())

    monkeypatch.setattr(jwt, "PyJWKClient", StaticJwksClient)
    yield client
    app.dependency_overrides.pop(get_settings, None)


def access_token(*, roles, issuer=ISSUER, audience=AUDIENCE):
    return jwt.encode(
        {
            "sub": "user-123",
            "iss": issuer,
            "aud": audience,
            "exp": datetime.now(UTC) + timedelta(minutes=5),
            "realm_access": {"roles": roles},
        },
        PRIVATE_KEY,
        algorithm="RS256",
        headers={"kid": "test-key"},
    )


def test_oidc_endpoint_requires_a_bearer_token(oidc_client):
    response = oidc_client.get("/api/v1/audit-events")

    assert response.status_code == 401


def test_oidc_token_with_allowed_role_can_read_audit_events(oidc_client):
    response = oidc_client.get(
        "/api/v1/audit-events",
        headers={"Authorization": f"Bearer {access_token(roles=['auditor'])}"},
    )

    assert response.status_code == 200


def test_oidc_token_without_required_role_is_forbidden(oidc_client):
    response = oidc_client.get(
        "/api/v1/audit-events",
        headers={"Authorization": f"Bearer {access_token(roles=['designer'])}"},
    )

    assert response.status_code == 403


@pytest.mark.parametrize("claims", [{"issuer": "https://wrong.example"}, {"audience": "other-api"}])
def test_oidc_token_with_wrong_issuer_or_audience_is_unauthorized(oidc_client, claims):
    response = oidc_client.get(
        "/api/v1/audit-events",
        headers={"Authorization": f"Bearer {access_token(roles=['auditor'], **claims)}"},
    )

    assert response.status_code == 401
