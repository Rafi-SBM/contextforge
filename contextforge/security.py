from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any


class AuthenticationError(ValueError):
    """Raised when an identity token is absent or cannot be verified."""


@dataclass(frozen=True)
class OIDCSettings:
    issuer: str
    audience: str
    jwks_url: str
    algorithms: tuple[str, ...] = ("RS256", "ES256")
    tenant_claim: str = "tenant_id"

    @classmethod
    def from_env(cls) -> OIDCSettings | None:
        issuer = os.getenv("OIDC_ISSUER", "").strip()
        audience = os.getenv("OIDC_AUDIENCE", "").strip()
        jwks_url = os.getenv("OIDC_JWKS_URL", "").strip()
        if not issuer and not audience and not jwks_url:
            return None
        if not issuer or not audience or not jwks_url:
            raise AuthenticationError("OIDC_ISSUER, OIDC_AUDIENCE, and OIDC_JWKS_URL are required together")
        algorithms = tuple(item.strip() for item in os.getenv("OIDC_ALGORITHMS", "RS256,ES256").split(",") if item.strip())
        tenant_claim = os.getenv("OIDC_TENANT_CLAIM", "tenant_id").strip() or "tenant_id"
        return cls(issuer=issuer, audience=audience, jwks_url=jwks_url, algorithms=algorithms, tenant_claim=tenant_claim)


class OIDCAuthenticator:
    def __init__(self, settings: OIDCSettings) -> None:
        self.settings = settings
        self._jwks_client: Any | None = None

    def authenticate(self, authorization: str) -> dict[str, Any]:
        if not authorization.startswith("Bearer ") or not authorization[7:].strip():
            raise AuthenticationError("OIDC bearer token required")
        token = authorization[7:].strip()
        try:
            import jwt  # type: ignore[import-not-found]
            from jwt import PyJWKClient, PyJWTError
        except ImportError as exc:
            raise AuthenticationError("PyJWT is required for OIDC authentication") from exc
        try:
            if self._jwks_client is None:
                self._jwks_client = PyJWKClient(self.settings.jwks_url)
            key = self._jwks_client.get_signing_key_from_jwt(token).key
            claims = jwt.decode(
                token,
                key=key,
                algorithms=list(self.settings.algorithms),
                audience=self.settings.audience,
                issuer=self.settings.issuer,
                options={"require": ["sub", "iat", "exp"]},
            )
        except (PyJWTError, KeyError, TypeError, ValueError, OSError) as exc:
            raise AuthenticationError("OIDC token validation failed") from exc
        if not isinstance(claims, dict) or not isinstance(claims.get("sub"), str):
            raise AuthenticationError("OIDC token subject is missing")
        return claims
