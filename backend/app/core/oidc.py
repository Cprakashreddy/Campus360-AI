"""Configurable institutional OIDC/SSO provider interface (fail-closed until configured)."""

from dataclasses import dataclass
import hmac
from typing import Any

from fastapi import HTTPException, status
import jwt
from jwt import PyJWKClient

from app.core.config import Settings
from app.core.security import normalize_roll_number


@dataclass(frozen=True)
class VerifiedOIDCIdentity:
    """Verified institutional identity claims mapped cleanly to Campus360 StudentRecord."""

    subject: str
    roll_number: str
    email: str | None
    issuer: str


class InstitutionalOIDCProvider:
    """Verifies external ID tokens using institutional JWKS, issuer, audience, nonce, and state."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def is_configured(self) -> bool:
        s = self._settings
        return bool(
            s.PRODUCTION_AUTH_PROVIDER_CONFIGURED
            and s.OIDC_ISSUER_URL.strip()
            and s.OIDC_CLIENT_ID.strip()
            and (s.OIDC_JWKS_URL.strip() or s.OIDC_ISSUER_URL.strip())
        )

    def build_readiness_checklist(self) -> list[str]:
        s = self._settings
        missing: list[str] = []
        if not s.PRODUCTION_AUTH_PROVIDER_CONFIGURED:
            missing.append("Set PRODUCTION_AUTH_PROVIDER_CONFIGURED=true and PRODUCTION_AUTH_PROVIDER_NAME")
        if not s.OIDC_ISSUER_URL.strip():
            missing.append("Configure OIDC_ISSUER_URL from college identity provider")
        if not s.OIDC_CLIENT_ID.strip():
            missing.append("Configure OIDC_CLIENT_ID and OIDC_AUDIENCE")
        if not s.OIDC_JWKS_URL.strip():
            missing.append("Configure OIDC_JWKS_URL for public key signature verification")
        if not s.OIDC_REDIRECT_URI.strip():
            missing.append("Configure HTTPS OIDC_REDIRECT_URI callback")
        return missing or ["All institutional OIDC variables are populated cleanly."]

    def verify_id_token(
        self,
        *,
        id_token: str,
        expected_nonce: str,
        expected_state: str,
        received_state: str,
    ) -> VerifiedOIDCIdentity:
        """Fail closed unless institutional OIDC is configured and every JWT claim validates."""
        if not self.is_configured:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Institutional OIDC provider is not configured. Production authentication failed closed.",
            )
        if not expected_state or not hmac.compare_digest(expected_state, received_state):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid OIDC state parameter.",
            )

        jwks_url = self._settings.OIDC_JWKS_URL.strip() or (
            self._settings.OIDC_ISSUER_URL.rstrip("/") + "/.well-known/jwks.json"
        )
        expected_aud = self._settings.OIDC_AUDIENCE.strip() or self._settings.OIDC_CLIENT_ID.strip()
        try:
            jwk_client = PyJWKClient(jwks_url)
            signing_key = jwk_client.get_signing_key_from_jwt(id_token)
            claims: dict[str, Any] = jwt.decode(
                id_token,
                signing_key.key,
                algorithms=["RS256", "ES256"],
                audience=expected_aud,
                issuer=self._settings.OIDC_ISSUER_URL.strip(),
                options={"require": ["exp", "iat", "iss", "aud", "sub"]},
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Institutional OIDC token validation failed.",
            ) from exc

        token_nonce = str(claims.get("nonce") or "")
        if not expected_nonce or not hmac.compare_digest(expected_nonce, token_nonce):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid OIDC nonce claim.",
            )

        raw_roll = (
            claims.get("roll_number")
            or claims.get("preferred_username")
            or claims.get("student_id")
            or ""
        )
        normalized_roll = normalize_roll_number(str(raw_roll))
        if not normalized_roll:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Verified OIDC identity lacks an authorized college roll_number claim.",
            )

        return VerifiedOIDCIdentity(
            subject=str(claims["sub"]),
            roll_number=normalized_roll,
            email=str(claims["email"]) if claims.get("email") else None,
            issuer=str(claims["iss"]),
        )
