from dataclasses import dataclass

import jwt
from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import Settings, get_settings
from .errors import DomainError


@dataclass(frozen=True)
class Principal:
    user_id: str
    roles: frozenset[str]
    site_ids: frozenset[str]
    project_ids: frozenset[str]


bearer = HTTPBearer(auto_error=False)


def _split_header(value: str | None) -> frozenset[str]:
    return frozenset(item.strip() for item in (value or "").split(",") if item.strip())


def get_principal(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    x_user_id: str | None = Header(default=None),
    x_roles: str | None = Header(default=None),
    x_site_ids: str | None = Header(default=None),
    x_project_ids: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> Principal:
    if settings.auth_mode == "development":
        return Principal(
            user_id=x_user_id or "developer",
            roles=_split_header(x_roles) or frozenset({"admin"}),
            site_ids=_split_header(x_site_ids),
            project_ids=_split_header(x_project_ids),
        )

    if settings.auth_mode != "oidc" or credentials is None:
        raise DomainError("AUTHENTICATION_REQUIRED", "Bearer token required", status_code=401)

    try:
        jwks_client = jwt.PyJWKClient(f"{settings.keycloak_issuer}/protocol/openid-connect/certs")
        signing_key = jwks_client.get_signing_key_from_jwt(credentials.credentials)
        claims = jwt.decode(
            credentials.credentials,
            signing_key.key,
            algorithms=["RS256"],
            audience=settings.keycloak_audience,
            issuer=settings.keycloak_issuer,
        )
    except jwt.PyJWTError as exc:
        raise DomainError("INVALID_ACCESS_TOKEN", "Invalid access token", status_code=401) from exc

    realm_roles = claims.get("realm_access", {}).get("roles", [])
    client_roles = (
        claims.get("resource_access", {}).get(settings.keycloak_audience, {}).get("roles", [])
    )
    return Principal(
        user_id=claims["sub"],
        roles=frozenset(realm_roles + client_roles),
        site_ids=frozenset(claims.get("site_ids", [])),
        project_ids=frozenset(claims.get("project_ids", [])),
    )


def require_any_role(*allowed: str):
    def dependency(principal: Principal = Depends(get_principal)) -> Principal:
        if "admin" not in principal.roles and principal.roles.isdisjoint(allowed):
            raise DomainError("INSUFFICIENT_ROLE", "Insufficient role", status_code=403)
        return principal

    return dependency


def require_service_role(required: str):
    def dependency(principal: Principal = Depends(get_principal)) -> Principal:
        if required not in principal.roles:
            raise DomainError("SERVICE_ROLE_REQUIRED", "Service role required", status_code=403)
        return principal

    return dependency
